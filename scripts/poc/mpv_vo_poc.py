#!/usr/bin/env python3
"""Phase 1 PoC (#12, #13): MPV --vo=kitty + VA-API + JSON IPC + SIGWINCH + clean restoration."""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import select
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import termios
import time
import tty


def get_terminal_size_px() -> tuple[int, int, int, int]:
    """Return (cols, rows, width_px, height_px) via TIOCGWINSZ."""
    try:
        packed = fcntl.ioctl(sys.stdout.fileno(), termios.TIOCGWINSZ, b"\x00" * 8)
        rows, cols, xpixel, ypixel = struct.unpack("HHHH", packed)
        return cols, rows, xpixel, ypixel
    except OSError:
        return 80, 24, 640, 360


def send_ipc(sock_path: str, command: list) -> dict | None:
    """Send a single JSON IPC command to mpv and return the response."""
    if not os.path.exists(sock_path):
        return None
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(0.5)
            s.connect(sock_path)
            payload = (json.dumps({"command": command}) + "\n").encode("utf-8")
            s.sendall(payload)
            data = s.recv(4096)
            if data:
                return json.loads(data.decode("utf-8").splitlines()[0])
    except (OSError, json.JSONDecodeError):
        return None
    return None


def restore_terminal(fd: int | None, old_termios: list | None) -> None:
    """Restore termios, clear Kitty images, show cursor, and exit alt-screen."""
    if fd is not None and old_termios is not None:
        try:
            termios.tcsetattr(fd, termios.TCSADRAIN, old_termios)
        except termios.error:
            pass
    try:
        sys.stdout.buffer.write(b"\x1b_Ga=d,d=A,q=2;\x1b\\\x1b[?25h\x1b[?1049l")
        sys.stdout.buffer.flush()
    except OSError:
        pass


def run_mpv_poc(source: str, use_shm: bool, hwdec: str, headless: bool) -> int:
    """Launch mpv with --vo=kitty, IPC, SIGWINCH tracking, and raw key forwarding."""
    cols, rows, w_px, h_px = get_terminal_size_px()
    if w_px == 0 or h_px == 0:
        w_px, h_px = 640, 360

    sock_dir = tempfile.mkdtemp(prefix="termtube_poc_")
    sock_path = os.path.join(sock_dir, "mpv.sock")

    cmd = [
        "mpv",
        "--no-config",
        f"--input-ipc-server={sock_path}",
        "--no-input-terminal",
        "--vo=kitty",
        f"--vo-kitty-use-shm={'yes' if use_shm else 'no'}",
        "--vo-kitty-alt-screen=yes",
        f"--vo-kitty-cols={cols}",
        f"--vo-kitty-rows={rows}",
        f"--vo-kitty-width={w_px}",
        f"--vo-kitty-height={h_px}",
        f"--hwdec={hwdec}",
        "--hwdec-software-fallback=yes",
        "--keep-open=no",
        source,
    ]
    if headless:
        cmd.extend(["--ao=null"])

    stdin_fd = sys.stdin.fileno() if sys.stdin.isatty() else None
    old_termios = termios.tcgetattr(stdin_fd) if stdin_fd is not None else None
    resized = False

    def _on_winch(_signum, _frame):
        nonlocal resized
        resized = True

    old_winch = signal.signal(signal.SIGWINCH, _on_winch)
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL if headless else None,
        stderr=subprocess.DEVNULL if headless else None,
    )

    try:
        if stdin_fd is not None and not headless:
            tty.setcbreak(stdin_fd)

        while proc.poll() is None:
            if resized:
                resized = False
                new_cols, new_rows, new_w, new_h = get_terminal_size_px()
                send_ipc(sock_path, ["show-text", f"Resized: {new_cols}x{new_rows} ({new_w}x{new_h}px)", 1500])

            if stdin_fd is not None and not headless:
                rlist, _, _ = select.select([stdin_fd], [], [], 0.1)
                if rlist:
                    ch = os.read(stdin_fd, 3)
                    if ch in (b"q", b"Q", b"\x03"):
                        send_ipc(sock_path, ["quit"])
                        break
                    elif ch == b" ":
                        send_ipc(sock_path, ["cycle", "pause"])
                    elif ch == b"\x1b[C":  # Right arrow
                        send_ipc(sock_path, ["seek", 5])
                    elif ch == b"\x1b[D":  # Left arrow
                        send_ipc(sock_path, ["seek", -5])
                    elif ch == b"\x1b[A":  # Up arrow
                        send_ipc(sock_path, ["add", "volume", 5])
                    elif ch == b"\x1b[B":  # Down arrow
                        send_ipc(sock_path, ["add", "volume", -5])
                    elif ch in (b"m", b"M"):
                        send_ipc(sock_path, ["cycle", "mute"])
            else:
                time.sleep(0.1)
    finally:
        signal.signal(signal.SIGWINCH, old_winch)
        if proc.poll() is None:
            send_ipc(sock_path, ["quit"])
            try:
                proc.wait(timeout=1.5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        restore_terminal(stdin_fd, old_termios)
        if os.path.exists(sock_path):
            os.unlink(sock_path)
        os.rmdir(sock_dir)

    return proc.returncode or 0


def main() -> None:
    parser = argparse.ArgumentParser(description="MPV vo=kitty + IPC + restore PoC")
    parser.add_argument("source", help="Video file or stream URL")
    parser.add_argument("--no-shm", action="store_true", help="Disable Kitty SHM (for Konsole)")
    parser.add_argument("--hwdec", default="vaapi-copy")
    parser.add_argument("--headless", action="store_true")
    args = parser.parse_args()
    rc = run_mpv_poc(args.source, use_shm=not args.no_shm, hwdec=args.hwdec, headless=args.headless)
    sys.exit(rc)


if __name__ == "__main__":
    main()
