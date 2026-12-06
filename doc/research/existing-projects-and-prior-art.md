# Existing Projects and Prior Art

## 1. Research Objective
Survey existing open-source terminal YouTube/media applications to learn what works, what fails, and where termTube differentiates itself.

## 2. Date of Investigation
2026-12-06

## 3. System and Software Versions Examined
Evaluated via public repositories and documentation as of 2026-12-06.

## 4. Technologies Investigated
- `ytfzf` (POSIX shell + fzf + mpv)
- `yt-x` (`Benexl/yt-x`, POSIX shell + fzf + mpv)
- `ytermusic` (`ccgauche/ytermusic`, Rust TUI for YouTube Music)
- `tplay` (`maxcurzi/tplay`, Rust ASCII/character video player)

## 5. Technical Findings
1. **`ytfzf` / `yt-x`:** Shell scripts gluing `yt-dlp`, `fzf`, and `mpv`. Typically open a separate GUI `mpv` window; when forced into terminal mode (`vo=tct`), they suffer high CPU and mosaic output, and offer no integrated playback UI, hardware-aware codec filtering, or unified config/history UX.
2. **`ytermusic`:** Demonstrates that a dedicated Rust/TUI YouTube client feels much more cohesive than `fzf` wrappers, but is audio-only (YouTube Music).
3. **`tplay`:** Renders video as ASCII/Unicode characters in the terminal—explicitly the approach termTube rejects due to blurry mosaic output and high CPU.

## 6. Advantages of Prior Art
- Validates `yt-dlp` + `mpv` as the most reliable extraction and playback foundation.

## 7. Disadvantages / Gaps in Prior Art
- None combine: (a) integrated TUI search/metadata/thumbnails, (b) in-terminal pixel video via Kitty Graphics Protocol (`t=s` / `t=d`), (c) VA-API hardware-aware codec selection, and (d) integrated IPC playback controls + audio-only mode.

## 8. Compatibility Findings
- `yt-dlp` + `mpv` subprocess architecture is proven across Linux distributions.

## 9. Performance Findings
- Character-based renderers (`tct`, `tplay`) consistently consume high CPU for low visual fidelity.

## 10. Sources and Direct URLs
- ytfzf: https://github.com/pystardust/ytfzf
- yt-x: https://github.com/Benexl/yt-x
- ytermusic: https://github.com/ccgauche/ytermusic
- tplay: https://github.com/maxcurzi/tplay

## 11. Final Recommendation
Build termTube as a standalone TUI application (not a shell/fzf wrapper) that pairs a clean TUI with `yt-dlp` extraction, hardware-aware format selection, and `mpv --vo=kitty` IPC-controlled playback.

## 12. Unresolved Questions
- None.
