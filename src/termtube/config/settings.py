"""Local XDG configuration manager for termTube."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class AppConfig:
    """User preferences stored locally without telemetry or plain-text secrets."""

    preferred_resolution: int = 360  # 0 means Best available
    preferred_audio_quality: str = "best"
    default_volume: int = 100
    default_audio_only: bool = False
    rendering_backend: str = "auto"  # auto | kitty-shm | kitty-direct | audio-only
    hwdec_mode: str = "auto"  # auto | vaapi-copy | no
    max_search_results: int = 15


def get_config_path() -> Path:
    base = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))
    return base / "termtube" / "config.json"


def load_config(path: Path | None = None) -> AppConfig:
    cfg_path = path or get_config_path()
    if not cfg_path.exists():
        return AppConfig()
    try:
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return AppConfig()
        defaults = AppConfig()
        return AppConfig(
            preferred_resolution=int(data.get("preferred_resolution", defaults.preferred_resolution)),
            preferred_audio_quality=str(data.get("preferred_audio_quality", defaults.preferred_audio_quality)),
            default_volume=max(0, min(150, int(data.get("default_volume", defaults.default_volume)))),
            default_audio_only=bool(data.get("default_audio_only", defaults.default_audio_only)),
            rendering_backend=str(data.get("rendering_backend", defaults.rendering_backend)),
            hwdec_mode=str(data.get("hwdec_mode", defaults.hwdec_mode)),
            max_search_results=max(5, min(50, int(data.get("max_search_results", defaults.max_search_results)))),
        )
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return AppConfig()


def save_config(config: AppConfig, path: Path | None = None) -> None:
    cfg_path = path or get_config_path()
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(json.dumps(asdict(config), indent=2) + "\n", encoding="utf-8")
