"""Textual TUI application for termTube."""

from __future__ import annotations

import asyncio
import sys

from textual import work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Footer, Header, Input, Label, ListItem, ListView, Static

from termtube.config import AppConfig, load_config, save_config
from termtube.extraction import ResolvedMedia, StreamResolver, select_stream
from termtube.hardware import HardwareCapabilities, TerminalCapabilities, detect_hardware, detect_terminal
from termtube.history import HistoryManager
from termtube.playback import PlaybackManager
from termtube.playback.controller import run_interactive_playback
from termtube.rendering import (
    build_kitty_png_sequence,
    convert_to_png_bytes,
    delete_kitty_thumbnail,
    fetch_thumbnail_bytes,
)
from termtube.search import SearchEngine, VideoResult
from termtube.utils import format_user_error, setup_logging


class ResolutionModal(ModalScreen[int | None]):
    """Modal dialog to pick preferred video resolution."""

    BINDINGS = [
        Binding("escape", "dismiss_none", "Cancel"),
        Binding("q", "dismiss_none", "Cancel"),
    ]

    OPTIONS: list[tuple[str, int]] = [
        ("144p (Lowest bandwidth)", 144),
        ("240p (Low CPU)", 240),
        ("360p (Recommended for Konsole)", 360),
        ("480p (Balanced)", 480),
        ("720p (HD — Recommended for Kitty)", 720),
        ("1080p (Full HD — Kitty SHM)", 1080),
        ("Best available", 0),
    ]

    def __init__(self, current: int) -> None:
        super().__init__()
        self.current = current

    def compose(self) -> ComposeResult:
        items = [
            ListItem(
                Label(f"{'● ' if val == self.current else '  '}{label}"),
                id=f"res-{val}",
            )
            for label, val in self.OPTIONS
        ]
        yield Vertical(
            Label("[b]Select Video Quality[/b]\n[dim]Use Up/Down + Enter, or Esc to cancel[/dim]"),
            ListView(*items, id="res-list"),
            id="res-box",
        )

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        item_id = event.item.id or ""
        if item_id.startswith("res-"):
            self.dismiss(int(item_id.removeprefix("res-")))

    def action_dismiss_none(self) -> None:
        self.dismiss(None)


class HelpModal(ModalScreen[None]):
    """Keyboard shortcut reference modal."""

    BINDINGS = [
        Binding("escape", "dismiss", "Close"),
        Binding("h", "dismiss", "Close"),
        Binding("q", "dismiss", "Close"),
    ]

    def compose(self) -> ComposeResult:
        yield Static(
            "\n[b]termTube Keyboard Shortcuts[/b]\n\n"
            "[b]Browse / Search[/b]\n"
            "  /          Focus search bar\n"
            "  Enter      Search / Play selected video\n"
            "  Up/Down    Navigate results\n"
            "  a          Play Audio-Only (background)\n"
            "  r          Cycle preferred resolution (144p..Best)\n"
            "  y          Show recently played history\n"
            "  h          Toggle this help\n"
            "  q          Quit termTube\n\n"
            "[b]Video Playback (mpv --vo=kitty)[/b]\n"
            "  Space      Pause / Resume\n"
            "  Left/Right Seek -5s / +5s\n"
            "  Up/Down    Volume +5% / -5%\n"
            "  m          Mute / Unmute\n"
            "  s          Cycle subtitles\n"
            "  r          Cycle resolution\n"
            "  h          Show controls on OSD\n"
            "  q          Return to search\n\n"
            "[dim]Press Esc, H, or Q to close[/dim]\n",
            id="help-box",
        )


class ResultListItem(ListItem):
    """List item holding a VideoResult."""

    def __init__(self, video: VideoResult) -> None:
        self.video = video
        super().__init__(Label(f"[{video.duration_text}] {video.title}\n[dim]{video.channel}[/dim]"))


