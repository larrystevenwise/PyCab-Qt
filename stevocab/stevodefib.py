#!/usr/bin/env python3
#
# StevoDefib: Independent recovery monitor for StevoCab
#
# SPDX-License-Identifier: MIT
#

"""
Startup sequence:

systemd
   |
   +-- StevoDefib
          |
          +-- Wait for desktop
          +-- Display splash
          +-- Launch PyCab
          +-- Monitor recovery button
"""

import logging
import signal
from threading import Event
from gpiozero import Button
from pathlib import Path
import os
import select
import subprocess
import time
import threading
import uuid


GPIO_RECOVERY = 23
HOLD_SECONDS = 3.0

logger = logging.getLogger("stevodefib")
shutdown = Event()
pycab_unit = None

def wait_for_desktop(timeout=60):
    """Wait for labwc to become available, with a bounded timeout."""

    logger.info("StevoDefib: Waiting for desktop (timeout=%ss)", timeout)

    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:
        if desktop_ready():
            logger.info("StevoDefib: Desktop ready")
            return True

        time.sleep(1)

    logger.error(
        "StevoDefib: Desktop not ready after %ss",
        timeout,
    )
    return False


def desktop_ready():
    """Return True when the Wayland desktop is responding."""

    env = os.environ.copy()
    env["XDG_RUNTIME_DIR"] = f"/run/user/{os.getuid()}"
    env["WAYLAND_DISPLAY"] = "wayland-0"

    try:
        result = subprocess.run(
            ["wlrctl", "output", "list"],
            env=env,
            capture_output=True,
            text=True,
            timeout=3,
            check=True,
        )

        return bool(result.stdout.strip())

    except (
        subprocess.CalledProcessError,
        subprocess.TimeoutExpired,
        FileNotFoundError,
    ):
        return False


def wait_for_pycab(splash, env):
    """Close splash when PyCab's window appears."""

    try:
        subprocess.run(
            [
                "wlrctl",
                "window",
                "waitfor",
                "title:PyTrain — Engine Controls — PyCab",
            ],
            env=env,
            timeout=180,
            check=True,
        )

        logger.info("StevoDefib: PyCab window detected")

    except (subprocess.TimeoutExpired, subprocess.CalledProcessError):
        logger.error("StevoDefib: Timed out waiting for PyCab window")

    finally:
        if splash.poll() is None:
            splash.terminate()

            try:
                splash.wait(timeout=3)
            except subprocess.TimeoutExpired:
                splash.kill()
                splash.wait()

        if splash.stdin:
            splash.stdin.close()

        logger.info("StevoDefib: Splash closed")

def watch_pycab_startup(unit_name, splash, startup_time):
    """Forward PyCab startup milestones to StevoSplash."""

    milestones = [
        ("Listening for client requests", "Syncing with Lionel Base..."),
        ("Initial state loaded from Lionel Base", "Initializing StevoCab..."),
        ("PyTrain Service registered successfully", "Preparing PyCab display..."),
    ]

    cmd = [
        "journalctl",
        f"--user-unit={unit_name}.service",
        "--follow",
        "--no-pager",
        "--output=cat",
        "--lines=1000",
    ]

    journal = None
    seen = set()

    try:
        journal = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1,
        )

        while splash.poll() is None:
            ready, _, _ = select.select(
                [journal.stdout],
                [],
                [],
                0.5,
            )

            if not ready:
                if journal.poll() is not None:
                    logger.warning("StevoDefib: Journal watcher exited")
                    break
                continue

            line = journal.stdout.readline()

            if not line:
                break

            for trigger, message in milestones:
                if trigger in line and trigger not in seen:
                    seen.add(trigger)

                    try:
                        elapsed = time.monotonic() - startup_time
                        status = f"[{elapsed:5.1f}s] {message}"
                        splash.stdin.write((status + "\n").encode("utf-8"))
                        splash.stdin.flush()

                        logger.info(
                            "StevoSplash: %s",
                            message,
                        )

                    except (BrokenPipeError, OSError, ValueError):
                        return

                    break

    except OSError as exc:
        logger.error("StevoDefib: Journal watcher failed: %s", exc)

    finally:
        if journal is not None:
            if journal.poll() is None:
                journal.terminate()

            try:
                journal.wait(timeout=2)
            except subprocess.TimeoutExpired:
                journal.kill()
                journal.wait()

            if journal.stdout:
                journal.stdout.close()


