"""Tests for hardware VA-API and terminal graphics capability detection."""

from termtube.hardware.detector import detect_terminal, parse_vainfo_output


SAMPLE_VAINFO_UHD620 = """
vainfo: Driver version: Intel iHD driver for Intel(R) Gen Graphics - 26.3.5 ()
vainfo: Supported profile and entrypoints
      VAProfileH264Main               :	VAEntrypointVLD
      VAProfileH264High               :	VAEntrypointVLD
      VAProfileHEVCMain               :	VAEntrypointVLD
      VAProfileVP9Profile0            :	VAEntrypointVLD
      VAProfileVP9Profile2            :	VAEntrypointVLD
"""


def test_parse_vainfo_intel_uhd_620():
    caps = parse_vainfo_output(SAMPLE_VAINFO_UHD620)
    assert caps.vaapi_available is True
    assert "26.3.5" in caps.driver
    assert caps.supports_h264 is True
    assert caps.supports_vp9 is True
    assert caps.supports_hevc is True
    assert caps.supports_av1 is False
    assert caps.preferred_hwdec == "vaapi-copy"


def test_parse_vainfo_empty():
    caps = parse_vainfo_output("")
    assert caps.vaapi_available is False
    assert caps.preferred_hwdec == "no"


def test_detect_terminal_kitty():
    caps = detect_terminal({"KITTY_WINDOW_ID": "1", "TERM": "xterm-kitty"})
    assert caps.terminal_name == "kitty"
    assert caps.kitty_graphics is True
    assert caps.kitty_shm is True


def test_detect_terminal_konsole():
    caps = detect_terminal({"KONSOLE_VERSION": "260803", "TERM": "xterm-256color"})
    assert caps.terminal_name == "konsole"
    assert caps.kitty_graphics is True
    assert caps.kitty_shm is False
    assert caps.sixel is True


def test_detect_terminal_unsupported():
    caps = detect_terminal({"TERM": "xterm-256color", "TERM_PROGRAM": "gnome-terminal"})
    assert caps.kitty_graphics is False
    assert caps.kitty_shm is False
    assert caps.recommended_max_height == 0
