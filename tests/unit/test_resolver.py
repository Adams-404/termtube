"""Tests for hardware-aware stream resolution and format selection."""

import pytest

from termtube.extraction.resolver import FormatOption, ResolvedMedia, select_stream
from termtube.hardware.detector import HardwareCapabilities


def _sample_media() -> ResolvedMedia:
    return ResolvedMedia(
        video_id="abc123",
        title="Test Video",
        channel="Test Channel",
        duration_seconds=120,
        thumbnail_url="https://example.com/thumb.jpg",
        formats=(
            FormatOption("18", "https://ex/18", "mp4", 360, 30.0, "avc1", "mp4a", 500.0),
            FormatOption("243", "https://ex/243", "webm", 360, 30.0, "vp9", "none", 350.0),
            FormatOption("396", "https://ex/396", "mp4", 360, 30.0, "av01", "none", 250.0),
            FormatOption("247", "https://ex/247", "webm", 720, 30.0, "vp9", "none", 1200.0),
            FormatOption("398", "https://ex/398", "mp4", 720, 30.0, "av01", "none", 900.0),
            FormatOption("251", "https://ex/251", "webm", None, None, "none", "opus", 128.0),
        ),
    )


def test_available_resolutions_only_lists_present_formats():
    media = _sample_media()
    assert media.available_heights == [360, 720]
    assert media.quality_labels == ["360p", "720p", "Best"]


def test_select_stream_prefers_vp9_over_av1_on_uhd620():
    hw = HardwareCapabilities(vaapi_available=True, decode_codecs=frozenset({"h264", "vp9"}))
    media = _sample_media()

    sel_720 = select_stream(media, target_height=720, hw_caps=hw)
    assert sel_720.height == 720
    assert sel_720.vcodec == "vp9"
    assert sel_720.is_hw_accelerated is True
    assert sel_720.audio_url == "https://ex/251"


def test_select_stream_360p_avoids_720p_and_av1():
    hw = HardwareCapabilities(vaapi_available=True, decode_codecs=frozenset({"h264", "vp9"}))
    media = _sample_media()

    sel_360 = select_stream(media, target_height=360, hw_caps=hw)
    assert sel_360.height == 360
    assert sel_360.vcodec == "vp9"
    assert sel_360.audio_url == "https://ex/251"


def test_select_stream_audio_only():
    hw = HardwareCapabilities()
    media = _sample_media()

    sel_audio = select_stream(media, target_height=720, hw_caps=hw, audio_only=True)
    assert sel_audio.audio_only is True
    assert sel_audio.video_url is None
    assert sel_audio.audio_url == "https://ex/251"
    assert sel_audio.acodec == "opus"


def test_select_stream_prefers_english_over_dubbed_audio():
    hw = HardwareCapabilities(vaapi_available=True, decode_codecs=frozenset({"vp9"}))
    media = ResolvedMedia(
        video_id="dub1",
        title="MrBeast Test",
        channel="MrBeast",
        duration_seconds=600,
        thumbnail_url=None,
        formats=(
            FormatOption("243", "https://ex/v360", "webm", 360, 30.0, "vp9", "none", 350.0),
            FormatOption("251-es", "https://ex/es", "webm", None, None, "none", "opus", 160.0, language="es", format_note="Spanish"),
            FormatOption("251-en", "https://ex/en", "webm", None, None, "none", "opus", 128.0, language="en", format_note="English original"),
        ),
    )
    sel = select_stream(media, target_height=360, hw_caps=hw)
    assert sel.audio_url == "https://ex/en"


def test_select_stream_raises_when_no_formats():
    empty = ResolvedMedia("x", "Empty", "Ch", 10, None, formats=())
    with pytest.raises(ValueError):
        select_stream(empty, 360, HardwareCapabilities())
