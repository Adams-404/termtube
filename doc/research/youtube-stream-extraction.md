# YouTube Stream Extraction Research

## 1. Research Objective
Determine the most reliable, maintainable, and compliant method for searching YouTube and extracting video metadata, thumbnails, subtitles, and stream URLs.

## 2. Date of Investigation
2026-12-06

## 3. System and Software Versions Examined
- `yt-dlp 2026.10.21` (installed on Fedora 45)

## 4. Technologies Investigated
- `yt-dlp` Python library (`import yt_dlp`) vs `yt-dlp` CLI subprocess (`--dump-json`)
- Custom scraping / Invidious APIs

## 5. Technical Findings
1. **`yt-dlp` is the clear standard:** Actively maintained (`2026.10.21`), handles YouTube's frequent signature/n-challenge changes, supports `ytsearchN:<query>` for search without an API key, and extracts full format tables (`formats[]` with `vcodec`, `acodec`, `height`, `fps`, `tbr`, `url`), subtitles (`subtitles`, `automatic_captions`), and thumbnails (`thumbnails`).
2. **Python API vs CLI Subprocess:**
   - Using `yt-dlp` via its Python module (`yt_dlp.YoutubeDL`) avoids subprocess spawn overhead (~150–300ms per call) and returns structured Python dicts directly.
   - Alternatively, invoking `yt-dlp --dump-json` as an async subprocess works from any language (Python, Rust, Go) and isolates `yt-dlp` updates (e.g., `pipx`/`dnf` upgrades).
3. **Flat Playlist Search (`extract_flat=True`):**
   - `ytsearch15:<query>` with `extract_flat=True` returns title, ID, channel, duration, and thumbnail URLs in ~1–2 seconds without fetching individual video stream manifests.
   - Full format/subtitle extraction happens only when the user selects a video to play.

## 6. Advantages
- No YouTube Data API key required; no telemetry; respects non-DRM streams.
- `yt-dlp` natively supports passing direct stream URLs (separate video + audio DASH streams) to `mpv`.

## 7. Disadvantages
- YouTube occasionally breaks extractors, requiring `yt-dlp` updates.
- Stream URLs expire (typically ~6 hours) and are IP-bound.

## 8. Compatibility Findings
- `yt-dlp 2026.10.21` is pre-installed on the target system.

## 9. Performance Findings
- `extract_flat=True` search is fast enough for interactive TUI search; full format extraction (~1–2s) should run asynchronously with a loading indicator.

## 10. Sources and Direct URLs
- yt-dlp repository: https://github.com/yt-dlp/yt-dlp

## 11. Final Recommendation
Use **`yt-dlp`** (`extract_flat` for search, full extraction on video selection) with explicit format filtering based on local VA-API codec capabilities and user resolution preferences.

## 12. Unresolved Questions
- Handling of 403/expired stream URLs mid-playback (needs automatic re-extraction + seek-to-last-position recovery).
