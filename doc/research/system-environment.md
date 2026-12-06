# System Environment Research

## 1. Research Objective
Inspect and document the exact hardware, operating system, display server, active terminal emulator, media stack, and development toolchain of the target ThinkPad workstation before making architectural decisions.

## 2. Date of Investigation
2026-12-06

## 3. System and Software Versions Examined
- **OS:** Fedora Linux 45 (Workstation Edition), `SUPPORT_END=2027-12-08`
- **Kernel:** `7.3.6-300.fc45.x86_64 #1 SMP PREEMPT_DYNAMIC`
- **CPU:** Intel(R) Core(TM) i5-8365U CPU @ 1.60GHz (Whiskey Lake, 4 cores / 8 threads, x86_64, AVX2/FMA)
- **RAM / Swap:** 15 GiB RAM (6.8 GiB available at inspection), 8.0 GiB swap
- **GPU:** Intel Corporation WhiskeyLake-U GT2 [UHD Graphics 620] `[8086:3ea0]` (rev 02), Subsystem: Lenovo `[17aa:2286]`, kernel driver `i915`
- **Desktop / Display:** GNOME on Wayland (`XDG_SESSION_TYPE=wayland`, `XDG_CURRENT_DESKTOP=GNOME`)
- **Active Terminal:** KDE Konsole `26.08.3` (`KONSOLE_VERSION=260803`)
- **Other Installed Terminals:** `kitty 0.51.1`, `gnome-terminal 3.60.0` (VTE `0.84.1`)
- **Media Stack:**
  - `mpv v0.41.0` (`libplacebo v7.360.1`, FFmpeg `9.0.1` / runtime `9.0.2`)
  - `ffmpeg 9.0.2` (built with GCC 16, `--enable-libvpl`, `--enable-vulkan`, `--enable-libdav1d`, `--enable-libvpx`, `--enable-libx264`, `--enable-libx265`)
  - `yt-dlp 2026.10.21`
  - `libva 2.24.0` (VA-API 1.24.0) with `iHD_drv_video.so` (`26.3.5`)
  - `libmpv`: **Not installed** (`pkg-config --modversion mpv` failed; `mpv.pc` absent)
- **Development Tools:**
  - Python `3.15.2`, `uv 0.13.10`, `pip 26.1.2`
  - Rust `rustc 1.100.0`, `cargo 1.100.0`
  - GCC `16.2.1`, `pkg-config 2.5.1`
  - Go: **Not installed**

## 4. Technologies Investigated
Local OS, CPU/GPU, Wayland session, terminal emulators, VA-API, MPV, FFmpeg, yt-dlp, and available language toolchains.

## 5. Technical Findings
1. **Active Terminal vs. Optimal Graphics Terminal:** The user's current session runs inside **Konsole 26.08.3**, while **Kitty 0.51.1** is also installed on the system.
2. **Hardware Video Decoding:** `vainfo` confirms Intel iHD driver `26.3.5` is active on Wayland with hardware decode (`VAEntrypointVLD`) for H.264, HEVC (Main & Main10), VP8, VP9 (Profile 0 & Profile 2), VC-1, MPEG-2, and JPEG. **AV1 hardware decoding is absent** on UHD Graphics 620.
3. **MPV Video Outputs:** `mpv v0.41.0` includes `kitty`, `tct`, `caca`, `libmpv`, `gpu`, `gpu-next`, `dmabuf-wayland`, `wlshm`, and `drm`. Note that `mpv` does **not** include a `sixel` VO driver in this build.
4. **libmpv Absence:** While `mpv` CLI is installed, `libmpv` development headers (`mpv-libs-devel`) are not installed.

## 6. Advantages
- Modern Fedora 45 stack with up-to-date `mpv 0.41.0`, `ffmpeg 9.0.2`, `yt-dlp 2026.10.21`, `kitty 0.51.1`, `konsole 26.08.3`, Python 3.15, and Rust 1.100.
- Working VA-API (`iHD_drv_video.so`) out of the box on Wayland.

## 7. Disadvantages
- Intel UHD 620 lacks AV1 hardware decode, requiring software decoding (`libdav1d`) if AV1 streams are selected.
- Konsole's Kitty Graphics Protocol support omits shared-memory (`t=s`) out-of-band transfers, which affects high-FPS video throughput compared to Kitty itself.
- `libmpv` is not installed by default.

## 8. Compatibility Findings
- Wayland session is active; X11-only VOs (`xv`, `x11`, `vaapi` X11) are not preferred, whereas `vaapi-copy` works regardless of display server for frame extraction/terminal VOs.

## 9. Performance Findings
Measured in `doc/benchmarks/baseline-results.md`.

## 10. Sources and Direct URLs
- Local inspection via `uname`, `/etc/os-release`, `lscpu`, `free`, `lspci`, `vainfo`, `mpv --version`, `mpv --vo=help`, `ffmpeg -version`, `yt-dlp --version`.

## 11. Final Recommendation
Design termTube around the verified local stack: `mpv` (CLI + JSON IPC) and `yt-dlp`, with explicit terminal capability detection distinguishing full Kitty Graphics + SHM (`kitty`) from inline-only Kitty Graphics / Sixel (`konsole`) and unsupported terminals (`gnome-terminal`).

## 12. Unresolved Questions
- Exact real-world frame drop behavior of `mpv --vo=kitty` inside Konsole 26.08.3 vs Kitty 0.51.1 under interactive window sizes.