class TermTubeApp(App[None]):
    """Main termTube Terminal User Interface."""

    TITLE = "termTube"
    CSS = """
    Screen {
        layout: vertical;
    }
    #status-bar {
        height: 1;
        background: $panel;
        color: $text-muted;
        padding: 0 1;
    }
    #search-row {
        height: 3;
        padding: 0 1;
    }
    #main-body {
        height: 1fr;
    }
    #results-pane {
        width: 2fr;
        border: solid $primary;
        padding: 0 1;
    }
    #details-pane {
        width: 1fr;
        border: solid $secondary;
        padding: 1;
    }
    #audio-bar {
        height: 3;
        border: solid $accent;
        padding: 0 1;
        display: none;
    }
    #audio-bar.visible {
        display: block;
    }
    #help-box, #res-box {
        align: center middle;
        width: 64;
        height: auto;
        border: double $accent;
        background: $surface;
        padding: 1 2;
    }
    #res-list {
        height: auto;
        max-height: 12;
        margin-top: 1;
    }
    .error-text {
        color: $error;
    }
    """

    BINDINGS = [
        Binding("slash", "focus_search", "Search", key_display="/"),
        Binding("a", "play_audio", "Audio-Only"),
        Binding("r", "cycle_resolution", "Resolution"),
        Binding("y", "show_history", "History"),
        Binding("h", "show_help", "Help"),
        Binding("space", "audio_pause", "Pause Audio", show=False),
        Binding("m", "audio_mute", "Mute Audio", show=False),
        Binding("x", "audio_stop", "Stop Audio", show=False),
        Binding("q", "quit_app", "Quit"),
    ]

    def __init__(
        self,
        *,
        config: AppConfig | None = None,
        hw_caps: HardwareCapabilities | None = None,
        term_caps: TerminalCapabilities | None = None,
        history: HistoryManager | None = None,
        debug: bool = False,
    ) -> None:
        super().__init__()
        self.logger = setup_logging(debug=debug)
        self.config = config or load_config()
        self.hw_caps = hw_caps or detect_hardware()
        self.term_caps = term_caps or detect_terminal()
        self.history = history or HistoryManager()
        self.search_engine = SearchEngine()
        self.resolver = StreamResolver()
        self.audio_mgr = PlaybackManager()

        self.results: list[VideoResult] = []
        self.selected_video: VideoResult | None = None
        self.resolution_cycle = [144, 240, 360, 480, 720, 1080, 0]

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        yield Static(self._format_status_line(), id="status-bar")
        with Horizontal(id="search-row"):
            yield Input(placeholder="Search YouTube (press / to focus, Enter to search)...", id="search-input")
        with Horizontal(id="main-body"):
            with Vertical(id="results-pane"):
                yield ListView(id="results-list")
            with Vertical(id="details-pane"):
                yield Static("Select a video to view details.", id="video-details")
                yield Static("", id="status-message")
        yield Static("", id="audio-bar")
        yield Footer()

    def _format_status_line(self) -> str:
        if self.term_caps.kitty_shm:
            gfx = f"{self.term_caps.terminal_name} (Kitty SHM)"
        elif self.term_caps.kitty_graphics:
            gfx = f"{self.term_caps.terminal_name} (Kitty inline)"
        else:
            gfx = f"{self.term_caps.terminal_name} (Audio-Only; no Kitty gfx)"

        if self.hw_caps.vaapi_available:
            codecs = ",".join(sorted(self.hw_caps.decode_codecs))
            hw = f"VA-API: {codecs}"
        else:
            hw = "VA-API: unavailable (SW decode)"

        res_label = "Best" if self.config.preferred_resolution == 0 else f"{self.config.preferred_resolution}p"
        return f"Terminal: {gfx} | {hw} | Default Quality: {res_label}"

    def on_mount(self) -> None:
        self.query_one("#search-input", Input).focus()
        if not self.term_caps.supports_pixel_video:
            self._set_message(
                f"Note: '{self.term_caps.terminal_name}' lacks Kitty graphics. "
                "Use [a] for Audio-Only or launch termTube in Kitty.",
                is_error=False,
            )
        elif not self.term_caps.kitty_shm:
            self._set_message(
                f"Running in {self.term_caps.terminal_name} (inline mode, capped at 20fps for smoothness). "
                "For full-speed SHM video, run termTube inside Kitty.",
                is_error=False,
            )

    def _set_message(self, text: str, is_error: bool = False) -> None:
        widget = self.query_one("#status-message", Static)
        widget.set_class(is_error, "error-text")
        widget.update(text)

    def action_focus_search(self) -> None:
        self.query_one("#search-input", Input).focus()

    def action_show_help(self) -> None:
        self.push_screen(HelpModal())

    def action_cycle_resolution(self) -> None:
        def _on_picked(val: int | None) -> None:
            if val is None:
                return
            self.config.preferred_resolution = val
            save_config(self.config)
            self.query_one("#status-bar", Static).update(self._format_status_line())
            if self.selected_video:
                self._update_selected_video(self.selected_video)
            label = "Best" if val == 0 else f"{val}p"
            self._set_message(f"Default quality set to {label}")

        self.push_screen(ResolutionModal(self.config.preferred_resolution), _on_picked)

    def action_show_history(self) -> None:
        items = self.history.recent_played(limit=15)
        if not items:
            self._set_message("No playback history yet.")
            return
        self.results = [
            VideoResult(
                video_id=it.video_id,
                title=it.title,
                channel=it.channel,
                duration_seconds=None,
                duration_text=it.duration_text,
                thumbnail_url=None,
                url=it.url,
            )
            for it in items
        ]
        self._populate_results_list()
        self._set_message(f"Showing {len(self.results)} recently played videos.")

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "search-input":
            query = event.value.strip()
            if query:
                self.history.add_search(query)
                self._run_search(query)

    @work(exclusive=True)
    async def _run_search(self, query: str) -> None:
        self._set_message(f"Searching YouTube for '{query}'...")
        try:
            self.results = await self.search_engine.search(query, max_results=self.config.max_search_results)
            self._populate_results_list()
            if self.results:
                self._set_message(f"Found {len(self.results)} results. Press Enter to play, [a] for audio-only.")
                self.query_one("#results-list", ListView).focus()
            else:
                self._set_message("No results found.")
        except Exception as exc:
            self.logger.exception("Search failed")
            self._set_message(format_user_error(exc), is_error=True)

    def _populate_results_list(self) -> None:
        lv = self.query_one("#results-list", ListView)
        lv.clear()
        for v in self.results:
            lv.append(ResultListItem(v))
        if self.results:
            lv.index = 0
            self._update_selected_video(self.results[0])

    def on_list_view_highlighted(self, event: ListView.Highlighted) -> None:
        if isinstance(event.item, ResultListItem):
            self._update_selected_video(event.item.video)

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        if isinstance(event.item, ResultListItem):
            self._update_selected_video(event.item.video)
            self._start_playback(event.item.video, audio_only=self.config.default_audio_only)

    def _update_selected_video(self, video: VideoResult) -> None:
        self.selected_video = video
        res_label = "Best" if self.config.preferred_resolution == 0 else f"{self.config.preferred_resolution}p"
        details = (
            f"[b]{video.title}[/b]\n\n"
            f"Channel:  {video.channel}\n"
            f"Duration: {video.duration_text}\n"
            f"Quality:  {res_label}  [dim](press r to change)[/dim]\n"
            f"ID:       {video.video_id}\n\n"
            "[dim]Enter: Play Video  |  a: Audio-Only  |  r: Quality[/dim]"
        )
        self.query_one("#video-details", Static).update(details)
        if self.term_caps.kitty_graphics and video.thumbnail_url:
            self._render_thumbnail(video.thumbnail_url)

    @work(exclusive=True)
    async def _render_thumbnail(self, url: str) -> None:
        raw = await fetch_thumbnail_bytes(url)
        if not raw:
            return
        png = await asyncio.to_thread(convert_to_png_bytes, raw, 320)
        if not png:
            return
        # Place thumbnail inside bottom-right of details pane
        col = max(1, int(self.term_caps.cols * 0.68))
        row = max(5, int(self.term_caps.rows * 0.45))
        seq = build_kitty_png_sequence(png, cols=24, rows=8, col_pos=col, row_pos=row)
        buf = getattr(sys.stdout, "buffer", None)
        if buf is not None:
            try:
                buf.write(seq)
                buf.flush()
            except OSError:
                pass

    def action_play_audio(self) -> None:
        if self.selected_video:
            self._start_playback(self.selected_video, audio_only=True)

    @work(exclusive=True)
    async def _start_playback(self, video: VideoResult, audio_only: bool) -> None:
        if not audio_only and not self.term_caps.supports_pixel_video:
            self._set_message(
                f"'{self.term_caps.terminal_name}' cannot render Kitty pixel video. "
                "Starting Audio-Only mode instead (or launch in Kitty).",
                is_error=False,
            )
            audio_only = True

        self._set_message(f"Resolving streams for '{video.title}'...")
        try:
            media: ResolvedMedia = await self.resolver.resolve(video.url)
        except Exception as exc:
            self.logger.exception("Stream resolution failed")
            self._set_message(format_user_error(exc), is_error=True)
            return

        self.history.add_played(
            video.video_id,
            media.title,
            media.channel,
            video.duration_text,
            video.url,
        )

        if audio_only:
            await self._start_background_audio(media)
            return

        # Stop any background audio before launching full-screen terminal video
        await self.audio_mgr.stop()
        self._update_audio_bar()
        delete_kitty_thumbnail()

        target_h = None if self.config.preferred_resolution == 0 else self.config.preferred_resolution
        with self.suspend():
            result = await run_interactive_playback(
                media,
                target_h,
                self.hw_caps,
                self.term_caps,
                volume=float(self.config.default_volume),
            )

        if result.reason == "error":
            self._set_message(f"Playback error: {result.error_message}", is_error=True)
        else:
            self._set_message("Playback ended. Ready.")

    async def _start_background_audio(self, media: ResolvedMedia) -> None:
        try:
            stream = select_stream(media, None, self.hw_caps, audio_only=True)
            await self.audio_mgr.start(
                stream,
                self.hw_caps,
                self.term_caps,
                title=media.title,
                volume=float(self.config.default_volume),
            )
            self._update_audio_bar()
            self._set_message(f"Playing audio: {media.title} ([Space] pause, [m] mute, [x] stop)")
        except Exception as exc:
            self.logger.exception("Audio-only playback failed")
            self._set_message(format_user_error(exc), is_error=True)

    def _update_audio_bar(self) -> None:
        bar = self.query_one("#audio-bar", Static)
        if self.audio_mgr.is_running:
            state = self.audio_mgr.state
            status = "PAUSED" if state.is_paused else "PLAYING"
            mute = " [MUTED]" if state.is_muted else ""
            bar.update(f"Audio [{status}{mute}]: {state.title} | Vol: {int(state.volume)}%  ([Space] Pause  [m] Mute  [x] Stop)")
            bar.add_class("visible")
        else:
            bar.remove_class("visible")

    async def action_audio_pause(self) -> None:
        if self.audio_mgr.is_running:
            await self.audio_mgr.toggle_pause()
            self._update_audio_bar()

    async def action_audio_mute(self) -> None:
        if self.audio_mgr.is_running:
            await self.audio_mgr.toggle_mute()
            self._update_audio_bar()

    async def action_audio_stop(self) -> None:
        if self.audio_mgr.is_running:
            await self.audio_mgr.stop()
            self._update_audio_bar()
            self._set_message("Audio playback stopped.")

    async def action_quit_app(self) -> None:
        delete_kitty_thumbnail()
        await self.audio_mgr.stop()
        self.exit()

    async def on_unmount(self) -> None:
        delete_kitty_thumbnail()
        await self.audio_mgr.stop()
