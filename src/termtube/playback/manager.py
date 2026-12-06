"""Managed mpv playback engine with Kitty VO, VA-API, subtitles, and audio-only mode."""

from __future__ import annotations

import asyncio
import ctypes
import os
import shutil
import signal
import tempfile

_PR_SET_PDEATHSIG = 1


def _set_parent_death_signal() -> None:
    """Ask Linux kernel to SIGKILL this child if the parent process dies (e.g. terminal closed)."""
    try:
        libc = ctypes.CDLL("libc.so.6")
        libc.prctl(_PR_SET_PDEATHSIG, signal.SIGKILL)
    except OSError:
        pass
from dataclasses import dataclass

from termtube.extraction.resolver import SelectedStream, SubtitleTrack
from termtube.hardware.detector import HardwareCapabilities, TerminalCapabilities
from termtube.playback.mpv_ipc import MpvIpcClient, MpvIpcError


@dataclass
class PlaybackState:
    """Observable state of the current playback session."""

    is_playing: bool = False
    is_paused: bool = False
    is_muted: bool = False
    volume: float = 100.0
    position: float = 0.0
    duration: float = 0.0
    audio_only: bool = False
    title: str = ""
    resolution_label: str = ""
    subtitle_lang: str | None = None


def build_mpv_args(
    stream: SelectedStream,
    socket_path: str,
    hw_caps: HardwareCapabilities,
    term_caps: TerminalCapabilities,
    *,
    title: str = "",
    volume: float = 100.0,
    subtitle: SubtitleTrack | None = None,
    start_pos: float = 0.0,
    alt_screen: bool = True,
    headless_ao: bool = False,
) -> list[str]:
    """Build validated mpv CLI arguments without shell interpolation."""
    if not stream.audio_only and not stream.video_url:
        raise ValueError("Video stream URL is required for video playback.")
    if stream.audio_only and not stream.audio_url:
        raise ValueError("Audio stream URL is required for audio-only playback.")

    primary_url = stream.audio_url if stream.audio_only else stream.video_url
    assert primary_url is not None

    args = [
        "mpv",
        "--no-config",
        f"--input-ipc-server={socket_path}",
        "--no-input-terminal",
        "--keep-open=no",
        "--alang=en,eng,und",
        "--demuxer-max-bytes=32MiB",
        "--demuxer-max-back-bytes=16MiB",
        f"--volume={max(0, min(150, int(volume)))}",
    ]

    if title:
        args.append(f"--force-media-title={title}")

    if start_pos > 1.0:
        args.append(f"--start={start_pos:.1f}")

    if headless_ao:
        args.append("--ao=null")

    if stream.audio_only:
        args.extend(["--no-video", "--vid=no"])
    else:
        if not term_caps.kitty_graphics:
            raise ValueError(
                f"Terminal '{term_caps.terminal_name}' does not support Kitty graphics protocol. "
                "Use audio-only mode or launch termTube in Kitty/Konsole."
            )
        args.extend(
            [
                "--vo=kitty",
                "--profile=sw-fast",
                "--framedrop=vo",
                "--zimg-threads=2",
                f"--vo-kitty-use-shm={'yes' if term_caps.kitty_shm else 'no'}",
                f"--vo-kitty-alt-screen={'yes' if alt_screen else 'no'}",
                f"--vo-kitty-cols={max(1, term_caps.cols)}",
                f"--vo-kitty-rows={max(1, term_caps.rows)}",
                f"--hwdec={hw_caps.preferred_hwdec}",
                "--hwdec-software-fallback=yes",
                "--sws-scaler=fast-bilinear",
            ]
        )
        if not term_caps.kitty_shm:
            # Inline base64 (Konsole) saturates PTY at high FPS/pixel dims; cap to 20fps & <=640x360
            args.append("--vf=fps=20")
            w_cap = min(term_caps.width_px or 640, 640)
            h_cap = min(term_caps.height_px or 360, 360)
            args.extend([f"--vo-kitty-width={w_cap}", f"--vo-kitty-height={h_cap}"])
        elif term_caps.width_px > 0 and term_caps.height_px > 0:
            args.extend(
                [
                    f"--vo-kitty-width={term_caps.width_px}",
                    f"--vo-kitty-height={term_caps.height_px}",
                ]
            )
        if stream.audio_url:
            args.append(f"--audio-file={stream.audio_url}")

    if subtitle is not None and not stream.audio_only:
        args.append(f"--sub-file={subtitle.url}")

    args.append(primary_url)
    return args


