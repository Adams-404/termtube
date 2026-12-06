"""Phase 6 reliability tests: repeated playback, socket cleanup, and error recovery."""

import os
import subprocess
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from termtube.config import AppConfig
from termtube.extraction.resolver import FormatOption, ResolvedMedia, SelectedStream
from termtube.hardware.detector import HardwareCapabilities, TerminalCapabilities
from termtube.history import HistoryManager
from termtube.playback.manager import PlaybackManager
from termtube.search import VideoResult
from termtube.ui import TermTubeApp


@pytest.mark.asyncio
async def test_repeated_playback_no_leaked_sockets(tmp_path: Path):
    """Verify repeated start/stop cycles leave no orphan mpv processes or temp socket dirs."""
    clip = tmp_path / "repeat.mp4"
    subprocess.run(
        [
            "ffmpeg", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=15:duration=2",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-y", str(clip),
        ],
        check=True,
    )

    stream = SelectedStream(str(clip), None, 180, "h264", "aac", False, False)
    hw = HardwareCapabilities()
    term = TerminalCapabilities("kitty", True, True, False, 80, 24, 320, 180)
    mgr = PlaybackManager()

    for _ in range(3):
        await mgr.start(stream, hw, term, alt_screen=False, suppress_stdio=True, headless_ao=True)
        sock_dir = mgr._sock_dir
        assert sock_dir is not None and os.path.exists(sock_dir)
        await mgr.stop()
        assert not mgr.is_running
        assert not os.path.exists(sock_dir)


@pytest.mark.asyncio
async def test_tui_handles_search_error_gracefully(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    app = TermTubeApp(
        config=AppConfig(),
        hw_caps=HardwareCapabilities(),
        term_caps=TerminalCapabilities("gnome-terminal", False, False, False, 80, 24, 0, 0),
        history=HistoryManager(tmp_path / "history.db"),
    )
    app.search_engine.search = AsyncMock(side_effect=RuntimeError("Video unavailable"))  # type: ignore[method-assign]

    async with app.run_test() as pilot:
        await pilot.press("t", "e", "s", "t", "enter")
        await pilot.pause()
        msg_widget = app.query_one("#status-message")
        assert "unavailable" in str(msg_widget.render()).lower()


@pytest.mark.asyncio
async def test_tui_audio_only_fallback_on_unsupported_terminal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    app = TermTubeApp(
        config=AppConfig(),
        hw_caps=HardwareCapabilities(),
        term_caps=TerminalCapabilities("gnome-terminal", False, False, False, 80, 24, 0, 0),
        history=HistoryManager(tmp_path / "history.db"),
    )
    app.search_engine.search = AsyncMock(  # type: ignore[method-assign]
        return_value=[VideoResult("v1", "Clip", "Chan", 10, "0:10", None, "https://youtu.be/v1")]
    )
    app.resolver.resolve = AsyncMock(  # type: ignore[method-assign]
        return_value=ResolvedMedia(
            "v1", "Clip", "Chan", 10, None,
            formats=(FormatOption("251", "https://ex/a", "webm", None, None, "none", "opus", 128.0),),
        )
    )
    app.audio_mgr.start = AsyncMock()  # type: ignore[method-assign]

    async with app.run_test() as pilot:
        await pilot.press("c", "l", "i", "p", "enter")
        await pilot.pause()
        await pilot.press("a")
        await pilot.pause()
        assert app.audio_mgr.start.called
