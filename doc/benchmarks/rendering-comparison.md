# Rendering Comparison

## Comparison of Terminal Rendering Approaches (Measured + Technical Analysis)

| Approach | Visual Quality | Measured MPV CPU% (720p->360p) | Measured MPV CPU% (360p->360p) | MaxRSS (MB) | Terminal Support |
|---|---|---:|---:|---:|---|
| **`vo=kitty` (`shm=yes`)** | True pixel video | 105% (`vaapi-copy`) | **52%** (`vaapi-copy`) | 113.8–137.2 | Kitty, Ghostty |
| **`vo=kitty` (`shm=no`)** | True pixel video | 142% (`hwdec=no`) | Not yet measured | 152.0 | Kitty, Konsole |
| **`vo=tct` (80x24)** | Blurry half-block mosaic | 132% (`hwdec=no`) | Not measured | 141.7 | Any truecolor terminal |
| **Audio-only (`--no-video`)** | N/A (audio only) | 12% | 12% | 89.5 | Any terminal |

## Conclusion
`vo=kitty` with `--vo-kitty-use-shm=yes` and viewport-matched stream resolution (`360p`/`480p` windowed, `720p` maximized) delivers true pixel video at **lower CPU** than `vo=tct` character mosaics.
