# Terminal Graphics Protocols

## 1. Research Objective
Evaluate terminal pixel-graphics protocols for continuous video frame rendering, focusing on throughput, CPU overhead, resizing, and frame cleanup.

## 2. Date of Investigation
2026-12-06

## 3. System and Software Versions Examined
- Kitty Graphics Protocol (Kitty `0.51.1`)
- Sixel (DEC VT340 / Konsole `26.08.3`)
- iTerm2 Inline Images Protocol (`OSC 1337`)

## 4. Technologies Investigated
1. Kitty Graphics Protocol (Direct `t=d`, File `t=f`, POSIX Shared Memory `t=s`, Unicode Placeholders `U=1`)
2. Sixel Graphics
3. iTerm2 Inline Images Protocol

## 5. Technical Findings
### Kitty Graphics Protocol
- Transmits raw RGB (`f=24`), RGBA (`f=32`), or PNG (`f=100`) pixel data via APC escape sequences (`\x1b_G...;\x1b\\`).
- Supports image IDs (`i=<id>`), placement IDs (`p=<id>`), in-place replacement/animation frames (`a=f`), and explicit deletion (`a=d`).
- **Shared Memory (`t=s`):** Client writes raw pixels to a POSIX SHM object (`shm_open`) and sends only the base64-encoded SHM name over the PTY. Eliminates base64 encoding of pixel data and PTY saturation.
- **Unicode Placeholders (`U=1`):** Places `U+10EEEE` characters with row/column diacritics so TUI frameworks can manage layout cells while the terminal renders the image inside that cell rectangle.

### Sixel
- Encodes 6-pixel-tall vertical strips into printable ASCII characters with a limited color palette (typically 256 colors per frame, requiring quantization).
- High CPU cost per frame for palette quantization + RLE encoding; no native shared-memory transport; no image ID replacement without cursor repositioning.
- Not supported by `mpv v0.41.0` (`sixel` VO is absent in Fedora's build).

### iTerm2 Inline Images Protocol (`OSC 1337`)
- Base64-encodes entire PNG/JPEG images inline. Designed for static images; lacks SHM and frame-delta semantics; limited Linux terminal support.

## 6. Advantages
- **Kitty Graphics Protocol (`t=s`)** is the only protocol supporting zero-copy/low-copy shared memory frame transfer, 24/32-bit true color without palette quantization, and explicit image ID management/deletion.

## 7. Disadvantages
- **Kitty `t=s`** only works locally (not over SSH) and is not implemented in Konsole.
- **Direct (`t=d`)** requires base64 encoding ~900 KB–3.6 MB per raw frame (at 640x360–1280x720 RGBA), creating PTY pressure at 30 FPS.

## 8. Compatibility Findings
- Kitty 0.51.1: Full Kitty Graphics (`t=d`, `t=s`, `a=f`, `U=1`).
- Konsole 26.08.3: Inline Kitty Graphics (`t=d`), Sixel.
- GNOME Terminal 3.60.0: None.

## 9. Performance Findings
Measured in `doc/benchmarks/baseline-results.md` and `doc/benchmarks/rendering-comparison.md`.

## 10. Sources and Direct URLs
- Kitty Graphics Protocol Specification: https://sw.kovidgoyal.net/kitty/graphics-protocol/
- MPV `vo=kitty` manual: https://mpv.io/manual/stable/#video-output-drivers-kitty

## 11. Final Recommendation
Adopt **Kitty Graphics Protocol** as the primary rendering protocol:
- Use **SHM (`t=s`)** when the terminal supports it (Kitty, Ghostty).
- Use **Direct (`t=d`)** as an explicit lower-resolution/FPS mode on terminals with partial Kitty support (Konsole).
- Never silently fall back to `tct` character mosaics.

## 12. Unresolved Questions
- Whether Unicode placeholder mode (`U=1`) is needed if `mpv --vo=kitty` manages a dedicated region or alternate screen.
