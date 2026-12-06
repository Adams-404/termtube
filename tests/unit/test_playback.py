"""Tests for mpv argument building and live IPC playback lifecycle."""

import subprocess
from pathlib import Path

import pytest

from termtube.extraction.resolver import SelectedStream
from termtube.hardware.detector import HardwareCapabilities, TerminalCapabilities
from termtube.playback.manager import PlaybackManager, build_mpv_args


def test_build_mpv_args_kitty_shm():
    stream = SelectedStream("https://ex/v", "https://ex/a", 360, "vp9", "opus", True, False)
    hw = HardwareCapabilities(vaapi_available=True, decode_codecs=frozenset({"vp9"}))
    term = TerminalCapabilities("kitty", True, True, False, 100, 30, 800, 600)

    args = build_mpv_args(stream, "/tmp/test.sock", hw, term, title="Test")
    assert "--vo=kitty" in args
    assert "--vo-kitty-use-shm=yes" in args
    assert "--hwdec=vaapi-copy" in args
    assert "--audio-file=https://ex/a" in args
    assert "--no-input-terminal" in args


def test_build_mpv_args_konsole_no_shm():
    stream = SelectedStream("https://ex/v", None, 360, "h264", "aac", True, False)
    hw = HardwareCapabilities(vaapi_available=True, decode_codecs=frozenset({"h264"}))
    term = TerminalCapabilities("konsole", True, False, True, 80, 24, 640, 360)

    args = build_mpv_args(stream, "/tmp/test.sock", hw, term)
    assert "--vo=kitty" in args
    assert "--vo-kitty-use-shm=no" in args
    assert "--vf=fps=20" in args
    assert "--alang=en,eng,und" in args


def test_build_mpv_args_audio_only_works_without_kitty():
    stream = SelectedStream(None, "https://ex/a", None, "none", "opus", False, True)
    hw = HardwareCapabilities()
    term = TerminalCapabilities("gnome-terminal", False, False, False, 80, 24, 0, 0)

    args = build_mpv_args(stream, "/tmp/test.sock", hw, term)
    assert "--no-video" in args
    assert "--vo=kitty" not in args


def test_build_mpv_args_rejects_unsupported_terminal_for_video():
    stream = SelectedStream("https://ex/v", None, 360, "h264", "aac", True, False)
    hw = HardwareCapabilities()
    term = TerminalCapabilities("gnome-terminal", False, False, False, 80, 24, 0, 0)

    with pytest.raises(ValueError, match="does not support Kitty graphics"):
        build_mpv_args(stream, "/tmp/test.sock", hw, term)


@pytest.mark.asyncio
async def test_live_mpv_ipc_lifecycle(tmp_path: Path):
    """Integration test: spawn real mpv, control via JSON IPC, and verify clean cleanup."""
    clip = tmp_path / "sample.mp4"
    subprocess.run(
        [
            "ffmpeg", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=15:duration=4",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=4",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-y", str(clip),
        ],
        check=True,
    )

    stream = SelectedStream(str(clip), None, 180, "h264", "aac", False, False)
    hw = HardwareCapabilities()
    term = TerminalCapabilities("kitty", True, True, False, 80, 24, 320, 180)

    mgr = PlaybackManager()
    try:
        await mgr.start(
            stream,
            hw,
            term,
            title="Pytest Clip",
            alt_screen=False,
            suppress_stdio=True,
            headless_ao=True,
        )
        assert mgr.is_running
        # Wait briefly for mpv to finish demuxing the local file
        for _ in range(20):
            await mgr.refresh_position()
            if mgr.state.duration > 0:
                break
            await __import__("asyncio").sleep(0.05)

        paused = await mgr.toggle_pause()
        assert paused is True
        paused = await mgr.toggle_pause()
        assert paused is False
        vol = await mgr.adjust_volume(-20)
        assert vol == 80.0
        muted = await mgr.toggle_mute()
        assert muted is True
        await mgr.seek(1.0)
        pos = await mgr.refresh_position()
        assert pos >= 0.0
    finally:
        await mgr.stop()
        assert not mgr.is_running
