# Dependency and License Audit

## 1. Research Objective
Audit all candidate runtime and development dependencies, their maintenance status, and license compatibility.

## 2. Date of Investigation
2026-12-06

## 3. System and Software Versions Examined
- `mpv v0.41.0`
- `yt-dlp 2026.10.21`
- `ffmpeg 9.0.2`
- `textual` (PyPI)

## 4. Technologies Investigated
System binaries and Python packages.

## 5. Technical Findings
| Component | Role | License | Maintenance | Notes |
|---|---|---|---|---|
| **mpv** | Media engine (`--vo=kitty`, IPC) | GPL-2.0+ / LGPL-2.1+ | Active | System binary (`v0.41.0`) |
| **yt-dlp** | YouTube search & stream extraction | Unlicense | Active | System binary / Python pkg (`2026.10.21`) |
| **ffmpeg** | Codec/demuxer backend (via mpv) | GPL-2.0+ / LGPL-2.1+ | Active | System binary (`9.0.2`) |
| **textual** | Python TUI framework | MIT | Active | PyPI (`textual`) |
| **httpx** (optional) | Async thumbnail fetch | BSD-3-Clause | Active | Minimal, pure-Python/httpcore |
| **pytest** (dev) | Unit/integration testing | MIT | Active | Dev dependency only |

## 6. Advantages
- Minimal dependency tree; no C compiler or Rust toolchain required at install time for end users.
- All licenses (MIT, BSD-3-Clause, Unlicense, GPL-2.0+ system tools) are standard open-source licenses.

## 7. Disadvantages
- `yt-dlp` must be kept reasonably current by the user/system package manager as YouTube updates its player scripts.

## 8. Compatibility Findings
- All dependencies are available on Fedora 45 via `dnf` / `pip` / `uv`.

## 9. Performance Findings
- N/A.

## 10. Sources and Direct URLs
- mpv license: https://github.com/mpv-player/mpv/blob/master/Copyright
- yt-dlp license: https://github.com/yt-dlp/yt-dlp/blob/master/LICENSE
- Textual license: https://github.com/Textualize/textual/blob/main/LICENSE

## 11. Final Recommendation
Keep Python runtime dependencies minimal (`textual`, `yt-dlp`, `httpx`), rely on system `mpv` and `vainfo`, and license termTube under **MIT** (or GPL-3.0 if preferred; MIT is compatible with invoking `mpv`/`yt-dlp` as subprocesses).

## 12. Unresolved Questions
- Confirm user's preferred repository license (defaulting to MIT in proposal).
