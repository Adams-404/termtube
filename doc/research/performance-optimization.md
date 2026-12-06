# Performance Optimization Research

## 1. Research Objective
Identify the real bottlenecks in terminal video playback on the ThinkPad T490s and establish evidence-based optimization strategies.

## 2. Date of Investigation
2026-12-06

## 3. System and Software Versions Examined
- ThinkPad T490s (i5-8365U, UHD 620)
- `mpv v0.41.0`, `ffmpeg 9.0.2`

## 4. Technologies Investigated
- Stream resolution matching vs software downscaling
- Hardware decoding (`vaapi-copy`) vs software decoding
- Kitty SHM (`t=s`) vs inline base64 (`t=d`)
- Codec selection (VP9/H.264 vs AV1)

## 5. Technical Findings
From our baseline benchmarks (`doc/benchmarks/baseline-results.md`):
1. **Scaling & Color Conversion Dominate CPU:** Playing 720p H.264 into a 640x360 Kitty viewport used `105%` CPU even with `vaapi-copy` and `shm`, whereas playing a native **360p H.264** stream into the same 640x360 viewport used only **`52%` CPU** (a 50% reduction!).
2. **SHM vs Direct Base64:** Enabling `--vo-kitty-use-shm=yes` reduced CPU from `142%` to `123%` on 720p H.264, and eliminated PTY pipe saturation.
3. **VA-API Hardware Decode:** `hwdec=vaapi-copy` reduced decode-only CPU from `37%` to `25%` (H.264) and `47%` to `23%` (VP9).

## 6. Advantages
- Matching stream resolution to terminal viewport pixel dimensions + `vaapi-copy` + `use-shm=yes` delivers smooth playback within a single core's budget (~52% of 1 thread, ~6.5% total CPU on 8-thread i5-8365U).

## 7. Disadvantages
- Forcing 1080p into a small terminal window wastes both network bandwidth and CPU on software downscaling.

## 8. Compatibility Findings
- `use-shm=yes` is supported on Kitty; must be disabled (`use-shm=no`) on Konsole.

## 9. Performance Findings
- Quantified in `doc/benchmarks/baseline-results.md`.

## 10. Sources and Direct URLs
- Local benchmark measurements (`run_baseline_bench.py`).

## 11. Final Recommendation
1. Default `hwdec=vaapi-copy` (with software fallback).
2. Enable `--vo-kitty-use-shm=yes` whenever Kitty/Ghostty is detected.
3. Prefer stream resolution matching the terminal viewport (360p/480p for windowed, 720p for maximized/fullscreen).
4. Prefer VP9/H.264 over AV1 on non-AV1-hwdec hardware.

## 12. Unresolved Questions
- Measure end-to-end terminal compositor CPU (Kitty GPU vs Konsole) during Phase 1 prototype.
