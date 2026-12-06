"""Interactive suspended-terminal playback controller with raw keybindings and recovery."""

from __future__ import annotations

import asyncio
import os
import select
import signal
import sys
import termios
import tty
from dataclasses import dataclass

from termtube.extraction.resolver import ResolvedMedia, SubtitleTrack, select_stream
from termtube.hardware.detector import HardwareCapabilities, TerminalCapabilities
from termtube.playback.manager import PlaybackManager

HELP_OSD = (
    "Controls: [Space] Pause  [Left/Right] Seek ±5s  [Up/Down] Vol ±5%  "
    "[M] Mute  [S] Subtitles  [R] Cycle Res  [F] Fullscreen Info  [Q] Back"
)


@dataclass
class PlaybackSessionResult:
    """Outcome returned to the TUI after interactive playback ends."""

    reason: str  # user_quit | eof | error
    last_position: float = 0.0
    error_message: str = ""


def _restore_terminal(fd: int | None, old_termios: list | None) -> None:
    if fd is not None:
        try:
            termios.tcflush(fd, termios.TCIFLUSH)
        except termios.error:
            pass
    if fd is not None and old_termios is not None:
        try:
            termios.tcsetattr(fd, termios.TCSADRAIN, old_termios)
        except termios.error:
            pass
    buf = getattr(sys.stdout, "buffer", None)
    if buf is not None:
        try:
            # Delete Kitty images, disable mouse/focus tracking, reset attrs, show cursor, exit alt-screen
            buf.write(
                b"\x1b_Ga=d,d=A,q=2;\x1b\\"
                b"\x1b[?1000l\x1b[?1002l\x1b[?1003l\x1b[?1006l\x1b[?1004l"
                b"\x1b[0m\x1b[?25h\x1b[?1049l"
            )
            buf.flush()
        except OSError:
            pass


async def run_interactive_playback(
    media: ResolvedMedia,
    initial_height: int | None,
    hw_caps: HardwareCapabilities,
    term_caps: TerminalCapabilities,
    *,
    volume: float = 100.0,
    subtitle_idx: int | None = None,
) -> PlaybackSessionResult:
    """Run mpv --vo=kitty in the suspended terminal with full keyboard & resize handling."""
    mgr = PlaybackManager()
    heights = media.available_heights
    current_height = initial_height
    sub_index = subtitle_idx
    subs = list(media.subtitles)

    stdin_fd = sys.stdin.fileno() if sys.stdin.isatty() else None
    old_termios = termios.tcgetattr(stdin_fd) if stdin_fd is not None else None
    resized = False
    hangup = False

    def _on_winch(_signum, _frame):
        nonlocal resized
        resized = True

    def _on_hup(_signum, _frame):
        nonlocal hangup
        hangup = True

    old_winch = signal.signal(signal.SIGWINCH, _on_winch)
    old_hup = signal.signal(signal.SIGHUP, _on_hup)

    try:
        if stdin_fd is not None:
            # Raw mode disables ISIG so Ctrl+C arrives immediately as b"\x03"
            tty.setraw(stdin_fd)

        start_pos = 0.0
        retries = 0
        while True:
            selected_sub: SubtitleTrack | None = subs[sub_index] if (sub_index is not None and 0 <= sub_index < len(subs)) else None
            stream = select_stream(
                media,
                current_height,
                hw_caps,
                audio_only=False,
                prefer_low_fps=not term_caps.kitty_shm,
            )
            await mgr.start(
                stream,
                hw_caps,
                term_caps,
                title=media.title,
                volume=volume,
                subtitle=selected_sub,
                start_pos=start_pos,
                alt_screen=True,
            )
            await mgr.show_osd(
                f"{media.title} [{stream.height}p {stream.vcodec}] — Press H for help",
                2500,
            )

            restart_for_res = False
            while mgr.is_running:
                if hangup:
                    await mgr.stop(force=True)
                    return PlaybackSessionResult("user_quit")

                if resized:
                    resized = False
                    await mgr.show_osd("Terminal resized — press R to re-fit resolution if needed", 1500)

                if stdin_fd is not None:
                    rlist, _, _ = select.select([stdin_fd], [], [], 0)
                    if rlist:
                        ch = os.read(stdin_fd, 3)
                        if ch in (b"q", b"Q", b"\x03"):
                            pos = await mgr.refresh_position()
                            await mgr.stop(force=True)
                            return PlaybackSessionResult("user_quit", last_position=pos)
                        elif ch == b" ":
                            paused = await mgr.toggle_pause()
                            await mgr.show_osd("Paused" if paused else "Playing", 1000)
                        elif ch == b"\x1b[C":
                            await mgr.seek(5.0)
                        elif ch == b"\x1b[D":
                            await mgr.seek(-5.0)
                        elif ch == b"\x1b[A":
                            volume = await mgr.adjust_volume(5.0)
                        elif ch == b"\x1b[B":
                            volume = await mgr.adjust_volume(-5.0)
                        elif ch in (b"m", b"M"):
                            await mgr.toggle_mute()
                        elif ch in (b"h", b"H"):
                            await mgr.show_osd(HELP_OSD, 4000)
                        elif ch in (b"f", b"F"):
                            await mgr.show_osd(f"Viewport: {term_caps.cols}x{term_caps.rows}", 1500)
                        elif ch in (b"s", b"S"):
                            if not subs:
                                await mgr.show_osd("No subtitles available for this video", 1500)
                            else:
                                sub_index = 0 if sub_index is None else (sub_index + 1 if sub_index + 1 < len(subs) else None)
                                await mgr.set_subtitle(subs[sub_index] if sub_index is not None else None)
                        elif ch in (b"r", b"R"):
                            if heights:
                                if current_height in heights:
                                    idx = (heights.index(current_height) + 1) % len(heights)
                                    current_height = heights[idx]
                                else:
                                    current_height = heights[0]
                                start_pos = await mgr.refresh_position()
                                await mgr.show_osd(f"Switching to {current_height}p...", 1200)
                                await mgr.stop()
                                restart_for_res = True
                                break
                    else:
                        await asyncio.sleep(0.03)
                else:
                    await asyncio.sleep(0.05)

            if restart_for_res:
                continue

            rc = await mgr.wait_exit()
            if rc == 0:
                return PlaybackSessionResult("eof")
            if retries < 1:
                retries += 1
                start_pos = mgr.state.position
                continue
            return PlaybackSessionResult("error", error_message=f"mpv exited with code {rc}")
    except (KeyboardInterrupt, asyncio.CancelledError):
        await mgr.stop(force=True)
        return PlaybackSessionResult("user_quit")
    finally:
        signal.signal(signal.SIGWINCH, old_winch)
        signal.signal(signal.SIGHUP, old_hup)
        await mgr.stop(force=True)
        _restore_terminal(stdin_fd, old_termios)
