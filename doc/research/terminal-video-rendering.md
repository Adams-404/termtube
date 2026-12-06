# Terminal Video Rendering Research

## 1. Research Objective
Investigate how to render continuous video frames inside a terminal emulator without corrupting the TUI, flickering, or saturating the CPU.

## 2. Date of Investigation
2026-12-06

## 3. System and Software Versions Examined
- `mpv v0.41.0` (`--vo=kitty`)
- `kitty 0.51.1`
- `konsole 26.08.3`

## 4. Technologies Investigated
1. `mpv --vo=kitty` with `--vo-kitty-use-shm=yes` (Kitty SHM `t=s`)
2. `mpv --vo=kitty` with `--vo-kitty-use-shm=no` (Inline direct `t=d`)
3. Kitty Unicode Placeholders (`U=1`)
4. `mpv --vo=tct` (character-based baseline)

## 5. Technical Findings
1. **Rendering Isolation:**
   - When `mpv --vo=kitty` runs with `--vo-kitty-alt-screen=yes`, it takes over the alternate screen buffer and restores the terminal cleanly on exit.
   - When running alongside a TUI status bar, `--vo-kitty-alt-screen=no`, `--vo-kitty-left`, `--vo-kitty-top`, `--vo-kitty-cols`, `--vo-kitty-rows` constrain `mpv` to a specific cell rectangle. However, if the TUI framework also writes to stdout concurrently, ANSI cursor-position races can occur unless stdout writes are synchronized or the TUI suspends its alternate screen during playback (drawing a minimal overlay or using `mpv` OSD/status via IPC).
2. **Frame Transfer Bottleneck:**
   - Sending 30 FPS of 640x360 RGB24 via inline base64 (`t=d`) requires ~27.6 MB/s of base64 text over the PTY.
   - Using SHM (`t=s`) reduces PTY traffic to ~100 bytes per frame (just the SHM object handle and placement command).
3. **Scaling Cost:**
   - Decoding 720p/1080p and software-scaling (`libswscale`) + RGB conversion inside `mpv --vo=kitty` is a major CPU consumer—often larger than the video decode itself. Choosing a stream resolution close to the terminal's pixel size (e.g., 360p or 480p for a half-screen terminal pane, 720p for fullscreen) dramatically cuts CPU usage.

## 6. Advantages
- `mpv --vo=kitty` handles aspect ratio, cell sizing, SHM allocation, and cleanup natively.

## 7. Disadvantages
- `mpv --vo=kitty` does not natively emit Kitty Unicode Placeholders (`U=1`) inside a Ratatui/Textual widget tree; it writes directly to the terminal.

## 8. Compatibility Findings
- Full SHM rendering requires Kitty (or Ghostty). Konsole requires `use-shm=no`.

## 9. Performance Findings
See `doc/benchmarks/baseline-results.md` and `doc/benchmarks/rendering-comparison.md`.

## 10. Sources and Direct URLs
- Kitty Graphics Protocol: https://sw.kovidgoyal.net/kitty/graphics-protocol/
- MPV `vo=kitty` source/docs: https://github.com/mpv-player/mpv/blob/master/DOCS/man/vo.rst

## 11. Final Recommendation
Design the playback screen so the **TUI suspends its full-screen redraw loop during active video playback** (or reserves top/bottom rows and locks stdout), letting `mpv --vo=kitty` own the video region cleanly while receiving control commands via JSON IPC, and restoring the TUI immediately when playback ends (`Q` or EOF).

## 12. Unresolved Questions
- Exact visual flicker behavior of `mpv --vo=kitty` with a 2-row TUI status bar vs. `mpv` OSD in Kitty 0.51.1 and Konsole 26.08.3.
