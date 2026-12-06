# TUI Framework Comparison

## 1. Research Objective
Compare TUI frameworks for rendering search UI, metadata, thumbnails, and integrating cleanly with `mpv --vo=kitty` playback without terminal corruption.

## 2. Date of Investigation
2026-12-06

## 3. System and Software Versions Examined
- Textual (Python)
- Rich + prompt_toolkit (Python)
- Ratatui (Rust)
- Bubble Tea (Go)

## 4. Technologies Investigated
Textual, Rich, `prompt_toolkit`, Ratatui, Bubble Tea.

## 5. Technical Findings
- **Textual:** Full async event loop, responsive CSS-like grid/flex layout, built-in `Input`, `DataTable`/`ListView`, worker threads/coroutines, and `App.suspend()` context manager that cleanly exits alternate screen / raw mode so an external process (`mpv --vo=kitty`) can own the terminal, then restores the TUI seamlessly on return.
- **Rich:** Output-only library (no input/event loop); insufficient alone for interactive navigation.
- **prompt_toolkit:** Great for line editing, but lacks Textual's structured layout and reactive widget model.
- **Ratatui:** Excellent immediate-mode Rust framework with `ratatui-image` for thumbnails, but requires Rust compilation and subprocess `yt-dlp`.

## 6. Advantages of Textual
- Native async integration with `asyncio` (ideal for `yt-dlp` background search and `mpv` IPC).
- `App.suspend()` guarantees clean terminal state handoff and recovery.
- Rapid development of clean, responsive layouts.

## 7. Disadvantages
- Drawing Textual widgets *simultaneously* over an active `mpv --vo=kitty` video area risks cursor-position collisions unless stdout is isolated or `App.suspend()` is used during playback.

## 8. Compatibility Findings
- Works across Kitty, Konsole, and GNOME Terminal.

## 9. Performance Findings
- Textual idle CPU usage is near 0% when event-driven.

## 10. Sources and Direct URLs
- Textual documentation: https://textual.textualize.io/
- Ratatui documentation: https://ratatui.rs/

## 11. Final Recommendation
Use **Textual** for the main TUI, and use `App.suspend()` (or an isolated playback controller with raw-key forwarding to `mpv` IPC + `mpv` OSD) during video playback so the TUI never corrupts the Kitty graphics viewport.

## 12. Unresolved Questions
- Test `textual-kitty` or direct Kitty APC escape sequences for thumbnail previews in the search screen.
