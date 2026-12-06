# Architecture Decision Records (ADR)

## ADR-001: Implementation Language & TUI Framework
- **Problem:** Choose language and TUI framework for termTube.
- **Alternatives:** Python + Textual, Rust + Ratatui, Go + Bubble Tea.
- **Evidence:** Python 3.15 + `uv` and `yt-dlp` (a Python library) are installed; `mpv` runs as a native C process for all heavy video decoding/rendering, meaning TUI host language has <1% CPU impact during playback.
- **Decision:** **Python 3.15 + Textual**.
- **Consequences:** Native `yt_dlp` Python API access, fast iteration, clean `asyncio` IPC, and `App.suspend()` for terminal handoff.

## ADR-002: Media Playback Engine
- **Problem:** Choose between `mpv` subprocess + JSON IPC, `libmpv` embedding, or direct `ffmpeg`.
- **Alternatives:** `mpv` subprocess, `libmpv`, `ffmpeg` `libav*`.
- **Evidence:** `mpv v0.41.0` includes native `--vo=kitty` with `--vo-kitty-use-shm=yes` and `vaapi-copy`; `libmpv` headers are not installed and `libmpv` does not expose `vo=kitty` callbacks.
- **Decision:** **`mpv` subprocess with `--input-ipc-server` JSON IPC**.
- **Consequences:** Crash isolation, zero C-ABI build dependencies, immediate access to `vo=kitty` and A/V sync.

## ADR-003: Terminal Video Rendering Protocol
- **Problem:** Replace `vo=tct` mosaic rendering with true pixel video inside the terminal.
- **Alternatives:** Kitty Graphics Protocol (`t=s` / `t=d`), Sixel, iTerm2, `tct`.
- **Evidence:** `mpv v0.41.0` supports `kitty` (no `sixel` VO); `kitty 0.51.1` is installed and supports SHM (`t=s`), cutting `360p` CPU to `52%`; `konsole 26.08.3` supports inline Kitty (`t=d`).
- **Decision:** **Kitty Graphics Protocol** (`use-shm=yes` on Kitty/Ghostty, `use-shm=no` on Konsole, explicit Audio-Only/Kitty recommendation on unsupported terminals).
- **Consequences:** True pixel video, no silent fallback to `tct` mosaics.

## ADR-004: Hardware-Aware Codec Selection
- **Problem:** YouTube defaults to AV1, which Intel UHD 620 cannot decode in hardware.
- **Alternatives:** Default `bestvideo`, or hardware-aware codec ranking.
- **Evidence:** `vainfo` confirms H.264, VP9, and HEVC hardware decode, and **no AV1**; `vaapi-copy` cuts VP9 720p decode CPU by 51% (`47%` -> `23%`).
- **Decision:** Rank **VP9 > H.264 > AV1** when `VAProfileAV1` is absent.
- **Consequences:** Lower CPU, cooler thermals, longer battery life on ThinkPad T490s.
