"""Hardware video decoding and terminal graphics capability detection."""

from __future__ import annotations

import fcntl
import os
import re
import shutil
import struct
import subprocess
import sys
import termios
from dataclasses import dataclass, field


@dataclass(frozen=True)
class HardwareCapabilities:
    """Detected hardware video decoding capabilities."""

    vaapi_available: bool = False
    driver: str = ""
    decode_codecs: frozenset[str] = field(default_factory=frozenset)

    @property
    def supports_h264(self) -> bool:
        return "h264" in self.decode_codecs

    @property
    def supports_vp9(self) -> bool:
        return "vp9" in self.decode_codecs

    @property
    def supports_hevc(self) -> bool:
        return "hevc" in self.decode_codecs

    @property
    def supports_av1(self) -> bool:
        return "av1" in self.decode_codecs

    @property
    def preferred_hwdec(self) -> str:
        """Return 'vaapi-copy' when VA-API decode is available, else 'no'."""
        return "vaapi-copy" if self.vaapi_available and self.decode_codecs else "no"


@dataclass(frozen=True)
class TerminalCapabilities:
    """Detected terminal emulator graphics and dimension capabilities."""

    terminal_name: str
    kitty_graphics: bool
    kitty_shm: bool
    sixel: bool
    cols: int
    rows: int
    width_px: int
    height_px: int

    @property
    def supports_pixel_video(self) -> bool:
        return self.kitty_graphics

    @property
    def recommended_max_height(self) -> int:
        """Recommend max stream height based on terminal support and pixel height."""
        if not self.kitty_graphics:
            return 0
        if not self.kitty_shm:
            # Inline base64 (e.g., Konsole) works best at <=480p to avoid PTY saturation
            return min(480, self.height_px or 480)
        if self.height_px >= 720:
            return 720
        if self.height_px >= 480:
            return 480
        return 360


def parse_vainfo_output(output: str) -> HardwareCapabilities:
    """Parse `vainfo` stdout/stderr into HardwareCapabilities."""
    codecs: set[str] = set()
    driver = ""

    driver_match = re.search(r"Driver version:\s*(.+)", output)
    if driver_match:
        driver = driver_match.group(1).strip()

    for line in output.splitlines():
        if "VAEntrypointVLD" not in line:
            continue
        upper = line.upper()
        if "VAPROFILEH264" in upper:
            codecs.add("h264")
        elif "VAPROFILEVP9" in upper:
            codecs.add("vp9")
        elif "VAPROFILEHEVC" in upper:
            codecs.add("hevc")
        elif "VAPROFILEAV1" in upper:
            codecs.add("av1")
        elif "VAPROFILEVP8" in upper:
            codecs.add("vp8")

    return HardwareCapabilities(
        vaapi_available=bool(codecs),
        driver=driver,
        decode_codecs=frozenset(codecs),
    )


def detect_hardware() -> HardwareCapabilities:
    """Run `vainfo` (read-only) to inspect VA-API hardware decoding support."""
    if not shutil.which("vainfo"):
        return HardwareCapabilities()
    try:
        proc = subprocess.run(
            ["vainfo"],
            capture_output=True,
            text=True,
            timeout=3,
        )
        combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
        return parse_vainfo_output(combined)
    except (OSError, subprocess.SubprocessError):
        return HardwareCapabilities()


def get_terminal_dimensions() -> tuple[int, int, int, int]:
    """Return (cols, rows, width_px, height_px) via TIOCGWINSZ with safe fallback."""
    try:
        fd = sys.stdout.fileno()
        packed = fcntl.ioctl(fd, termios.TIOCGWINSZ, b"\x00" * 8)
        rows, cols, xpixel, ypixel = struct.unpack("HHHH", packed)
        if cols > 0 and rows > 0:
            return cols, rows, xpixel, ypixel
    except (OSError, ValueError):
        pass
    size = shutil.get_terminal_size((80, 24))
    return size.columns, size.lines, 0, 0


def detect_terminal(env: dict[str, str] | None = None) -> TerminalCapabilities:
    """Identify the active terminal emulator and its graphics protocol capabilities."""
    e = env if env is not None else os.environ
    cols, rows, w_px, h_px = get_terminal_dimensions()

    term = e.get("TERM", "")
    term_program = e.get("TERM_PROGRAM", "")

    if e.get("KITTY_WINDOW_ID") or term == "xterm-kitty":
        return TerminalCapabilities(
            terminal_name="kitty",
            kitty_graphics=True,
            kitty_shm=True,
            sixel=False,
            cols=cols,
            rows=rows,
            width_px=w_px,
            height_px=h_px,
        )

    if e.get("GHOSTTY_RESOURCES_DIR") or "ghostty" in term_program.lower():
        return TerminalCapabilities(
            terminal_name="ghostty",
            kitty_graphics=True,
            kitty_shm=True,
            sixel=False,
            cols=cols,
            rows=rows,
            width_px=w_px,
            height_px=h_px,
        )

    if e.get("WEZTERM_EXECUTABLE") or "wezterm" in term_program.lower():
        return TerminalCapabilities(
            terminal_name="wezterm",
            kitty_graphics=True,
            kitty_shm=False,
            sixel=True,
            cols=cols,
            rows=rows,
            width_px=w_px,
            height_px=h_px,
        )

    if e.get("KONSOLE_VERSION") or e.get("KONSOLE_DBUS_SERVICE"):
        return TerminalCapabilities(
            terminal_name="konsole",
            kitty_graphics=True,
            kitty_shm=False,  # Konsole intentionally omits t=s shared memory
            sixel=True,
            cols=cols,
            rows=rows,
            width_px=w_px,
            height_px=h_px,
        )

    name = term_program or term or "unknown"
    return TerminalCapabilities(
        terminal_name=name,
        kitty_graphics=False,
        kitty_shm=False,
        sixel=False,
        cols=cols,
        rows=rows,
        width_px=w_px,
        height_px=h_px,
    )
