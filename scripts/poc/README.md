# Phase 1 Rendering Proof of Concept

Two standalone prototypes validating in-terminal pixel video rendering on Fedora 45 (ThinkPad T490s):

1. **`kitty_raw_proto.py`** (Issue #11):
   - Decodes RGB24 frames via `ffmpeg` and transmits them using the Kitty Graphics Protocol (`t=s` POSIX shared memory and `t=d` inline base64).
   - Verified 90/90 frames at 640x360 (`32.86 fps` in `shm` mode, `30.83 fps` in `direct` mode) with clean `a=d` image deletion.

2. **`mpv_vo_poc.py`** (Issues #12, #13):
   - Launches `mpv --vo=kitty` with `--hwdec=vaapi-copy`, `--input-ipc-server`, `--no-input-terminal`, `SIGWINCH` resize detection, raw `termios` key forwarding, and guaranteed terminal/socket/process cleanup on exit or `Ctrl+C`.
