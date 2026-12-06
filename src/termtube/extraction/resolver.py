"""YouTube stream resolution and hardware-aware format selection."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any

import yt_dlp

from termtube.hardware.detector import HardwareCapabilities

STANDARD_HEIGHTS = (144, 240, 360, 480, 720, 1080)


def _normalize_vcodec(vcodec: str | None) -> str:
    if not vcodec or vcodec == "none":
        return "none"
    low = vcodec.lower()
    if low.startswith("vp9") or low.startswith("vp09"):
        return "vp9"
    if low.startswith("avc1") or low.startswith("h264"):
        return "h264"
    if low.startswith("av01") or low.startswith("av1"):
        return "av1"
    if low.startswith("hev1") or low.startswith("hvc1") or low.startswith("hevc"):
        return "hevc"
    return low


@dataclass(frozen=True)
class FormatOption:
    """A single video or audio stream format."""

    format_id: str
    url: str
    ext: str
    height: int | None
    fps: float | None
    vcodec: str
    acodec: str
    tbr: float | None
    language: str | None = None
    format_note: str = ""

    @property
    def has_video(self) -> bool:
        return self.vcodec != "none" and (self.height or 0) > 0

    @property
    def has_audio(self) -> bool:
        return self.acodec != "none"


@dataclass(frozen=True)
class SubtitleTrack:
    """An available subtitle track."""

    lang: str
    name: str
    url: str
    ext: str
    is_auto: bool = False


@dataclass(frozen=True)
class ResolvedMedia:
    """Full resolved metadata, formats, and subtitles for a video."""

    video_id: str
    title: str
    channel: str
    duration_seconds: int | None
    thumbnail_url: str | None
    formats: tuple[FormatOption, ...] = field(default_factory=tuple)
    subtitles: tuple[SubtitleTrack, ...] = field(default_factory=tuple)

    @property
    def available_heights(self) -> list[int]:
        """Return sorted unique standard-friendly heights actually available."""
        heights = {f.height for f in self.formats if f.has_video and f.height}
        return sorted(heights)

    @property
    def quality_labels(self) -> list[str]:
        """Return UI-ready quality options restricted to available resolutions."""
        avail = set(self.available_heights)
        labels = [f"{h}p" for h in STANDARD_HEIGHTS if h in avail]
        if not labels and avail:
            labels = [f"{h}p" for h in sorted(avail)]
        labels.append("Best")
        return labels


@dataclass(frozen=True)
class SelectedStream:
    """Final chosen video/audio stream URLs for playback."""

    video_url: str | None
    audio_url: str | None
    height: int | None
    vcodec: str
    acodec: str
    is_hw_accelerated: bool
    audio_only: bool


def _is_codec_hw_accelerated(codec: str, hw_caps: HardwareCapabilities) -> bool:
    if not hw_caps.vaapi_available:
        return False
    return codec in hw_caps.decode_codecs


def _codec_rank(codec: str, hw_caps: HardwareCapabilities) -> int:
    """Higher rank is better. Avoid unaccelerated AV1 when VP9/H.264 exist."""
    if _is_codec_hw_accelerated(codec, hw_caps):
        if codec == "vp9":
            return 40
        if codec == "h264":
            return 35
        if codec == "hevc":
            return 30
        if codec == "av1":
            return 45
    # Software fallback rankings
    if codec == "h264":
        return 20
    if codec == "vp9":
        return 15
    if codec == "av1":
        return 5
    return 10


def _audio_rank(fmt: FormatOption, preferred_lang: str = "en") -> tuple[int, int, float]:
    lang = (fmt.language or "").lower()
    note = fmt.format_note.lower()
    is_pref = lang == preferred_lang or lang.startswith(f"{preferred_lang}-")
    is_orig = "original" in note or "default" in note

    if is_pref and is_orig:
        lang_score = 4
    elif is_pref:
        lang_score = 3
    elif is_orig or not lang:
        lang_score = 2
    else:
        lang_score = 0

    ac = fmt.acodec.lower()
    codec_score = 3 if "opus" in ac else (2 if "mp4a" in ac or "aac" in ac else 1)
    return (lang_score, codec_score, fmt.tbr or 0.0)


def select_stream(
    media: ResolvedMedia,
    target_height: int | None,
    hw_caps: HardwareCapabilities,
    audio_only: bool = False,
    preferred_lang: str = "en",
    prefer_low_fps: bool = False,
) -> SelectedStream:
    """Select the best video + audio stream pair respecting hardware decode capabilities."""
    audio_candidates = [f for f in media.formats if f.has_audio and not f.has_video]
    if not audio_candidates:
        audio_candidates = [f for f in media.formats if f.has_audio]

    best_audio = max(audio_candidates, key=lambda f: _audio_rank(f, preferred_lang)) if audio_candidates else None

    if audio_only:
        if not best_audio:
            raise ValueError("No audio stream available for this video.")
        return SelectedStream(
            video_url=None,
            audio_url=best_audio.url,
            height=None,
            vcodec="none",
            acodec=best_audio.acodec,
            is_hw_accelerated=False,
            audio_only=True,
        )

    video_candidates = [f for f in media.formats if f.has_video]
    if not video_candidates:
        raise ValueError("No video stream available for this video.")

    if target_height is not None:
        le_candidates = [f for f in video_candidates if (f.height or 0) <= target_height]
        pool = le_candidates if le_candidates else video_candidates
    else:
        pool = video_candidates

    def _video_score(fmt: FormatOption) -> tuple[int, int, int, float, float]:
        # 1. Exact or closest height <= target
        h = fmt.height or 0
        # 2. Hardware-accelerated codec rank
        c_rank = _codec_rank(fmt.vcodec, hw_caps)
        # 3. Avoid >30fps when PTY-bound (e.g. Konsole inline mode)
        fps_val = fmt.fps or 0.0
        fps_ok = 1 if (not prefer_low_fps or fps_val <= 30.0) else 0
        return (h, c_rank, fps_ok, fps_val, fmt.tbr or 0.0)

    best_video = max(pool, key=_video_score)
    audio_url = None
    acodec = best_video.acodec

    if not best_video.has_audio:
        if best_audio:
            audio_url = best_audio.url
            acodec = best_audio.acodec
    elif best_audio and (best_audio.tbr or 0) > (best_video.tbr or 0):
        # Keep muxed audio if already present; separate audio if video-only
        pass

    return SelectedStream(
        video_url=best_video.url,
        audio_url=audio_url,
        height=best_video.height,
        vcodec=best_video.vcodec,
        acodec=acodec,
        is_hw_accelerated=_is_codec_hw_accelerated(best_video.vcodec, hw_caps),
        audio_only=False,
    )


def _parse_subtitles(info: dict[str, Any]) -> tuple[SubtitleTrack, ...]:
    tracks: list[SubtitleTrack] = []
    for is_auto, key in ((False, "subtitles"), (True, "automatic_captions")):
        raw_map = info.get(key) or {}
        if not isinstance(raw_map, dict):
            continue
        for lang, items in raw_map.items():
            if not isinstance(items, list) or not items:
                continue
            # Prefer vtt or srt
            chosen = next(
                (it for it in items if isinstance(it, dict) and it.get("ext") in ("vtt", "srt") and it.get("url")),
                None,
            )
            if chosen is None:
                chosen = next((it for it in items if isinstance(it, dict) and it.get("url")), None)
            if chosen:
                tracks.append(
                    SubtitleTrack(
                        lang=str(lang),
                        name=str(chosen.get("name") or lang),
                        url=str(chosen["url"]),
                        ext=str(chosen.get("ext") or "vtt"),
                        is_auto=is_auto,
                    )
                )
    return tuple(tracks)


def _resolve_sync(video_url: str) -> ResolvedMedia:
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": True,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(video_url, download=False)

    if not isinstance(info, dict):
        raise ValueError("Failed to extract video metadata.")

    raw_formats = info.get("formats") or []
    formats: list[FormatOption] = []
    for f in raw_formats:
        if not isinstance(f, dict) or not f.get("url"):
            continue
        proto = str(f.get("protocol") or "")
        if proto.startswith("mhtml"):
            continue
        formats.append(
            FormatOption(
                format_id=str(f.get("format_id") or ""),
                url=str(f["url"]),
                ext=str(f.get("ext") or ""),
                height=int(f["height"]) if isinstance(f.get("height"), (int, float)) else None,
                fps=float(f["fps"]) if isinstance(f.get("fps"), (int, float)) else None,
                vcodec=_normalize_vcodec(f.get("vcodec")),
                acodec=str(f.get("acodec") or "none"),
                tbr=float(f["tbr"]) if isinstance(f.get("tbr"), (int, float)) else None,
                language=str(f["language"]) if f.get("language") else None,
                format_note=str(f.get("format_note") or ""),
            )
        )

    return ResolvedMedia(
        video_id=str(info.get("id") or ""),
        title=str(info.get("title") or "Untitled"),
        channel=str(info.get("channel") or info.get("uploader") or "Unknown"),
        duration_seconds=int(info["duration"]) if isinstance(info.get("duration"), (int, float)) else None,
        thumbnail_url=str(info["thumbnail"]) if info.get("thumbnail") else None,
        formats=tuple(formats),
        subtitles=_parse_subtitles(info),
    )


class StreamResolver:
    """Async stream metadata, format, and subtitle resolver."""

    async def resolve(self, video_url: str) -> ResolvedMedia:
        """Fetch full stream formats and subtitles for a video URL."""
        return await asyncio.to_thread(_resolve_sync, video_url)