def restart_pycab():
    global pycab_unit

    unit_name = f"stevocab-pycab-{uuid.uuid4().hex[:8]}"

    logger.info("StevoDefib: Restarting PyCab")

    env = os.environ.copy()
    env["DISPLAY"] = ":0"
    env["XDG_RUNTIME_DIR"] = "/run/user/1000"
    env["WAYLAND_DISPLAY"] = "wayland-0"

    splash = None

    try:
        splash = subprocess.Popen(
            [
                "/home/swise/Railroad/venvs/pycab/bin/python",
                "/home/swise/Railroad/src/PyCab-QT/stevocab/stevosplash.py",
            ],
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        logger.info("StevoDefib: Splash launched PID=%s", splash.pid)

    except OSError as exc:
        logger.error("StevoDefib: Splash launch failed: %s", exc)

    cmd = [
        "systemd-run",
        "--collect",
        "--user",
        f"--unit={unit_name}",
        "--property=KillSignal=SIGKILL",
        "--property=Type=exec",
        "--property=WorkingDirectory=/home/swise/Railroad/venvs/pycab",
        "--setenv=DISPLAY=:0",
        "--setenv=XDG_RUNTIME_DIR=/run/user/1000",
        "--setenv=WAYLAND_DISPLAY=wayland-0",
        "/home/swise/Railroad/venvs/pycab/bin/python",
        "-m", "pytrain_ui.qt.pycab",
        "-base", "192.168.86.76",
        "-scale-by", "0.9",
        "-row-height", "small",
        "-scope", "engine",
        "-startup", "remember",
        "-full-screen",
        "-buttons_file",
        "/home/swise/Railroad/src/PyCab-QT/stevocab/stevocab_buttons.py",
    ]

    try:
        startup_time = time.monotonic()
        subprocess.run(
            cmd,
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
            env=env,
        )

        pycab_unit = unit_name
        logger.info("StevoDefib: PyCab launch requested")

    except subprocess.CalledProcessError as exc:
        logger.error(
            "StevoDefib: PyCab launch failed: rc=%s stderr=%s",
            exc.returncode,
            exc.stderr.strip() if exc.stderr else "",
        )

        if splash:
            if splash.poll() is None:
                splash.terminate()
                try:
                    splash.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    splash.kill()
                    splash.wait()

            if splash.stdin:
                splash.stdin.close()
        return

    except subprocess.TimeoutExpired:
        logger.error("StevoDefib: PyCab launch timed out")

        if splash:
            if splash.poll() is None:
                splash.terminate()
                try:
                    splash.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    splash.kill()
                    splash.wait()

            if splash.stdin:
                splash.stdin.close()
        return

    if splash:
        threading.Thread(
            target=watch_pycab_startup,
            args=(unit_name, splash, startup_time),
            daemon=True,
        ).start()

        threading.Thread(
            target=wait_for_pycab,
            args=(splash, env),
            daemon=True,
        ).start()


def find_pycab_processes():
    """Find PyCab-Qt processes owned by the current user."""

    matches = []

    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue

        pid = int(entry.name)

        # Never identify ourselves as a target.
        if pid == os.getpid():
            continue

        try:
            # Only consider processes owned by our user.
            if entry.stat().st_uid != os.getuid():
                continue

            cmdline = (entry / "cmdline").read_bytes()
            args = cmdline.split(b"\0")

            # Match the exact Python module argument pair.
            for i in range(len(args) - 1):
                if (
                    args[i] == b"-m"
                    and args[i + 1] == b"pytrain_ui.qt.pycab"
                ):
                    matches.append(pid)
                    break

        except (OSError, ProcessLookupError):
            # Process may have exited during inspection.
            continue

    return sorted(matches)


def terminate_pycab(pid):
    """Send SIGTERM to a verified PyCab process using pidfd."""

    try:
        fd = os.pidfd_open(pid)

    except ProcessLookupError:
        logger.info("PyCab PID=%s already exited", pid)
        return False

    except OSError as exc:
        logger.error("Cannot open pidfd for PID=%s: %s", pid, exc)
        return False

    try:
        # Revalidate identity after obtaining the pidfd.
        try:
            proc = Path(f"/proc/{pid}")

            if proc.stat().st_uid != os.getuid():
                logger.warning("PID=%s ownership changed", pid)
                return False

            args = (proc / "cmdline").read_bytes().split(b"\0")

            if not any(
                args[i] == b"-m"
                and args[i + 1] == b"pytrain_ui.qt.pycab"
                for i in range(len(args) - 1)
            ):
                logger.warning("PID=%s is no longer PyCab", pid)
                return False

        except OSError:
            logger.info("PyCab PID=%s exited during validation", pid)
            return False

        logger.warning("StevoDefib: Sending SIGTERM to PyCab PID=%s", pid)

        signal.pidfd_send_signal(fd, signal.SIGTERM)

        # Wait up to 3 seconds for process exit.
        poller = select.poll()
        poller.register(fd, select.POLLIN)


        if poller.poll(3000):
            logger.info("PyCab PID=%s terminated gracefully", pid)
            return True

        logger.warning(
            "PyCab PID=%s ignored SIGTERM; escalating to SIGKILL",
            pid,
        )

        signal.pidfd_send_signal(fd, signal.SIGKILL)

        if poller.poll(2000):
            logger.critical("StevoDefib: CLEAR! PyCab PID=%s killed", pid)
            return True

        logger.error("PyCab PID=%s still alive after SIGKILL", pid)
        return False


    except ProcessLookupError:
        logger.info("PyCab PID=%s already exited", pid)
        return True

    except PermissionError as exc:
        logger.error("Permission denied terminating PID=%s: %s", pid, exc)
        return False

    finally:
        os.close(fd)


def recovery_requested():
    logger.critical("StevoDefib: CLEAR! Recovery requested")

    pids = find_pycab_processes()

    if not pids:
        logger.warning("StevoDefib: No PyCab process found")
        return

    if len(pids) != 1:
        logger.error(
            "StevoDefib: Expected one PyCab process, found %s",
            len(pids),
        )
        return

    if terminate_pycab(pids[0]):
        restart_pycab()
    else:
        logger.error("StevoDefib: PyCab termination failed")


def stop_pycab_unit():
    """Stop the transient PyCab unit launched by this StevoDefib instance."""
    global pycab_unit

    if pycab_unit is None:
        return

    unit = f"{pycab_unit}.service"
    env = os.environ.copy()
    env["XDG_RUNTIME_DIR"] = f"/run/user/{os.getuid()}"

    try:
        subprocess.run(
            ["systemctl", "--user", "stop", unit],
            check=True,
            capture_output=True,
            text=True,
            timeout=15,
            env=env,
        )
        logger.info("StevoDefib: Stopped PyCab unit %s", unit)
        pycab_unit = None
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as exc:
        logger.error("StevoDefib: Failed to stop PyCab unit %s: %s", unit, exc)


def terminate(signum, frame):
    logger.info("StevoDefib: shutting down")
    shutdown.set()


def adopt_pycab_unit(pids):
    """Adopt the transient user unit containing the existing PyCab PID."""
    global pycab_unit

    if len(pids) != 1:
        logger.error("StevoDefib: Cannot adopt %s PyCab processes", len(pids))
        return False

    try:
        cgroups = Path(f"/proc/{pids[0]}/cgroup").read_text()
        units = {
            part.removesuffix(".service")
            for line in cgroups.splitlines()
            for part in line.split(":", 2)[-1].split("/")
            if part.startswith("stevocab-pycab-") and part.endswith(".service")
        }
        if len(units) != 1:
            logger.error("StevoDefib: No unique PyCab unit for PID=%s", pids[0])
            return False

        unit = units.pop()
        result = subprocess.run(
            ["systemctl", "--user", "is-active", f"{unit}.service"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode != 0 or result.stdout.strip() != "active":
            logger.error("StevoDefib: PyCab unit %s is not active", unit)
            return False

        pycab_unit = unit
        logger.info("StevoDefib: Adopted existing PyCab unit %s.service", unit)
        return True
    except (OSError, subprocess.TimeoutExpired) as exc:
        logger.error("StevoDefib: PyCab unit adoption failed: %s", exc)
        return False


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    signal.signal(signal.SIGTERM, terminate)
    signal.signal(signal.SIGINT, terminate)

    # Wait for desktop, then launch PyCab if absent.
    if wait_for_desktop():
        pids = find_pycab_processes()

        if pids:
            logger.info("StevoDefib: PyCab already running at startup: %s", pids)
            if not adopt_pycab_unit(pids):
                logger.error("StevoDefib: Unable to adopt running PyCab unit")
        else:
            restart_pycab()
    else:
        logger.error(
            "StevoDefib: Desktop unavailable; skipping PyCab startup"
        )

    # Arm GPIO23 after the startup attempt.
    with Button(
        GPIO_RECOVERY,
        pull_up=True,
        bounce_time=0.1,
        hold_time=HOLD_SECONDS,
        hold_repeat=False,
    ) as button:

        button.when_held = recovery_requested

        logger.info(
            "StevoDefib armed: GPIO=%s HOLD=%ss",
            GPIO_RECOVERY,
            HOLD_SECONDS,
        )

        shutdown.wait()

    stop_pycab_unit()
    logger.info("StevoDefib stopped")


if __name__ == "__main__":
    main()
