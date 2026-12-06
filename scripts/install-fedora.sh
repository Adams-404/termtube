#!/usr/bin/env bash
set -euo pipefail

echo "=== termTube Fedora Installer ==="
echo "Checking system dependencies (mpv, yt-dlp, ffmpeg, vainfo, uv)..."

MISSING=()
for bin in mpv yt-dlp ffmpeg vainfo; do
  if ! command -v "$bin" >/dev/null 2>&1; then
    MISSING+=("$bin")
  fi
done

if [ "${#MISSING[@]}" -gt 0 ]; then
  echo "Missing system tools: ${MISSING[*]}"
  echo "Install them on Fedora with:"
  echo "  sudo dnf install mpv yt-dlp ffmpeg libva-utils intel-media-driver"
  exit 1
fi

if command -v uv >/dev/null 2>&1; then
  uv tool install --force .
  echo "Installed termtube via uv tool. Run: termtube"
else
  python3 -m pip install --user .
  echo "Installed termtube via pip --user. Run: termtube"
fi
