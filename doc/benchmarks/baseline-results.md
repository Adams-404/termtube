# Baseline Benchmark Results

**Date:** 2026-12-06  
**System:** ThinkPad T490s (i5-8365U, Intel UHD 620, Fedora 45, `mpv v0.41.0`)

## Measured Results

| Scenario | RC | Wall (s) | User (s) | Sys (s) | CPU% (1-core=100%) | MaxRSS (MB) |
|---|---:|---:|---:|---:|---:|---:|
| `720p_h264 \| vo=null \| hwdec=no` | 0 | 5.55 | 1.90 | 0.15 | 37% | 128.8 |
| `720p_h264 \| vo=null \| hwdec=vaapi-copy` | 0 | 5.73 | 1.23 | 0.22 | 25% | 117.4 |
| `720p_vp9 \| vo=null \| hwdec=no` | 0 | 5.58 | 2.50 | 0.16 | 47% | 105.6 |
| `720p_vp9 \| vo=null \| hwdec=vaapi-copy` | 0 | 5.56 | 1.11 | 0.21 | 23% | 102.2 |
| `720p_h264 \| vo=tct (80x24) \| hwdec=no` | 0 | 5.58 | 7.14 | 0.22 | 132% | 141.7 |
| `720p_h264 \| vo=kitty (640x360, direct) \| hwdec=no` | 0 | 5.64 | 7.74 | 0.27 | 142% | 152.0 |
| `720p_h264 \| vo=kitty (640x360, shm) \| hwdec=no` | 0 | 5.67 | 6.62 | 0.37 | 123% | 148.3 |
| `720p_h264 \| vo=kitty (640x360, shm) \| hwdec=vaapi-copy` | 0 | 5.64 | 5.53 | 0.42 | 105% | 137.2 |
| `360p_h264 \| vo=kitty (640x360, shm) \| hwdec=vaapi-copy` | 0 | 5.81 | 2.60 | 0.43 | 52% | 113.8 |
| `720p_h264 \| audio-only (--no-video)` | 0 | 5.53 | 0.56 | 0.13 | 12% | 89.5 |

## Key Takeaways
1. **VA-API Hardware Decode Impact:** `hwdec=vaapi-copy` cut decode-only CPU by **32%** on 720p H.264 (`37%` -> `25%`) and **51%** on 720p VP9 (`47%` -> `23%`).
2. **SHM vs Direct Base64:** `--vo-kitty-use-shm=yes` reduced CPU from `142%` to `123%` on 720p H.264 and eliminates PTY base64 bandwidth saturation.
3. **Viewport Resolution Matching:** Playing `360p_h264` into a `640x360` Kitty viewport with `shm` + `vaapi-copy` used only **`52%` CPU** (less than half the CPU of 720p software-downscaled to 640x360, and 60% less than `vo=tct`).
4. **Audio-Only Mode:** Uses only **`12%` CPU** (of one thread) and **`89.5 MB` RSS**.
