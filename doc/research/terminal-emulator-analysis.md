# Terminal Emulator Analysis

## 1. Research Objective
Identify the active terminal emulator and compare Linux terminal emulators available on Fedora for in-terminal video playback compatibility.

## 2. Date of Investigation
2026-12-06

## 3. System and Software Versions Examined
- **Installed locally:**
  - `konsole 26.08.3` (active terminal)
  - `kitty 0.51.1`
  - `gnome-terminal 3.60.0` (VTE `0.84.1`)
- **Evaluated via documentation:** WezTerm, Ghostty, Ptyxis

## 4. Technologies Investigated
Konsole, Kitty, GNOME Terminal (VTE), WezTerm, Ghostty, Ptyxis.

## 5. Technical Findings
| Terminal | Installed | Kitty Graphics | Kitty SHM (`t=s`) | Sixel | Notes |
|---|---|---|---|---|---|
| **Kitty 0.51.1** | Yes | Full | Yes | No | Reference implementation; fastest frame transfer via POSIX SHM |
| **Konsole 26.08.3** | Yes (active) | Partial (inline `t=d`) | No | Yes | Intentionally omits `t=s`/`t=f` for SSH safety; inline base64 only |
| **GNOME Terminal 3.60.0** | Yes | No | No | No | VTE 0.84.1 lacks Kitty/Sixel image protocols by default |
| **Ghostty** | No | Yes | Yes | No | Modern GPU terminal with Kitty graphics support |
| **WezTerm** | No | Partial/Yes | Limited | Yes | Supports Kitty graphics and Sixel |
| **Ptyxis** | No | No | No | No | Built on VTE; no native Kitty/Sixel pixel video path |

## 6. Advantages
- **Kitty 0.51.1** is already installed on the machine and supports the complete Kitty Graphics Protocol including POSIX shared memory (`t=s`) and animation/frame replacement (`a=f`).
- **Konsole 26.08.3** supports both Sixel and inline Kitty Graphics (`t=d`), allowing static thumbnails and lower-FPS inline frames.

## 7. Disadvantages
- Running inside **Konsole** with `mpv --vo=kitty --vo-kitty-use-shm=yes` will fail or fall back because Konsole does not implement `t=s` shared memory transfer.
- **GNOME Terminal** cannot display pixel graphics at all; it can only use audio-only mode or an explicit fallback.

## 8. Compatibility Findings
- `KONSOLE_VERSION` and `KONSOLE_DBUS_SERVICE` reliably identify Konsole in the environment.
- `KITTY_WINDOW_ID` and `TERM=xterm-kitty` reliably identify Kitty.
- Terminal capability querying via XTVERSION (`CSI > q`) or Kitty graphics query (`\x1b_Gi=31,s=1,v=1,a=q,t=d,f=24;AAAA\x1b\\`) provides runtime protocol verification.

## 9. Performance Findings
- Kitty with `t=s` avoids base64 encoding and PTY throughput bottlenecks.
- Konsole inline `t=d` requires base64 encoding every frame over the PTY, increasing CPU usage at high resolutions/framerates.

## 10. Sources and Direct URLs
- Kitty Graphics Protocol: https://sw.kovidgoyal.net/kitty/graphics-protocol/
- Konsole (KDE): https://konsole.kde.org/
- Ghostty: https://ghostty.org/
- WezTerm: https://wezterm.org/

## 11. Final Recommendation
1. Detect the active terminal and its graphics capabilities at startup.
2. Recommend **Kitty** (`kitty 0.51.1`, already installed) for optimal high-FPS SHM video playback.
3. Support **Konsole** via inline Kitty Graphics (`--vo-kitty-use-shm=no`) with lower target resolution (e.g., 360p/480p) or explicit user warning about PTY bandwidth.
4. On unsupported terminals (e.g., GNOME Terminal), explain the limitation clearly and offer Audio-Only mode or launching in Kitty, never silently falling back to `tct` mosaic.

## 12. Unresolved Questions
- Exact maximum sustainable FPS in Konsole 26.08.3 using inline Kitty graphics (`t=d`) at 360p vs 480p.
