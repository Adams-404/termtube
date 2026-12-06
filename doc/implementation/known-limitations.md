# Known Limitations & Unresolved Technical Risks

1. **Konsole Shared Memory Limitation:** Konsole `26.08.3` does not support Kitty Graphics Protocol shared memory (`t=s`), requiring `--vo-kitty-use-shm=no` (inline base64 `t=d`), which increases CPU and PTY bandwidth usage compared to Kitty `0.51.1`.
2. **GNOME Terminal (VTE):** Does not support Kitty Graphics Protocol or Sixel; only Audio-Only mode is supported unless launched in Kitty/Konsole.
3. **No AV1 Hardware Decode on Intel UHD 620:** AV1 streams fall back to software decoding (`libdav1d`), so termTube prioritizes VP9 and H.264.
4. **Live Compositor Overhead:** Phase 0 benchmarks measured `mpv` decode + serialization (`stdout` -> `/dev/null`). Live terminal emulator GPU/compositor FPS and frame-drop behavior inside Kitty and Konsole will be measured in Phase 1.
5. **1080p Terminal Scaling:** Software scaling/RGB conversion of 1080p frames for `vo=kitty` may exceed single-core CPU budgets on the i5-8365U; 360p–720p is the primary practical target.
