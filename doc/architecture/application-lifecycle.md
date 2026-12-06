# Application Lifecycle

## Startup
1. Parse CLI flags (`--audio-only`, `--backend`, `--debug`, `--check-deps`).
2. Load local config (`~/.config/termtube/config.toml` or defaults).
3. Run `HardwareDetector` (`vainfo` check, cached for session) & `TerminalDetector`.
4. Verify required binaries (`mpv`, `yt-dlp`). If missing, show actionable Fedora install instructions and exit cleanly.
5. Launch Textual `TermTubeApp` (< 2s warm start).

## Signal & Crash Safety
- Register `SIGINT` and `SIGTERM` handlers.
- Track active `mpv` `Popen` / `asyncio.subprocess.Process` handle.
- On exit, exception, or signal:
  1. Send `quit` via IPC, then `terminate()`, then `kill()` after 1s timeout (preventing orphan `mpv` processes).
  2. Delete temporary IPC socket file.
  3. Restore `termios` stdin attributes and terminal cursor/alt-screen.
