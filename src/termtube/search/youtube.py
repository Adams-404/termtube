"""YouTube search engine powered by yt-dlp."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

import yt_dlp


@dataclass(frozen=True)
class VideoResult:
    """Normalized YouTube search result."""

    video_id: str
    title: str
    channel: str
    duration_seconds: int | None
    duration_text: str
    thumbnail_url: str | None
    url: str
    view_count: int | None = None


def format_duration(seconds: int | float | None) -> str:
    """Format duration in seconds as HH:MM:SS or MM:SS."""
    if seconds is None:
        return "LIVE"
    total = max(0, int(seconds))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def _pick_thumbnail(entry: dict[str, Any]) -> str | None:
    if entry.get("thumbnail"):
        return str(entry["thumbnail"])
    thumbs = entry.get("thumbnails")
    if isinstance(thumbs, list) and thumbs:
        last = thumbs[-1]
        if isinstance(last, dict) and last.get("url"):
            return str(last["url"])
    return None


def _search_sync(query: str, max_results: int) -> list[VideoResult]:
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,
        "skip_download": True,
        "noplaylist": True,
    }
    search_expr = f"ytsearch{max_results}:{query}"
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(search_expr, download=False)

    entries = (info or {}).get("entries") or []
    results: list[VideoResult] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        vid = str(entry.get("id") or "")
        if not vid:
            continue
        duration = entry.get("duration")
        url = str(entry.get("url") or f"https://www.youtube.com/watch?v={vid}")
        if not url.startswith("http"):
            url = f"https://www.youtube.com/watch?v={vid}"
        results.append(
            VideoResult(
                video_id=vid,
                title=str(entry.get("title") or "Untitled"),
                channel=str(entry.get("channel") or entry.get("uploader") or "Unknown"),
                duration_seconds=int(duration) if isinstance(duration, (int, float)) else None,
                duration_text=format_duration(duration),
                thumbnail_url=_pick_thumbnail(entry),
                url=url,
                view_count=int(entry["view_count"]) if isinstance(entry.get("view_count"), (int, float)) else None,
            )
        )
    return results


class SearchEngine:
    """Async YouTube search interface."""

    async def search(self, query: str, max_results: int = 15) -> list[VideoResult]:
        """Search YouTube asynchronously without blocking the event loop."""
        cleaned = query.strip()
        if not cleaned:
            return []
        return await asyncio.to_thread(_search_sync, cleaned, max_results)
