# Testing Strategy

## Automated Tests (`pytest`)
- **Unit tests:**
  - `vainfo` output parser (Intel UHD 620 profiles, missing `vainfo` fallback).
  - Terminal detector (Kitty, Konsole, GNOME Terminal, unknown).
  - Hardware-aware format selector (VP9 > H.264 > AV1 ranking, resolution filtering, audio-only).
  - Config & SQLite history persistence.
  - Subprocess argument sanitization and IPC JSON serialization.
- **Integration tests:**
  - `mpv` IPC lifecycle (start, pause, seek, volume, mute, clean quit, orphan prevention).
  - `termios` restoration on simulated exception / `SIGINT`.

## Manual & Hardware Verification
- Live playback in `kitty 0.51.1` (SHM) and `konsole 26.08.3` (inline).
- Extended playback (>15 min) memory leak check.
- Window resize and `Ctrl+C` terminal recovery checks.
