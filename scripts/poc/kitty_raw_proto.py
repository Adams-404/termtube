#!/usr/bin/env python3
"""Phase 1 PoC (#11): Raw Kitty Graphics Protocol frame-rendering prototype.

Decodes RGB24 frames via ffmpeg and transmits them using either:
- Direct inline base64 (t=d)
- POSIX shared memory (t=s)

Measures achieved FPS, CPU time, and cleans up Kitty images on exit.
"""

from __future__ import annotations

import argparse
import base64
import ctypes
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

# Load librt / libc for POSIX shm_open / shm_unlink
_libc = ctypes.CDLL("libc.so.6", use_errno=True)
_libc.shm_open.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_uint]
_libc.shm_open.restype = ctypes.c_int
_libc.shm_unlink.argtypes = [ctypes.c_char_p]
_libc.shm_unlink.restype = ctypes.c_int

KITTY_IMG_ID = 4242


def send_kitty_direct(rgb_bytes: bytes, width: int, height: int, image_id: int = KITTY_IMG_ID) -> None:
    """Transmit a single RGB24 frame inline via base64 chunks (t=d)."""
    b64 = base64.b64encode(rgb_bytes)
    chunk_size = 4096
    out = sys.stdout.buffer
    out.write(b"\x1b[H")  # Home cursor
    for i in range(0, len(b64), chunk_size):
        chunk = b64[i : i + chunk_size]
        more = 1 if (i + chunk_size) < len(b64) else 0
        if i == 0:
            header = f"\x1b_Ga=T,f=24,s={width},v={height},i={image_id},t=d,q=2,m={more};".encode()
        else:
            header = f"\x1b_Gm={more};".encode()
        out.write(header + chunk + b"\x1b\\")
    out.flush()


def send_kitty_shm(
    rgb_bytes: bytes,
    width: int,
    height: int,
    shm_name: bytes,
    image_id: int = KITTY_IMG_ID,
) -> None:
    """Transmit a single RGB24 frame via POSIX shared memory (t=s)."""
    fd = _libc.shm_open(shm_name, os.O_CREAT | os.O_RDWR, 0o600)
    if fd < 0:
        err = ctypes.get_errno()
        raise OSError(err, os.strerror(err))
    try:
        os.ftruncate(fd, len(rgb_bytes))
        import mmap

        with mmap.mmap(fd, len(rgb_bytes), mmap.MAP_SHARED, mmap.PROT_WRITE) as mm:
            mm.write(rgb_bytes)
    finally:
        os.close(fd)

    b64_name = base64.b64encode(shm_name).decode("ascii")
    out = sys.stdout.buffer
    out.write(b"\x1b[H")
    out.write(f"\x1b_Ga=T,f=24,s={width},v={height},i={image_id},t=s,q=2;{b64_name}\x1b\\".encode())
    out.flush()


def cleanup_kitty(shm_name: bytes | None = None) -> None:
    """Delete all Kitty images and restore cursor/alt-screen."""
    sys.stdout.buffer.write(f"\x1b_Ga=d,d=I,i={KITTY_IMG_ID},q=2;\x1b\\\x1b[?25h".encode())
    sys.stdout.buffer.flush()
    if shm_name is not None:
        _libc.shm_unlink(shm_name)


def run_prototype(
    input_path: str,
    width: int,
    height: int,
    mode: str,
    fps_limit: int,
    headless: bool,
) -> dict:
    """Run the raw Kitty frame-rendering prototype and return measured stats."""
    frame_size = width * height * 3
    cmd = [
        "ffmpeg",
        "-loglevel", "error",
        "-re",
        "-i", input_path,
        "-vf", f"scale={width}:{height}",
        "-r", str(fps_limit),
        "-f", "rawvideo",
        "-pix_fmt", "rgb24",
        "pipe:1",
    ]

    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    frames = 0
    t_start = time.monotonic()
    shm_name = f"/termtube_poc_{os.getpid()}".encode("ascii")

    stop = False

    def _handle_sig(_signum, _frame):
        nonlocal stop
        stop = True

    old_sigint = signal.signal(signal.SIGINT, _handle_sig)
    old_sigterm = signal.signal(signal.SIGTERM, _handle_sig)

    try:
        if not headless:
            sys.stdout.buffer.write(b"\x1b[?1049h\x1b[?25l\x1b[2J")
            sys.stdout.buffer.flush()

        assert proc.stdout is not None
        while not stop:
            buf = proc.stdout.read(frame_size)
            if len(buf) < frame_size:
                break
            if not headless:
                if mode == "shm":
                    send_kitty_shm(buf, width, height, shm_name)
                else:
                    send_kitty_direct(buf, width, height)
            else:
                # Headless mode: still exercise the exact encoding/SHM write path
                if mode == "shm":
                    fd = _libc.shm_open(shm_name, os.O_CREAT | os.O_RDWR, 0o600)
                    if fd >= 0:
                        try:
                            os.ftruncate(fd, len(buf))
                            import mmap
                            with mmap.mmap(fd, len(buf), mmap.MAP_SHARED, mmap.PROT_WRITE) as mm:
                                mm.write(buf)
                        finally:
                            os.close(fd)
                else:
                    _ = base64.b64encode(buf)
            frames += 1
    finally:
        signal.signal(signal.SIGINT, old_sigint)
        signal.signal(signal.SIGTERM, old_sigterm)
        proc.terminate()
        proc.wait(timeout=3)
        if not headless:
            cleanup_kitty(shm_name if mode == "shm" else None)
            sys.stdout.buffer.write(b"\x1b[?1049l")
            sys.stdout.buffer.flush()
        elif mode == "shm":
            _libc.shm_unlink(shm_name)

    elapsed = max(time.monotonic() - t_start, 0.001)
    return {
        "mode": mode,
        "width": width,
        "height": height,
        "frames": frames,
        "elapsed_s": round(elapsed, 2),
        "achieved_fps": round(frames / elapsed, 2),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Kitty Graphics Protocol raw frame prototype")
    parser.add_argument("input", help="Input video file or URL")
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=360)
    parser.add_argument("--mode", choices=["shm", "direct"], default="shm")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--headless", action="store_true", help="Benchmark encoding/SHM without writing APC to stdout")
    args = parser.parse_args()

    stats = run_prototype(args.input, args.width, args.height, args.mode, args.fps, args.headless)
    print(f"PoC Result: {stats}")


if __name__ == "__main__":
    main()