class PlaybackManager:
    """Controls mpv subprocess lifecycle and JSON IPC commands."""

    def __init__(self) -> None:
        self._proc: asyncio.subprocess.Process | None = None
        self._ipc: MpvIpcClient | None = None
        self._sock_dir: str | None = None
        self.state = PlaybackState()

    @property
    def is_running(self) -> bool:
        return self._proc is not None and self._proc.returncode is None

    async def start(
        self,
        stream: SelectedStream,
        hw_caps: HardwareCapabilities,
        term_caps: TerminalCapabilities,
        *,
        title: str = "",
        volume: float = 100.0,
        subtitle: SubtitleTrack | None = None,
        start_pos: float = 0.0,
        alt_screen: bool = True,
        suppress_stdio: bool = False,
        headless_ao: bool = False,
    ) -> None:
        """Start mpv playback and connect JSON IPC."""
        await self.stop()

        self._sock_dir = tempfile.mkdtemp(prefix="termtube_mpv_")
        sock_path = os.path.join(self._sock_dir, "ipc.sock")

        args = build_mpv_args(
            stream,
            sock_path,
            hw_caps,
            term_caps,
            title=title,
            volume=volume,
            subtitle=subtitle,
            start_pos=start_pos,
            alt_screen=alt_screen,
            headless_ao=headless_ao,
        )

        stdio_target = asyncio.subprocess.DEVNULL if (suppress_stdio or stream.audio_only) else None
        self._proc = await asyncio.create_subprocess_exec(
            *args,
            stdin=asyncio.subprocess.DEVNULL,
            stdout=stdio_target,
            stderr=asyncio.subprocess.DEVNULL if (suppress_stdio or stream.audio_only) else None,
            start_new_session=True,
            preexec_fn=_set_parent_death_signal,
        )

        self._ipc = MpvIpcClient(sock_path)
        await self._ipc.connect(timeout=5.0)

        self.state = PlaybackState(
            is_playing=True,
            is_paused=False,
            is_muted=False,
            volume=volume,
            position=start_pos,
            audio_only=stream.audio_only,
            title=title,
            resolution_label="Audio" if stream.audio_only else f"{stream.height}p ({stream.vcodec})",
            subtitle_lang=subtitle.lang if subtitle else None,
        )

    async def toggle_pause(self) -> bool:
        if self._ipc and self._ipc.connected:
            await self._ipc.command("cycle", "pause")
            self.state.is_paused = not self.state.is_paused
        return self.state.is_paused

    async def seek(self, seconds: float) -> None:
        if self._ipc and self._ipc.connected:
            try:
                await self._ipc.command("seek", seconds, "relative")
            except MpvIpcError:
                pass

    async def adjust_volume(self, delta: float) -> float:
        if self._ipc and self._ipc.connected:
            new_vol = max(0.0, min(150.0, self.state.volume + delta))
            await self._ipc.set_property("volume", new_vol)
            self.state.volume = new_vol
            await self.show_osd(f"Volume: {int(new_vol)}%")
        return self.state.volume

    async def toggle_mute(self) -> bool:
        if self._ipc and self._ipc.connected:
            await self._ipc.command("cycle", "mute")
            self.state.is_muted = not self.state.is_muted
            await self.show_osd("Muted" if self.state.is_muted else "Unmuted")
        return self.state.is_muted

    async def set_subtitle(self, track: SubtitleTrack | None) -> None:
        if not self._ipc or not self._ipc.connected:
            return
        if track is None:
            await self._ipc.set_property("sid", "no")
            self.state.subtitle_lang = None
            await self.show_osd("Subtitles: Off")
        else:
            await self._ipc.command("sub-add", track.url, "select", track.name, track.lang)
            self.state.subtitle_lang = track.lang
            await self.show_osd(f"Subtitles: {track.name}")

    async def show_osd(self, text: str, duration_ms: int = 1500) -> None:
        if self._ipc and self._ipc.connected:
            try:
                await self._ipc.command("show-text", text, duration_ms)
            except MpvIpcError:
                pass

    async def refresh_position(self) -> float:
        if self._ipc and self._ipc.connected:
            try:
                pos = await self._ipc.get_property("time-pos")
                if isinstance(pos, (int, float)):
                    self.state.position = float(pos)
                dur = await self._ipc.get_property("duration")
                if isinstance(dur, (int, float)):
                    self.state.duration = float(dur)
            except MpvIpcError:
                pass
        return self.state.position

    async def wait_exit(self) -> int:
        if self._proc is None:
            return 0
        rc = await self._proc.wait()
        self.state.is_playing = False
        return rc

    async def stop(self, force: bool = False) -> None:
        """Gracefully terminate mpv, close IPC, and clean up temp socket dir."""
        if self._ipc is not None:
            if not force and self._ipc.connected:
                try:
                    await self._ipc.command("quit", timeout=0.3)
                except MpvIpcError:
                    pass
            await self._ipc.close()
            self._ipc = None

        if self._proc is not None and self._proc.returncode is None:
            if force:
                try:
                    os.killpg(self._proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                await self._proc.wait()
            else:
                try:
                    await asyncio.wait_for(self._proc.wait(), timeout=0.6)
                except TimeoutError:
                    try:
                        os.killpg(self._proc.pid, signal.SIGTERM)
                    except ProcessLookupError:
                        pass
                    try:
                        await asyncio.wait_for(self._proc.wait(), timeout=0.5)
                    except TimeoutError:
                        try:
                            os.killpg(self._proc.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        await self._proc.wait()
        self._proc = None
        self.state.is_playing = False

        if self._sock_dir and os.path.exists(self._sock_dir):
            shutil.rmtree(self._sock_dir, ignore_errors=True)
            self._sock_dir = None
