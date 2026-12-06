# termTube

A terminal-native YouTube search and media player built for Linux, featuring hardware-accelerated decoding (VA-API) and native terminal pixel graphics (Kitty Graphics Protocol).

## Features
- **True Pixel Video in Terminal:** Uses `mpv --vo=kitty` with POSIX shared memory (`--vo-kitty-use-shm=yes`) on Kitty/Ghostty and inline Kitty graphics on Konsole — never blurry ASCII/half-block mosaics.
- **Hardware-Aware Stream Selection:** Inspects `vainfo` at startup and ranks **VP9 > H.264 > AV1** when AV1 hardware decode is unavailable (e.g., Intel UHD 620), cutting decode CPU by 32–51%.
- **Integrated Textual TUI:** Async YouTube search (`yt-dlp`), arrow-key navigation, Kitty thumbnail previews, local search & playback history (SQLite), and persistent XDG preferences.
- **Audio-Only Background Mode:** Listen to audio streams (`a`) at ~12% single-core CPU while continuing to browse search results.
- **Local-First & Private:** Zero telemetry, zero analytics, zero cloud accounts.

## Requirements (Fedora Linux)
- `mpv` (with `--vo=kitty`), `yt-dlp`, `ffmpeg`, `libva-utils` (`vainfo`), `intel-media-driver`
- Python 3.12+ and `uv` (recommended)
- Recommended terminal: **Kitty** (`kitty`) for full SHM performance, or **Konsole** for inline Kitty graphics.

## Installation
```bash
git clone https://github.com/Adams-404/termtube.git
cd termtube
uv sync --extra dev
.venv/bin/termtube --check-deps
.venv/bin/termtube
```
Or install system-wide for your user on Fedora:
```bash
bash scripts/install-fedora.sh
```

## Keyboard Shortcuts
- **Search / Browse:** `/` focus search, `Enter` search/play, `a` audio-only, `r` cycle default resolution, `y` recently played history, `h` help, `q` quit.
- **Video Playback:** `Space` pause/resume, `Left`/`Right` seek ±5s, `Up`/`Down` volume ±5%, `m` mute, `s` cycle subtitles, `r` cycle resolution, `h` OSD help, `q` return to search.

## Troubleshooting
- Run `termtube --check-deps` to verify `mpv`, `yt-dlp`, `ffmpeg`, `vainfo`, and terminal graphics detection.
- Diagnostic logs are written locally to `~/.local/state/termtube/termtube.log`.
- See [doc/README.md](doc/README.md) for architecture, benchmarks, and known limitations.
