<div align="center">

# termTube

**A high-performance, terminal-native YouTube discovery and media playback engine written in Rust.**

True pixel video rendering inside your existing terminal emulator — powered by **Ratatui**, **Tokio**, **mpv JSON IPC**, **VA-API hardware decoding**, and the **Kitty Graphics Protocol** — with **18.1 ms** warm-start latency and zero browser windows.

[![Rust](https://img.shields.io/badge/Rust-2021_Edition-orange?logo=rust)](Cargo.toml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Platform: Linux](https://img.shields.io/badge/Platform-Fedora_%2F_Linux-51A2DA?logo=fedora)](doc/implementation/installation.md)

</div>

---

## Why termTube Exists

Conventional terminal video wrappers (`ytfzf` + `mpv --vo=tct`) either spawn external GUI windows or force video through character-cell approximations (ASCII / Unicode half-blocks), resulting in blurry mosaics, 130%+ single-core CPU saturation, and fragmented UX.

**termTube** replaces that pipeline with a cohesive, single-binary Rust architecture:
- **No character mosaics:** Renders true 24-bit RGB pixel frames via the Kitty Graphics Protocol (`--vo=kitty`), dynamically scaled to fill your terminal pane (`c=cols, r=video_rows`).
- **No `App.suspend()` blackouts:** Reserves the bottom 2 rows for a flicker-free, IPC-driven live HUD (play/pause, progress bar, resolution, volume, subtitles) synchronized atomically with `STDOUT_LOCK` on complete `\x1b\\` APC boundaries.
- **Hardware-aware stream resolution:** Inspects `vainfo` at startup and ranks codecs against your GPU's actual `VAEntrypointVLD` decode profiles—eliminating unaccelerated software AV1 stalls on Intel Gen9.5 (UHD 620) hardware.
- **Zero-orphan process lifecycle:** Uses Linux `prctl(PR_SET_PDEATHSIG, SIGKILL)` on the `mpv` child process so closing your terminal, sending `SIGHUP`, or pressing `Ctrl+C` terminates playback immediately.

---

## Measured Performance (ThinkPad T490s — i5-8365U / Intel UHD 620 / Fedora 45)

All numbers below were measured directly on target hardware (see [doc/benchmarks/baseline-results.md](doc/benchmarks/baseline-results.md)):

| Metric / Scenario | Measured Result | Notes |
|---|---|---|
| **Warm-start latency (`--check-deps`)** | **18.1 ms** avg (`15.6–24.5 ms`) | ~52x faster than initial Python/Textual prototype (`945 ms`) |
| **Decode-only CPU (720p H.264)** | `37%` → **`25%`** (`-32%` CPU) | `hwdec=no` vs `hwdec=vaapi-copy` |
| **Decode-only CPU (720p VP9)** | `47%` → **`23%`** (`-51%` CPU) | `hwdec=no` vs `hwdec=vaapi-copy` |
| **In-terminal video (`vo=kitty`, SHM, `vaapi-copy`)** | **`52%`** CPU (`113.8 MB` RSS) | Viewport-matched `360p` vs `132%` CPU (`141.7 MB`) for `vo=tct` |
| **Audio-only background mode (`--no-video`)** | **`12%`** CPU (`89.5 MB` RSS) | Full TUI browsing while streaming audio |

---

## Architecture

```text
+-----------------------------------------------------------------------+
|                       termTube (Rust / Tokio)                         |
|                                                                       |
|  +------------------+   +--------------------+   +-----------------+  |
|  |  Ratatui TUI     |   |  Stream Resolver   |   |  HW & Terminal  |  |
|  |  Search / List   |-->|  yt-dlp async JSON |-->|  Detector       |  |
|  |  Quality Modal   |   |  VP9 > H.264 > AV1 |   |  vainfo / TTY   |  |
|  |  Kitty Thumbnail |   |  English/Orig Audio|   |  TIOCGWINSZ     |  |
|  +--------+---------+   +--------------------+   +-----------------+  |
|           |                                                           |
|           v  (STDOUT_LOCK: atomic complete-APC + 2-row live HUD)      |
|  +-----------------------------------------------------------------+  |
|  |  mpv Playback Controller (Unix Socket JSON IPC + crossterm raw) |  |
|  |  prctl(PR_SET_PDEATHSIG, SIGKILL) | --profile=sw-fast           |  |
|  +---------------------------------+-------------------------------+  |
+------------------------------------|----------------------------------+
                                     v
+-----------------------------------------------------------------------+
|              mpv v0.41.0 (Isolated Child Process)                     |
|   --vo=kitty  |  --hwdec=vaapi-copy  |  --framedrop=vo  |  --alang=en |
+-----------------------------------------------------------------------+
```

### Core Engineering Highlights
- **Atomic APC + HUD Synchronization ([src/playback.rs](src/playback.rs)):** `forward_kitty_stdout()` buffers `mpv` output up to complete `\x1b\\` terminators, injects `c={cols},r={video_rows}` cell scaling, strips `\x1b[?1003h` mouse-tracking spam and `\x1b[2J` flicker, and acquires `STDOUT_LOCK` so the 2-row HUD never interleaves inside a base64 frame.
- **Dynamic Pixel Scaling:** `compute_kitty_render_dims()` scales `--vo-kitty-width` and `--vo-kitty-height` with the active stream resolution (`144p`–`1080p`, capped to your terminal pane's pixel dimensions) so live `[r]` quality switching visibly sharpens output.
- **Multi-Track Audio Intelligence ([src/youtube.rs](src/youtube.rs)):** Ranks `"original"` / English (`en`) audio tracks above higher-bitrate dubbed tracks and passes `--alang=en,eng,und` to `mpv`.
- **Local-First Privacy ([src/config.rs](src/config.rs), [src/history.rs](src/history.rs)):** Zero telemetry, zero analytics, zero cloud accounts. Preferences and search/playback history stay in `~/.config/termtube/config.json` and `~/.local/share/termtube/history.json`.

---

## Installation (Fedora / Linux)

### Prerequisites
- **Rust toolchain** (`rustc` / `cargo` 1.75+)
- **`mpv`** (with `--vo=kitty`), **`yt-dlp`**, **`ffmpeg`**
- **Optional (recommended for Intel/AMD GPUs):** `libva-utils` (`vainfo`) + `intel-media-driver`

```bash
sudo dnf install mpv yt-dlp ffmpeg libva-utils intel-media-driver
```

### Global Install via npm (Recommended)
```bash
npm install -g @adams-404/termtube
termtube --check-deps
termtube
```

### Build & Run from Source (Fedora / Linux)
```bash
git clone https://github.com/Adams-404/termtube.git
cd termtube
cargo build --release

# Verify runtime dependencies, VA-API codecs, and terminal graphics
./target/release/termtube --check-deps

# Launch termTube
./target/release/termtube
```

**CLI Flags:**
- `--check-deps`: Inspect `mpv`, `yt-dlp`, `ffmpeg`, `vainfo`, VA-API codecs, and terminal capabilities.
- `--audio-only`: Default playback to background audio-only mode.
- `--kitty`: Spawn termTube inside a Kitty window for POSIX shared-memory (`t=s`) rendering.

---

## Keyboard Shortcuts

### Search & Browse
| Key | Action |
|---|---|
| `/` | Focus search input |
| `Enter` | Execute search / Play selected video |
| `Up` / `Down` (`j` / `k`) | Navigate results |
| `a` | Play Audio-Only in background |
| `r` | Open Quality Picker modal (`144p`–`1080p`, `Best`; default `480p`) |
| `y` | Show recently played history |
| `h` | Toggle keyboard shortcut help modal |
| `Space` / `m` / `x` | Pause / Mute / Stop background audio-only playback |
| `q` / `Ctrl+C` | Quit termTube |

### Active Video Playback
| Key | Action |
|---|---|
| `Space` | Pause / Resume |
| `Left` / `Right` | Seek `-5s` / `+5s` |
| `Up` / `Down` | Volume `+5%` / `-5%` |
| `m` | Mute / Unmute |
| `s` | Cycle available subtitle tracks |
| `r` | Cycle resolution live (preserves playback position) |
| `h` | Display controls on `mpv` OSD |
| `q` / `Ctrl+C` | Stop playback immediately and return to search |

---

## Documentation & Testing

- **Architecture & Research:** [doc/README.md](doc/README.md) (Phase 0 system audits, protocol benchmarks, and ADRs `001`–`005`).
- **Run Tests:**
  ```bash
  cargo test
  ```

## License

Released under the [MIT License](LICENSE).
