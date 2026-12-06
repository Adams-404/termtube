"""Dependency checks, user-friendly error formatting, and local diagnostic logging."""

from __future__ import annotations

import logging
import os
import shutil
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DependencyStatus:
    name: str
    found: bool
    path: str | None
    required: bool
    install_hint: str


def check_dependencies() -> list[DependencyStatus]:
    """Check required and optional system binaries."""
    specs = [
        ("mpv", True, "sudo dnf install mpv"),
        ("yt-dlp", True, "sudo dnf install yt-dlp"),
        ("ffmpeg", False, "sudo dnf install ffmpeg"),
        ("vainfo", False, "sudo dnf install libva-utils intel-media-driver"),
    ]
    return [
        DependencyStatus(
            name=name,
            found=(p := shutil.which(name)) is not None,
            path=p,
            required=req,
            install_hint=hint,
        )
        for name, req, hint in specs
    ]


def format_user_error(exc: Exception) -> str:
    """Convert raw exceptions into concise, actionable user-facing messages."""
    msg = str(exc).strip()
    low = msg.lower()
    if "sign in to confirm your age" in low or "age" in low and "restricted" in low:
        return "This video is age-restricted and cannot be played without authentication."
    if "video unavailable" in low or "private video" in low:
        return "This video is unavailable or private."
    if "network" in low or "timed out" in low or "name or service not known" in low:
        return "Network error: check your internet connection and try again."
    if "does not support kitty graphics" in low:
        return msg
    if "no video stream" in low or "no audio stream" in low:
        return "No compatible media streams were found for this video."
    return msg or exc.__class__.__name__


def setup_logging(debug: bool = False) -> logging.Logger:
    """Configure local diagnostic file logging (never logs credentials)."""
    state_dir = Path(os.environ.get("XDG_STATE_HOME") or (Path.home() / ".local" / "state")) / "termtube"
    state_dir.mkdir(parents=True, exist_ok=True)
    log_path = state_dir / "termtube.log"

    logger = logging.getLogger("termtube")
    logger.setLevel(logging.DEBUG if debug else logging.INFO)
    if not logger.handlers:
        handler = logging.FileHandler(log_path, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
        logger.addHandler(handler)
    return logger
