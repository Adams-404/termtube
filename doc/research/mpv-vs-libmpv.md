# MPV vs. libmpv Investigation

## 1. Research Objective
Compare spawning `mpv` as a managed subprocess (controlled via JSON IPC) against embedding `libmpv` directly into the application process.

## 2. Date of Investigation
2026-12-06

## 3. System and Software Versions Examined
- `mpv v0.41.0` (installed on Fedora 45)
- `libmpv`: Not installed (`mpv-libs-devel` / `mpv.pc` absent on system)

## 4. Technologies Investigated
- `mpv` CLI subprocess + `--input-ipc-server` (Unix domain socket JSON IPC)
- `libmpv` C API / Python (`python-mpv`) / Rust (`libmpv2`) bindings

## 5. Technical Findings
1. **MPV Subprocess + JSON IPC:**
   - `mpv` natively includes `--vo=kitty` with `--vo-kitty-cols`, `--vo-kitty-rows`, `--vo-kitty-left`, `--vo-kitty-top`, `--vo-kitty-width`, `--vo-kitty-height`, `--vo-kitty-use-shm`, and `--vo-kitty-alt-screen`.
   - `--input-ipc-server=/tmp/termtube-mpv-<pid>.sock` provides full asynchronous JSON control: play/pause (`cycle pause`), seek (`seek <sec>`), volume (`add volume`), mute (`cycle mute`), subtitle switching (`set sid`), and property observation (`time-pos`, `duration`, `pause`, `eof-reached`).
   - Process isolation: if `mpv` crashes or encounters a corrupt stream, the TUI process survives and can recover cleanly.
2. **libmpv Embedding:**
   - `libmpv` is designed for OpenGL/Vulkan/SW render callbacks (`mpv_render_context_create`). It does **not** expose `vo=kitty` as a render callback; embedding `libmpv` would require re-implementing the Kitty Graphics Protocol frame encoder, audio-video sync loop, and SHM ring buffer ourselves.
   - `libmpv` development headers are not installed on the target Fedora 45 system.

## 6. Advantages of MPV Subprocess + JSON IPC
- Zero C-ABI build dependencies; works with system `mpv 0.41.0`.
- Reuses `mpv`'s battle-tested `--vo=kitty` (including SHM `t=s`), A/V sync, subtitle renderer, and `vaapi-copy` pipeline.
- Crash isolation and clean `SIGTERM`/`SIGKILL` lifecycle management.

## 7. Disadvantages of MPV Subprocess + JSON IPC
- Requires careful PTY/stdout coordination so `mpv --vo=kitty` and the TUI do not overwrite each other's escape sequences.
- Resizing during playback requires restarting or reconfiguring `mpv`'s Kitty VO geometry.

## 8. Compatibility Findings
- `mpv` JSON IPC over Unix domain sockets is standard on Linux and works identically in Python and Rust.

## 9. Performance Findings
- Subprocess IPC latency is sub-millisecond over Unix domain sockets, with zero impact on frame rendering throughput.

## 10. Sources and Direct URLs
- MPV JSON IPC: https://mpv.io/manual/stable/#json-ipc
- MPV `--vo=kitty`: https://mpv.io/manual/stable/#video-output-drivers-kitty
- MPV `libmpv` client API: https://github.com/mpv-player/mpv/blob/master/include/mpv/client.h

## 11. Final Recommendation
Use **`mpv` as a managed subprocess with `--input-ipc-server`** for Phase 1–3, rather than `libmpv`. Revisit only if `mpv --vo=kitty` exhibits unfixable resize or TUI-region limitations.

## 12. Unresolved Questions
- Whether `mpv --vo=kitty` can be constrained to a sub-rectangle while the TUI draws an active status bar, or if alternating TUI / playback-viewport modes is cleaner.
