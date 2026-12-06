# Playback Comparison

## Hardware Decoding vs. Software Decoding (Measured on Intel UHD 620)

| Codec & Resolution | `hwdec=no` CPU% | `hwdec=vaapi-copy` CPU% | CPU Savings | Memory (RSS) |
|---|---:|---:|---:|---:|
| **720p H.264 (`vo=null`)** | 37% | 25% | -32% | 128.8 -> 117.4 MB |
| **720p VP9 (`vo=null`)** | 47% | 23% | -51% | 105.6 -> 102.2 MB |
| **720p H.264 (`vo=kitty`, shm)** | 123% | 105% | -15% | 148.3 -> 137.2 MB |

## Conclusion
`hwdec=vaapi-copy` provides substantial, measurable CPU and memory reductions for both H.264 and VP9, and should be enabled by default whenever VA-API is available.
