# System Design

## Overview
termTube is a modular, local-first Python 3.15 terminal application built around **Textual** (TUI), **yt-dlp** (YouTube search & stream resolution), **mpv** (subprocess media engine with JSON IPC and `--vo=kitty`), and **VA-API** (`vaapi-copy` hardware decoding).

```text
+-------------------------------------------------------------------+
|                        termTube (Python 3.15)                     |
|                                                                   |
|  +-------------------+   +-------------------+   +--------------+ |
|  |   Textual TUI     |   |   Search Engine   |   | Config &     | |
|  | (Search/Browse/   |-->| (yt-dlp Python    |   | History DB   | |
|  |  Settings/Help)   |   |  extract_flat)    |   | (JSON/SQLite)| |
|  +---------+---------+   +-------------------+   +--------------+ |
|            |                                                      |
|            v (App.suspend() during video playback)                |
|  +-------------------+   +-------------------+   +--------------+ |
|  | Playback Manager  |-->|  Stream Resolver  |-->| HW & Term    | |
|  | (Raw Key Reader + |   | (Format & Codec   |   | Detector     | |
|  |  MPV JSON IPC)    |   |  Filter: VP9/H264)|   | (vainfo/TTY) | |
|  +---------+---------+   +-------------------+   +--------------+ |
+------------|------------------------------------------------------+
             | Unix Socket IPC + Subprocess Lifecycle
             v
+-------------------------------------------------------------------+
|                   mpv v0.41.0 (Isolated Subprocess)               |
|  --vo=kitty (--vo-kitty-use-shm=yes/no) | --hwdec=vaapi-copy      |
+-------------------------------------------------------------------+
```

## Module Responsibilities
- **`app/`**: Application coordinator, state transitions (Search <-> Playback <-> Audio-Only).
- **`ui/`**: Textual screens, result list, metadata panel, thumbnail widget, help/quality/subtitle modals.
- **`search/`**: Async `yt-dlp` `extract_flat` search and result normalization.
- **`extraction/`**: Full video metadata, subtitle tracks, and hardware-aware format selection.
- **`playback/`**: `mpv` subprocess lifecycle, Unix domain socket JSON IPC client, raw-mode key handler.
- **`rendering/`**: Terminal graphics capability probe, Kitty geometry calculation, clean terminal restoration.
- **`hardware/`**: `vainfo` parser to detect VA-API decode profiles (H.264, VP9, HEVC, AV1).
- **`config/`**: Local XDG config (`~/.config/termtube/config.toml` or JSON).
- **`history/`**: Local SQLite database (`~/.local/share/termtube/history.db`) for search history and recently played.
- **`utils/`**: Safe subprocess argument validation, logging (no secrets), error formatting.
