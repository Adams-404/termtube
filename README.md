# termTube

A blazing-fast, terminal-native YouTube search and media player built in **Rust (Ratatui + Tokio)**, featuring hardware-accelerated video decoding (VA-API), `mpv --vo=kitty` with `--profile=sw-fast --framedrop=yes`, and native Kitty Graphics Protocol pixel rendering.

## Features
- **Instant Startup (<20ms) & Crisp Ratatui TUI:** Zero-flicker layout, animated search spinner, Kitty thumbnail previews, `[r]` Quality Picker modal (`144p`–`1080p` + `Best`, defaulting to **`480p`**), and `[y]` Recently Played history.
- **True Pixel Video in Terminal:** Uses `mpv --vo=kitty --profile=sw-fast --framedrop=yes` with POSIX shared memory (`--vo-kitty-use-shm=yes`) on Kitty/Ghostty and capped 20fps inline Kitty graphics on Konsole.
- **Hardware-Aware Stream Selection:** Inspects `vainfo` at startup and ranks **VP9 > H.264 > AV1** on Intel UHD 620, while prioritizing **English / original** audio tracks (`--alang=en,eng,und`).
- **Rock-Solid Process Lifecycle:** Uses Linux `PR_SET_PDEATHSIG` so closing the terminal or pressing `Ctrl+C` / `q` kills `mpv` immediately with zero orphan processes.
- **Audio-Only Background Mode:** Press `a` to listen at minimal CPU with a live status bar while continuing to browse.

## Build & Run (Fedora Linux)
```bash
git clone https://github.com/Adams-404/termtube.git
cd termtube
cargo build --release
./target/release/termtube --check-deps
./target/release/termtube
```
*(Recommended: run inside **Kitty** for full-speed SHM video playback!)*

## Keyboard Shortcuts
- **Search / Browse:** `/` focus search, `Enter` search/play, `a` audio-only, `r` Quality Picker (`144p`..`Best`), `y` history, `h` help, `q` / `Ctrl+C` quit.
- **Video Playback:** `Space` pause/resume, `Left`/`Right` seek ±5s, `Up`/`Down` volume ±5%, `m` mute, `s` cycle subtitles, `r` cycle quality, `h` OSD help, `q` / `Ctrl+C` stop playback & return.
