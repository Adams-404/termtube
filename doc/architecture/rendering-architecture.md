# Rendering Architecture

## Terminal Capability Detection
At startup, termTube inspects:
1. Environment variables (`KITTY_WINDOW_ID`, `KONSOLE_VERSION`, `TERM`, `TERM_PROGRAM`, `XDG_SESSION_TYPE`).
2. Active terminal graphics support:
   - **Tier 1 (Optimal):** Kitty Graphics Protocol with POSIX SHM (`t=s`) — e.g., `kitty 0.51.1`, Ghostty.
   - **Tier 2 (Compatible, Higher CPU):** Kitty Graphics Protocol inline (`t=d`, `--vo-kitty-use-shm=no`) — e.g., `konsole 26.08.3` (recommend 360p/480p).
   - **Tier 3 (No Pixel Video):** Terminals without Kitty Graphics (e.g., `gnome-terminal` VTE) — explicitly inform the user, offer **Audio-Only mode** or suggest launching in `kitty` (which is installed on this system). **Never** silently fall back to `vo=tct` character mosaics.

## Rendering Isolation
- During TUI browsing, Textual owns the alternate screen.
- When video playback starts, Textual executes `app.suspend()`, cleanly yielding the terminal.
- `mpv` launches with `--vo=kitty --vo-kitty-alt-screen=yes --no-input-terminal` (and `--vo-kitty-use-shm=yes` on Tier 1).
- termTube's `PlaybackManager` reads single keypresses via raw `termios` and sends JSON IPC commands to `mpv`, using `mpv` OSD (`show-text`) for feedback (volume, seek, pause, resolution, help).
- When `Q` is pressed or `eof-reached` fires, `mpv` exits, restores the screen, `termios` is restored in a `finally` block, and Textual resumes cleanly.
