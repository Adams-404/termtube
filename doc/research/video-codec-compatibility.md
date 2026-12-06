# Video Codec Compatibility

## 1. Research Objective
Map YouTube's available video/audio codecs against Intel UHD Graphics 620 hardware decoding and software fallback costs.

## 2. Date of Investigation
2026-12-06

## 3. System and Software Versions Examined
- Intel UHD 620 (`iHD_drv_video.so 26.3.5`)
- `ffmpeg 9.0.2` (`libdav1d`, `libvpx`, `h264`)
- `yt-dlp 2026.10.21`

## 4. Technologies Investigated
H.264 (AVC1), VP9, AV1 (AV01), Opus, AAC.

## 5. Technical Findings
| Codec | YouTube Availability | Intel UHD 620 HW Decode | Recommended Priority |
|---|---|---|---|
| **VP9 (`vp09`)** | 144p–1080p+ (very common) | **Yes** (`VAProfileVP9Profile0/2`) | **1st (Preferred)** |
| **H.264 (`avc1`)** | 144p–1080p (universal) | **Yes** (`VAProfileH264High/Main`) | **2nd (Universal fallback)** |
| **AV1 (`av01`)** | 144p–1080p+ (default on YT) | **No** (Software `libdav1d` only) | **3rd (Avoid if VP9/H.264 exists)** |
| **Opus / AAC** | Audio streams | N/A (lightweight CPU decode) | Opus preferred, AAC fallback |

## 6. Advantages
- Preferring VP9/H.264 ensures VA-API hardware decoding (`vaapi-copy`) is utilized on the ThinkPad T490s, cutting decode CPU usage by ~32–51% (measured in baseline benchmarks).

## 7. Disadvantages
- Some newer YouTube uploads only offer AV1 at certain resolutions; termTube must still allow AV1 as a last-resort fallback with an indicator rather than failing completely.

## 8. Compatibility Findings
- `yt-dlp` format strings such as `bestvideo[height<=720][vcodec^=vp9]+bestaudio/bestvideo[height<=720][vcodec^=avc1]+bestaudio/best[height<=720]` cleanly express hardware-aware preferences, or even better: inspecting `formats[]` in Python/Rust lets us filter exact available resolutions for the UI.

## 9. Performance Findings
- Measured in `doc/benchmarks/baseline-results.md`: `720p_vp9` with `vaapi-copy` used only `23%` CPU vs `47%` without hwdec.

## 10. Sources and Direct URLs
- Local `vainfo` output.
- YouTube format/codec conventions via `yt-dlp`.

## 11. Final Recommendation
Build a **hardware-aware format selector** that inspects `vainfo` capabilities at startup and ranks `vp9 > avc1 > av01` for a given target resolution.

## 12. Unresolved Questions
- None.
