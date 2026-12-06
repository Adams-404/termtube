"""Tests for local configuration, SQLite history, and error formatting."""

from pathlib import Path

from termtube.config import AppConfig, load_config, save_config
from termtube.history import HistoryManager
from termtube.utils import check_dependencies, format_user_error


def test_config_roundtrip(tmp_path: Path):
    cfg_path = tmp_path / "config.json"
    cfg = AppConfig(preferred_resolution=720, default_volume=85, default_audio_only=True)
    save_config(cfg, cfg_path)

    loaded = load_config(cfg_path)
    assert loaded.preferred_resolution == 720
    assert loaded.default_volume == 85
    assert loaded.default_audio_only is True


def test_config_corrupt_falls_back_to_defaults(tmp_path: Path):
    cfg_path = tmp_path / "bad.json"
    cfg_path.write_text("{not valid json", encoding="utf-8")
    loaded = load_config(cfg_path)
    assert loaded.preferred_resolution == 360


def test_history_search_and_played(tmp_path: Path):
    db_path = tmp_path / "history.db"
    hm = HistoryManager(db_path)

    hm.add_search("rust tui")
    hm.add_search("fedora 45")
    hm.add_search("rust tui")
    assert hm.recent_searches(5) == ["rust tui", "fedora 45"]

    hm.add_played("vid1", "Title 1", "Chan 1", "3:15", "https://youtu.be/vid1")
    hm.add_played("vid2", "Title 2", "Chan 2", "5:00", "https://youtu.be/vid2")
    played = hm.recent_played(5)
    assert [p.video_id for p in played] == ["vid2", "vid1"]


def test_format_user_error():
    assert "age-restricted" in format_user_error(RuntimeError("Sign in to confirm your age"))
    assert "unavailable" in format_user_error(RuntimeError("Video unavailable"))
    assert "Network error" in format_user_error(TimeoutError("Connection timed out"))


def test_check_dependencies():
    deps = check_dependencies()
    names = {d.name for d in deps}
    assert {"mpv", "yt-dlp", "ffmpeg", "vainfo"} <= names
