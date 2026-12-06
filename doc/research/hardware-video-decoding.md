# Hardware Video Decoding Research

## 1. Research Objective
Determine what hardware video decoding capabilities exist on the target Fedora 45 ThinkPad T490s and how they interact with FFmpeg, MPV, and terminal video rendering.

## 2. Date of Investigation
2026-12-06

## 3. System and Software Versions Examined
- `libva 2.24.0` (VA-API 1.24.0)
- Intel iHD driver `26.3.5` (`/usr/lib64/dri-nonfree/iHD_drv_video.so`)
- `ffmpeg 9.0.2`
- `mpv v0.41.0`

## 4. Technologies Investigated
VA-API (`vaapi`, `vaapi-copy`), Vulkan Video (`vulkan`, `vulkan-copy`), QSV (`qsv`, `qsv-copy`), software decoding (`libdav1d`, `libvpx`, `h264`).

## 5. Technical Findings
1. **VA-API is active and healthy:** `vainfo` succeeds on Wayland using `iHD_drv_video.so`.
2. **`vaapi` vs `vaapi-copy`:**
   - Zero-copy `vaapi` keeps decoded surfaces in GPU memory (`VASurface`) for direct GPU presentation (`--vo=gpu` / `--vo=dmabuf-wayland`).
   - Terminal graphics (`--vo=kitty` or frame extraction) require CPU-accessible RGB/RGBA pixel buffers to write to SHM or PTY. Therefore, **`hwdec=vaapi-copy`** (which decodes on the GPU and copies the decoded NV12 frame back to system RAM for scaling/conversion) is the applicable hardware-decode mode for terminal rendering.
3. **FFmpeg & MPV Support:** Both `ffmpeg 9.0.2` and `mpv v0.41.0` support `vaapi` and `vaapi-copy` for H.264, HEVC, VP8, and VP9.

## 6. Advantages
- Offloads H.264, HEVC, and VP9 bitstream/IDCT/motion-compensation decoding from the 15W i5-8365U CPU to the Intel UHD 620 fixed-function media engine.

## 7. Disadvantages
- `vaapi-copy` incurs a GPU-to-CPU memory readback per frame, which still requires CPU or shader color-space conversion (NV12 -> RGB) before terminal upload.
- AV1 is not hardware-accelerated on Whiskey Lake (Gen9.5).

## 8. Compatibility Findings
- `mpv --hwdec=vaapi-copy` works cleanly with `--vo=kitty` and `--vo=null` on this system.

## 9. Performance Findings
See `doc/benchmarks/baseline-results.md` for measured CPU% and wall-time differences between `hwdec=no` and `hwdec=vaapi-copy` on H.264 and VP9.

## 10. Sources and Direct URLs
- Intel Media Driver: https://github.com/intel/media-driver
- libva: https://github.com/intel/libva
- MPV `--hwdec` manual: https://mpv.io/manual/stable/#options-hwdec

## 11. Final Recommendation
Use `hwdec=vaapi-copy` (with `hwdec-software-fallback=yes`) as the default for hardware-supported codecs (H.264, VP9, HEVC), and filter out AV1 streams when H.264/VP9 alternatives are available.

## 12. Unresolved Questions
- Power/battery draw comparison between `hwdec=vaapi-copy` and `hwdec=no` during extended 30-minute playback.
