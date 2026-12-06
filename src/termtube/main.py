"""CLI entrypoint for termTube."""

from __future__ import annotations

import argparse
import sys

from termtube.config import load_config
from termtube.hardware import detect_hardware, detect_terminal
from termtube.ui import TermTubeApp
from termtube.utils import check_dependencies


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="termtube",
        description="Terminal-native YouTube search and media player",
    )
    parser.add_argument("--audio-only", action="store_true", help="Default to audio-only playback")
    parser.add_argument("--check-deps", action="store_true", help="Check system dependencies and exit")
    parser.add_argument("--debug", action="store_true", help="Enable debug logging")
    args = parser.parse_args(argv)

    deps = check_dependencies()
    if args.check_deps:
        hw = detect_hardware()
        term = detect_terminal()
        print("termTube Dependency & Capability Check:")
        for d in deps:
            status = "OK" if d.found else ("MISSING (required)" if d.required else "missing (optional)")
            print(f"  - {d.name:<8} {status}  {d.path or d.install_hint}")
        print(f"  - Terminal: {term.terminal_name} (kitty_gfx={term.kitty_graphics}, shm={term.kitty_shm})")
        print(f"  - VA-API:   {hw.vaapi_available} (codecs={sorted(hw.decode_codecs)})")
        missing_req = [d for d in deps if d.required and not d.found]
        return 1 if missing_req else 0

    missing_req = [d for d in deps if d.required and not d.found]
    if missing_req:
        print("Missing required system dependencies:", file=sys.stderr)
        for d in missing_req:
            print(f"  - {d.name}: install with `{d.install_hint}`", file=sys.stderr)
        return 1

    cfg = load_config()
    if args.audio_only:
        cfg.default_audio_only = True

    app = TermTubeApp(config=cfg, debug=args.debug)
    app.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
