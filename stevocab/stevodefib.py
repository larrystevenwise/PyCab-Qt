#!/usr/bin/env python3
#
# StevoDefib: Independent recovery monitor for StevoCab
#
# SPDX-License-Identifier: MIT
#

import logging
import signal
from threading import Event
from gpiozero import Button
from pathlib import Path
import os
import select
import subprocess


GPIO_RECOVERY = 23
HOLD_SECONDS = 3.0

logger = logging.getLogger("stevodefib")
shutdown = Event()


def restart_pycab():
    import uuid

    unit_name = f"stevocab-pycab-{uuid.uuid4().hex[:8]}"

    logger.info("StevoDefib: Restarting PyCab")

    cmd = [
        "systemd-run",
        "--collect",
        "--user",
        f"--unit={unit_name}",
        "--property=Type=exec",
        "--setenv=DISPLAY=:0",
        "--setenv=XDG_RUNTIME_DIR=/run/user/1000",
        "/home/swise/launch_pycab.bash",
    ]

    try:
        subprocess.run(
            cmd,
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
        )

        logger.info("StevoDefib: PyCab launch requested")

    except subprocess.CalledProcessError as exc:
        logger.error(
            "StevoDefib: PyCab launch failed: rc=%s stderr=%s",
            exc.returncode,
            exc.stderr.strip() if exc.stderr else "",
        )

    except subprocess.TimeoutExpired:
        logger.error("StevoDefib: PyCab launch timed out")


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


def terminate(signum, frame):
    logger.info("StevoDefib: shutting down")
    shutdown.set()


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    signal.signal(signal.SIGTERM, terminate)
    signal.signal(signal.SIGINT, terminate)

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

    logger.info("StevoDefib stopped")


if __name__ == "__main__":
    main()
