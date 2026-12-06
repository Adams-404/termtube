# Terminal Input and Event Handling

## 1. Research Objective
Determine how keyboard input (Space, Arrows, M, Q, F, S, R, H, Ctrl+C) and terminal resize (`SIGWINCH`) events are handled during both TUI navigation and active `mpv` playback.

## 2. Date of Investigation
2026-12-06

## 3. System and Software Versions Examined
- Linux PTY / `termios` / `SIGWINCH`
- `mpv v0.41.0` JSON IPC & terminal input

## 4. Technologies Investigated
- Textual key event loop
- Raw `termios` stdin reader forwarding to `mpv` JSON IPC
- `SIGWINCH` resize handling

## 5. Technical Findings
1. **In Search / Browse Mode:** Textual owns stdin and dispatches key events to widgets.
2. **In Playback Mode:**
   - If `mpv --vo=kitty` runs with stdin disabled (`--no-input-terminal`) while termTube reads raw keys via `termios` and sends IPC commands (`cycle pause`, `seek -5`, `seek 5`, `add volume 5`, `cycle mute`, `quit`), **termTube retains 100% control over keybindings** (`Q` returns to search, `R` opens resolution picker, `S` opens subtitle picker, `H` shows help, `Ctrl+C` cleanly terminates `mpv` and restores terminal).
   - `SIGWINCH` can be trapped to notify `mpv` or restart/reconfigure the Kitty viewport cleanly.

## 6. Advantages
- Prevents `mpv`'s default keybindings from conflicting with termTube's UX.
- Guarantees `Ctrl+C` and `SIGTERM` always restore terminal state (`termios`, alternate screen, cursor visibility) and kill child processes.

## 7. Disadvantages
- Requires a small, well-tested `termios` raw-mode context manager (`try...finally` restoration) during suspended-TUI playback.

## 8. Compatibility Findings
- Standard POSIX `termios` + `signal.SIGWINCH` on Fedora Linux.

## 9. Performance Findings
- Negligible CPU overhead (blocking `select`/`asyncio` stdin reader).

## 10. Sources and Direct URLs
- MPV input/IPC docs: https://mpv.io/manual/stable/#json-ipc

## 11. Final Recommendation
Use `--no-input-terminal` on `mpv` and handle all playback keybindings in termTube's playback controller, forwarding actions to `mpv` via JSON IPC.

## 12. Unresolved Questions
- None.
