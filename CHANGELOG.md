# Changelog

## [0.1.0] - 2026-12-06
### Added
- Phase 0 research, system environment audit, VA-API/Kitty benchmarks, and ADRs in `doc/`.
- Phase 1 Kitty Graphics Protocol (`t=s` SHM & `t=d` direct) and `mpv --vo=kitty` PoCs in `scripts/poc/`.
- Phase 2 core engine: `HardwareDetector` (`vainfo`), `TerminalDetector`, async `SearchEngine` & hardware-aware `StreamResolver` (`yt-dlp`), `PlaybackManager` (`mpv` JSON IPC).
- Phase 3 & 4 TUI & features: Textual interface, Kitty thumbnail previews, interactive playback controller (`Space`, Arrows, `M`, `S`, `R`, `F`, `H`, `Q`), local XDG config, SQLite search/playback history, and audio-only background mode.
- Phase 5–7 optimizations (`demuxer-max-bytes`, `sws-scaler=fast-bilinear`), reliability test suite, Fedora install script, and documentation.
