# Alternative Media Engines

## 1. Research Objective
Evaluate credible alternatives to MPV (FFmpeg direct decoding, GStreamer, VLC) to ensure we do not overlook a faster or cleaner media engine.

## 2. Date of Investigation
2026-12-06

## 3. System and Software Versions Examined
- `ffmpeg 9.0.2` (installed)
- `mpv v0.41.0` (installed)
- GStreamer / VLC (evaluated via documentation)

## 4. Technologies Investigated
1. **Direct FFmpeg (`libavcodec` / `libavformat` / `libswscale` or `ffmpeg` CLI pipe)**
2. **GStreamer**
3. **VLC (`libvlc`)**

## 5. Technical Findings
- **Direct FFmpeg:** Gives full control over raw RGB24/RGBA frame extraction and custom Kitty SHM ring-buffer writing. However, building a media player on raw `libav*` requires implementing audio output (PipeWire/PulseAudio), A/V clock synchronization, seeking, HLS/DASH adaptive streaming, subtitle parsing/burning, and buffering—violating the guiding principle *"Build our own experience, not our own video decoder."*
- **GStreamer:** Capable pipeline framework, but adds heavy GLib/GObject/plugin dependencies and lacks native Kitty graphics sink support.
- **VLC:** Primarily designed for GUI windows; terminal video output (`caca`/ASCII) is inferior and IPC control is heavier than `mpv`.

## 6. Advantages of FFmpeg Direct
- Could potentially optimize RGB conversion + Kitty SHM frame-diffing if `mpv --vo=kitty` proves too slow.

## 7. Disadvantages
- Re-implementing A/V sync, audio output, subtitle rendering, and network streaming adds months of complexity and bugs.

## 8. Compatibility Findings
- `ffmpeg 9.0.2` is installed and can serve as a fallback or thumbnail/frame-probe utility alongside `mpv`.

## 9. Performance Findings
- `mpv` already embeds `FFmpeg 9.0.2` internally for all demuxing and decoding.

## 10. Sources and Direct URLs
- FFmpeg documentation: https://ffmpeg.org/documentation.html
- GStreamer documentation: https://gstreamer.freedesktop.org/documentation/

## 11. Final Recommendation
Retain **`mpv`** as the primary media playback engine. Keep **`ffmpeg`** as an optional helper for thumbnail/frame tasks if needed.

## 12. Unresolved Questions
- None.
