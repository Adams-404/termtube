"""Hardware and terminal capability detection."""

from termtube.hardware.detector import (
    HardwareCapabilities,
    TerminalCapabilities,
    detect_hardware,
    detect_terminal,
    get_terminal_dimensions,
    parse_vainfo_output,
)

__all__ = [
    "HardwareCapabilities",
    "TerminalCapabilities",
    "detect_hardware",
    "detect_terminal",
    "get_terminal_dimensions",
    "parse_vainfo_output",
]
