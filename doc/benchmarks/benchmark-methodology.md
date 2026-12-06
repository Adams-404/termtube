# Benchmark Methodology

## Objective
Establish a repeatable, objective benchmark procedure on the target ThinkPad T490s (Intel i5-8365U, Intel UHD Graphics 620, Fedora 45 Wayland) to compare decoding modes, terminal rendering drivers, and audio-only playback.

## Hardware & Software Under Test
- **Machine:** Lenovo ThinkPad T490s, Intel Core i5-8365U (4C/8T), 15 GiB RAM, Intel UHD Graphics 620 (`i915` + `iHD_drv_video.so 26.3.5`)
- **OS:** Fedora Linux 45, Kernel `7.3.6-300.fc45.x86_64`
- **Media Engine:** `mpv v0.41.0` (`FFmpeg 9.0.2`)

## Test Samples (Synthetic, Deterministic, 5.00s @ 30 FPS)
Generated via `ffmpeg`:
1. `360p_h264`: `640x360`, 30fps, `libx264` (`yuv420p`), `aac` audio, 5s.
2. `720p_h264`: `1280x720`, 30fps, `libx264` (`yuv420p`), `aac` audio, 5s.
3. `720p_vp9`: `1280x720`, 30fps, `libvpx-vp9`, `libopus` audio, 5s.

## Measurement Method
- Executed via `/usr/bin/time -v` with `--no-config --ao=null` to isolate video decode and frame-output serialization overhead.
- Metrics captured: Exit Code (`RC`), Wall time (`s`), User CPU (`s`), System CPU (`s`), Total CPU% (relative to 1 logical CPU, where 100% = 1 full thread), and Peak Resident Set Size (`MaxRSS MB`).
- **Scope Note:** `stdout` was redirected to `/dev/null` during these headless CLI runs; therefore, `vo=kitty` and `vo=tct` numbers measure `mpv`'s decoding, scaling, color conversion, and protocol/SHM serialization cost, excluding the terminal emulator's own GPU/compositor draw time (which will be measured in Phase 1 inside Kitty and Konsole).
