# termTube

A terminal-native YouTube search and media player built for Linux, featuring hardware-accelerated video decoding (VA-API) and native terminal pixel graphics (Kitty Graphics Protocol).

## Documentation
See [doc/README.md](doc/README.md) for Phase 0 research, architecture decisions, and benchmarks.

## Requirements
- Python 3.12+
- `mpv` (with `--vo=kitty`)
- `yt-dlp`
- `ffmpeg`
- `kitty` (recommended, supports POSIX SHM) or `konsole` (inline Kitty graphics)
