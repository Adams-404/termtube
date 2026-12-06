# Development Roadmap

Development follows the phased plan in [project.md](../../project.md), tracked via GitHub Milestones and Issues:

- **Phase 0: Discovery and Research** *(Current — Complete)*
  - Local system & VA-API inspection, protocol/engine/framework research, baseline benchmarks, architecture & ADRs.
- **Phase 1: Rendering Proof of Concept**
  - Validate `mpv --vo=kitty` (SHM in Kitty, inline in Konsole), `vaapi-copy`, resize behavior, and clean terminal restoration.
- **Phase 2: Core Playback Engine**
  - `HardwareDetector`, `TerminalDetector`, `SearchEngine` & `StreamResolver` (`yt-dlp`), `PlaybackManager` (`mpv` JSON IPC), audio-only mode, subtitles, resolution switching.
- **Phase 3: Terminal Interface**
  - Textual main screen, async search, metadata & thumbnail display, integrated playback handoff, keyboard shortcuts.
- **Phase 4: Application Features**
  - Local config (`~/.config/termtube`), local search & playback history (SQLite), stream expiration recovery, user-friendly errors.
- **Phase 5: Performance Engineering**
  - End-to-end profiling on ThinkPad T490s across 360p–1080p inside live Kitty & Konsole sessions.
- **Phase 6: Testing and Reliability**
  - Automated unit/integration tests + extended playback, resize, and `SIGINT`/`SIGTERM` recovery tests.
- **Phase 7: Packaging and Release**
  - Fedora packaging/install script, dependency checker, README, CHANGELOG, and troubleshooting docs.
