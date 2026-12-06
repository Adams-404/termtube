"""Integration tests for TermTubeApp Textual UI."""

from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from termtube.config import AppConfig
from termtube.hardware.detector import HardwareCapabilities, TerminalCapabilities
from termtube.history import HistoryManager
from termtube.search import VideoResult
from termtube.ui import TermTubeApp


@pytest.mark.asyncio
async def test_tui_search_and_navigation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    cfg = AppConfig()
    hm = HistoryManager(tmp_path / "history.db")
    hw = HardwareCapabilities(vaapi_available=True, decode_codecs=frozenset({"h264", "vp9"}))
    term = TerminalCapabilities("kitty", True, True, False, 100, 30, 800, 600)

    app = TermTubeApp(config=cfg, hw_caps=hw, term_caps=term, history=hm)
    app.search_engine.search = AsyncMock(  # type: ignore[method-assign]
        return_value=[
            VideoResult("v1", "First Video", "Chan A", 120, "2:00", None, "https://youtu.be/v1"),
            VideoResult("v2", "Second Video", "Chan B", 240, "4:00", None, "https://youtu.be/v2"),
        ]
    )

    async with app.run_test() as pilot:
        await pilot.press("f", "o", "o", "enter")
        await pilot.pause()
        assert len(app.results) == 2
        assert app.selected_video is not None
        assert app.selected_video.video_id == "v1"

        await pilot.press("r")
        await pilot.pause()
        # Select first item (144p) in ResolutionModal
        await pilot.press("enter")
        await pilot.pause()
        assert app.config.preferred_resolution == 144

        await pilot.press("h")
        await pilot.pause()
        await pilot.press("escape")
        await pilot.pause()
