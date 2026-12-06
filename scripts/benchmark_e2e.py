#!/usr/bin/env python3
"""Phase 5 benchmark: Measure termtube warm-start time and CLI check-deps latency."""

import subprocess
import time

runs = 3
times = []
for _ in range(runs):
    t0 = time.monotonic()
    subprocess.run([".venv/bin/termtube", "--check-deps"], stdout=subprocess.DEVNULL, check=True)
    times.append(time.monotonic() - t0)

avg = sum(times) / len(times)
print(f"Warm-start (--check-deps) over {runs} runs: {[round(t, 3) for t in times]}s | avg={avg:.3f}s")
