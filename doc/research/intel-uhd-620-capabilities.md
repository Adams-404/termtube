# Intel UHD Graphics 620 Capabilities

## 1. Research Objective
Document the exact hardware media decode/encode/processing capabilities of the Lenovo ThinkPad T490s Intel UHD Graphics 620 (WhiskeyLake-U GT2).

## 2. Date of Investigation
2026-12-06

## 3. System and Software Versions Examined
- GPU: `Intel Corporation WhiskeyLake-U GT2 [UHD Graphics 620] [8086:3ea0] (rev 02)`
- Kernel Driver: `i915` (Linux `7.3.6-300.fc45.x86_64`)
- VA-API Driver: `Intel iHD driver for Intel(R) Gen Graphics - 26.3.5` (`libva 2.24.0`)

## 4. Technologies Investigated
`vainfo` profile and entrypoint matrix on the target machine.

## 5. Technical Findings
Verified `VAEntrypointVLD` (hardware video decode) profiles from `vainfo`:
- **H.264:** ConstrainedBaseline, Main, High
- **HEVC (H.265):** Main (8-bit), Main10 (10-bit)
- **VP9:** Profile 0 (8-bit), Profile 2 (10-bit)
- **VP8:** Version 0_3
- **Legacy:** MPEG2Simple, MPEG2Main, VC1Simple, VC1Main, VC1Advanced, JPEGBaseline
- **Video Processing:** `VAEntrypointVideoProc` (`VAProfileNone`)
- **AV1:** **NOT SUPPORTED** (Whiskey Lake / Gen9.5 predates Intel Gen12 Xe-LP AV1 decode).

## 6. Advantages
- Full hardware decode for **VP9** (YouTube's primary high-efficiency codec) and **H.264** (YouTube's universal compatibility codec).
- 10-bit VP9 Profile 2 and HEVC Main10 are supported in hardware.

## 7. Disadvantages
- No AV1 hardware decode. YouTube increasingly serves AV1 (`av01`) by default for 720p/1080p; software decoding AV1 on an i5-8365U alongside terminal frame conversion wastes CPU and battery.

## 8. Compatibility Findings
- Requires `intel-media-driver` (`iHD_drv_video.so`), which is already installed and active on Fedora 45.

## 9. Performance Findings
- Hardware decode capability verified; codec-specific decode benchmarks are recorded in `doc/benchmarks/baseline-results.md`.

## 10. Sources and Direct URLs
- Local `vainfo` output.
- Intel Media Driver supported hardware: https://github.com/intel/media-driver#supported-platforms

## 11. Final Recommendation
termTube's **Stream Resolver / Format Selector** must query `vainfo` (or hardware capability detector) at startup and explicitly prefer **VP9** or **H.264** over **AV1** on machines lacking `VAProfileAV1*` hardware decode.

## 12. Unresolved Questions
- None for decode profile availability; verified directly on hardware.
