#!/usr/bin/env python3
"""Record StevoCab Wayland screen and rotate video to portrait."""
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

HOME = Path.home()
LANDSCAPE = HOME / "stevocab-landscape.mp4"
PORTRAIT = HOME / "stevocab-portrait.mp4"
LOG = Path(__file__).with_name("record-log.txt")
STOP_TIMEOUT = 15


def request_stop(_sig, _frame):
    raise KeyboardInterrupt


def main():
    signal.signal(signal.SIGTERM, request_stop)
    env = os.environ.copy()
    env["XDG_RUNTIME_DIR"] = f"/run/user/{os.getuid()}"
    env["WAYLAND_DISPLAY"] = "wayland-0"
    if not all(shutil.which(x) for x in ("wf-recorder", "ffmpeg", "wlrctl")):
        print("Missing wf-recorder, ffmpeg, or wlrctl", file=sys.stderr)
        return 1

    LANDSCAPE.unlink(missing_ok=True)
    PORTRAIT.unlink(missing_ok=True)
    with LOG.open("w") as log:
        print("Recording! And... ACTION! Press Ctrl+C to stop.", flush=True)
        try:
            recorder = subprocess.Popen(
                ["wf-recorder", "-f", str(LANDSCAPE), "-y"],
                env=env, stdin=subprocess.DEVNULL,
                stdout=log, stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        except OSError as exc:
            print(f"Cannot start recorder: {exc}", file=sys.stderr)
            return 1

        interrupted = False
        try:
            rc = recorder.wait()
        except KeyboardInterrupt:
            interrupted = True
            print("Stopping recorder; waking Wayland...", flush=True)
            if recorder.poll() is None:
                recorder.send_signal(signal.SIGINT)
            deadline = time.monotonic() + STOP_TIMEOUT
            while recorder.poll() is None and time.monotonic() < deadline:
                try:
                    subprocess.run(
                        ["wlrctl", "pointer", "move", "1", "0"],
                        env=env, stdin=subprocess.DEVNULL,
                        stdout=log, stderr=subprocess.STDOUT,
                        timeout=2, check=False,
                    )
                except subprocess.TimeoutExpired:
                    log.write("wlrctl timed out\n")
                if recorder.poll() is None:
                    time.sleep(0.2)
            try:
                rc = recorder.wait(timeout=max(0.1, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                print("Recorder did not exit; terminating it. Original may be incomplete.", file=sys.stderr)
                recorder.terminate()
                try:
                    recorder.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    recorder.kill()
                    recorder.wait()
                return 1

        if not LANDSCAPE.is_file() or LANDSCAPE.stat().st_size == 0:
            print(f"No recording produced; see {LOG}", file=sys.stderr)
            return 1
        if not interrupted and rc != 0:
            print(f"Recorder failed (rc={rc}); see {LOG}", file=sys.stderr)
            return 1

        print("Rotating to portrait view...", flush=True)
        result = subprocess.run(
            ["ffmpeg", "-y", "-i", str(LANDSCAPE),
             "-vf", "transpose=cclock", "-c:v", "libx264", "-crf", "20",
             str(PORTRAIT)],
            stdin=subprocess.DEVNULL, stdout=log,
            stderr=subprocess.STDOUT, check=False,
        )
        if result.returncode != 0:
            print(f"Rotation failed; see {LOG}. Original kept: {LANDSCAPE}", file=sys.stderr)
            return 1

    print(f"Done! {PORTRAIT}")
    print(f"Original: {LANDSCAPE} | Log: {LOG}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
