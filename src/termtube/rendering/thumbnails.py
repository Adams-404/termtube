"""Thumbnail fetching and Kitty Graphics Protocol static image rendering."""

from __future__ import annotations

import base64
import shutil
import subprocess
import sys

import httpx

THUMB_IMAGE_ID = 9001


async def fetch_thumbnail_bytes(url: str, timeout: float = 5.0) -> bytes | None:
    """Download a thumbnail image asynchronously."""
    if not url or not url.startswith(("https://", "http://")):
        return None
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            return resp.content
    except httpx.HTTPError:
        return None


def convert_to_png_bytes(image_bytes: bytes, width: int = 320) -> bytes | None:
    """Convert JPEG/WebP thumbnail bytes to PNG using ffmpeg if available."""
    if image_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return image_bytes
    if not shutil.which("ffmpeg"):
        return None
    try:
        proc = subprocess.run(
            [
                "ffmpeg",
                "-loglevel", "error",
                "-i", "pipe:0",
                "-vf", f"scale={width}:-1",
                "-f", "image2pipe",
                "-vcodec", "png",
                "pipe:1",
            ],
            input=image_bytes,
            capture_output=True,
            timeout=5,
        )
        if proc.returncode == 0 and proc.stdout:
            return proc.stdout
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def build_kitty_png_sequence(
    png_bytes: bytes,
    cols: int,
    rows: int,
    col_pos: int,
    row_pos: int,
    image_id: int = THUMB_IMAGE_ID,
) -> bytes:
    """Build a Kitty Graphics Protocol escape sequence to display a PNG at (row_pos, col_pos)."""
    b64 = base64.b64encode(png_bytes)
    chunk_size = 4096
    parts: list[bytes] = [f"\x1b[{row_pos};{col_pos}H".encode("ascii")]
    for i in range(0, len(b64), chunk_size):
        chunk = b64[i : i + chunk_size]
        more = 1 if (i + chunk_size) < len(b64) else 0
        if i == 0:
            header = (
                f"\x1b_Ga=T,f=100,i={image_id},c={cols},r={rows},t=d,q=2,m={more};"
            ).encode("ascii")
        else:
            header = f"\x1b_Gm={more};".encode("ascii")
        parts.append(header + chunk + b"\x1b\\")
    return b"".join(parts)


def delete_kitty_thumbnail(image_id: int = THUMB_IMAGE_ID) -> None:
    """Delete the rendered thumbnail from the terminal."""
    buf = getattr(sys.stdout, "buffer", None)
    if buf is None:
        return
    try:
        buf.write(f"\x1b_Ga=d,d=I,i={image_id},q=2;\x1b\\".encode("ascii"))
        buf.flush()
    except OSError:
        pass
