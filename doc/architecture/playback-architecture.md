# Playback Architecture

## Stream Resolution & Hardware-Aware Format Selection
1. User selects a video from search results.
2. `StreamResolver` fetches full format list via `yt-dlp` (async worker, non-blocking UI).
3. Formats are filtered against `HardwareCapabilities`:
   - If `VAProfileVP9Profile0` or `VAProfileH264High` is available (Intel UHD 620) and `VAProfileAV1` is absent, **VP9 and H.264 are ranked ahead of AV1**.
   - Available resolutions (`144p`, `240p`, `360p`, `480p`, `720p`, `1080p`, `Best`) are populated strictly from formats that actually exist for that video.
   - Default resolution considers terminal pixel dimensions (e.g., `360p` or `480p` for standard windows, `720p` for larger viewports) to avoid unnecessary software downscaling.
4. Selected video + audio URLs are passed to `mpv` (`--audio-file=<audio_url>` when separate DASH streams are used).

## Control & IPC
- Unix socket: `/tmp/termtube-mpv-<pid>-<rand>.sock` (cleaned up on exit).
- Keybindings:
  - `Space`: `cycle pause`
  - `Left` / `Right`: `seek -5` / `seek 5`
  - `Up` / `Down`: `add volume 5` / `add volume -5`
  - `m`: `cycle mute`
  - `s`: cycle/select subtitle track (`sid`)
  - `r`: open resolution selector (re-resolves stream & seeks to current `time-pos`)
  - `f`: toggle fullscreen/viewport sizing
  - `h`: show keyboard shortcuts on `mpv` OSD
  - `q`: stop playback and return to search
- **Audio-Only Mode:** Launches `mpv --no-video --input-ipc-server=...` without suspending the Textual TUI, allowing background audio playback while browsing search results!
