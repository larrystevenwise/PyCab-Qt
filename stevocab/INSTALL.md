# StevoCab 1.0 Installation and Recovery Notes

> Working deployment notes for `stevopi4` (Raspberry Pi 4), updated for the direct systemd-managed PyCab launcher and selectable throttle modes. StevoCab 1.0 is an **alpha prototype**, not an automated installer. Review paths, permissions, and service settings against the checked-in files before deploying elsewhere.

## Architecture

- Host/user: `stevopi4` / `swise`.
- GUI: PyCab-Qt under the existing graphical desktop (LightDM/labwc, Wayland).
- Hardware controls: `stevocab/stevocab_buttons.py`, loaded by PyCab's `-buttons_file` option.
- Recovery supervisor: `stevodefib.py` as the **system** service `stevodefib.service`, running as `swise`.
- PyCab: launched **directly** by `systemd-run --user` into a uniquely named transient user service, `stevocab-pycab-*.service`. The old `/home/swise/launch_pycab.bash` is no longer used by StevoDefib.
- Red recovery button: GPIO23 (BCM), physical header pin 16, active low. Hold approximately 3 seconds to restart PyCab; this is not a locomotive emergency-stop command.
- Auxiliary panels: `stevohelp.py`, `stevostatus.py`, and persistent throttle-target `stevohud.py`.
- Configuration: repository-local `stevocab.ini`, accessed through `stevocab_config.py`.

## Paths and Python environment

```text
/home/swise/Railroad/src/PyCab-QT/stevocab/
    stevocab_buttons.py
    stevocab_config.py
    stevocab.ini
    stevodefib.py
    stevodefib.service
    stevohelp.py
    stevostatus.py
    stevohud.py
    stevosplash.py
    requirements.txt
/home/swise/Railroad/venvs/pycab/
```

Activate the existing virtual environment:

```bash
source /home/swise/Railroad/venvs/pycab/bin/activate
cd /home/swise/Railroad/src/PyCab-QT
python -m pip install -r stevocab/requirements.txt
```

The tested installation uses Python 3.13.x. PyTrain and PyCab-Qt must be installed separately according to their upstream instructions. The hardware requirements include GPIO Zero, `lgpio`, `gpiod`, Adafruit Blinka, and the ADS1x15 driver. Enable I2C for the ADS1115 and verify wiring before testing thumbsticks.

## PyCab launch

StevoDefib requests a transient **user** unit using `systemd-run --user`. The direct command executed in that unit is equivalent to:

```bash
/home/swise/Railroad/venvs/pycab/bin/python -m pytrain_ui.qt.pycab \
  -base 192.168.86.76 \
  -scale-by 0.9 \
  -row-height small \
  -scope engine \
  -startup remember \
  -full-screen \
  -buttons_file /home/swise/Railroad/src/PyCab-QT/stevocab/stevocab_buttons.py
```

StevoDefib supplies the graphical-session environment (including `DISPLAY=:0`, `WAYLAND_DISPLAY=wayland-0`, and `XDG_RUNTIME_DIR=/run/user/1000`) and sets the transient unit working directory to `/home/swise/Railroad/venvs/pycab`. The unit uses `Type=exec` and `KillSignal=SIGKILL` in the tested configuration. Inspect `stevodefib.py` for the exact current `systemd-run` argument list; **do not start a second PyCab instance through desktop autostart**.

PyCab loads the buttons file with `runpy.run_path()`. The buttons file must add its own directory to `sys.path` before importing the adjacent `stevocab_config` module.

## Install or update StevoDefib

From the PyCab-QT repository root:

```bash
sudo cp stevocab/stevodefib.service /etc/systemd/system/stevodefib.service
sudo systemd-analyze verify /etc/systemd/system/stevodefib.service
sudo systemctl daemon-reload
sudo systemctl enable --now stevodefib.service
```

The service is a **system** unit, even though its process runs as `swise`. PyCab runs in a **user** transient unit. These are distinct systemd managers.

Check the installed unit and service:

```bash
sudo systemctl cat stevodefib.service
sudo systemctl status stevodefib.service
sudo journalctl -b -u stevodefib.service -n 100 --no-pager
```

Follow the supervisor log:

```bash
sudo journalctl -b -u stevodefib.service -f
```

## PyCab transient unit and logs

List active and retained transient units:

```bash
systemctl --user list-units --all 'stevocab-pycab-*'
```

Inspect a specific un*t:

```bash
systemctl --user statu* stevocab-pycab-XXXXXXXX.service
s*stemctl --user show stevocab-pycab*XXXXXXXX.service -p MainPID -p Sta*dardOutput -p StandardError
```

O* this Pi, `journalctl --user -u ..*` has sometimes reported no journa* files even when PyCab output is b*ing recorded. The tested way to re*d PyCab output is to query the **s*stem** journal using the user-unit field:

```bash
sudo journalctl -b _SYSTEMD_USER_UNIT=stevocab-pycab-XXXXXXXX.service -n 100 --no-pager
sudo journalctl -b _SYSTEMD_USER_UNIT=stevocab-pycab-XXXXXXXX.service -f
```

Replace `XXXXXXXX` with the suffix of the running unit. The suffix changes after a new launch.

## Recovery lifecycle

- At startup, StevoDefib waits for the graphical desktop and starts PyCab if needed.
- It can adopt an already-running managed PyCab transient unit after the supervisor restarts.
- Holding the red recovery button triggers a PyCab restart, not a Linux reboot.
- Recovery may terminate a stuck PyCab process forcibly and launch a new transient user unit.
- Stopping StevoDefib intentionally should stop its managed PyCab unit as well. This behavior was bench-tested, including the absence of orphaned PyCab and haptic processes.

**Caution:** SIGKILL prevents graceful application cleanup. Do not treat the red recovery button as a hardware emergency stop for the train layout.

Verification after stopping the supervisor:

```bash
sudo systemctl stop stevodefib.service
pgrep -af 'stevodefib.py|pytrain_ui.qt.pycab|pytrain_ui.qt.haptic_output'
systemctl --user list-units --all 'stevocab-pycab-*'
```

The expected steady state is no matching processes and no running `stevocab-pycab-*` unit. Restart with:

```bash
sudo systemctl start stevodefib.service
```

## Throttle modes and persistent configuration

The tracked `stevocab/stevocab.ini` contains:

```ini
[throttle]
mode = ramp
```

Valid values are `ramp` and `absolute`:

- `ramp`: encoder updates a pending target, displays it in StevoHUD, then sends the PyTrain ramp sequence after the existing idle debounce.
- `absolute`: encoder adjustments send immediate `ABSOLUTE_SPEED` commands; the pending-target ramp HUD is not used for those changes.

`stevocab_config.py` reads and writes the INI file. PyCab reads the mode **once at startup**, not on every encoder movement. A missing or invalid mode defaults to `ramp`.

Use the **Settings** tab in StevoStatus to choose the mode. The selection is saved immediately to `stevocab.ini`, but takes effect only after restarting PyCab with the red recovery button. The Settings panel does not restart PyCab automatically.

Because `stevocab.ini` is tracked in Git, changing the mode will show it as modified in `git status`. Decide deliberately whether to commit a changed default or restore `mode = ramp` before a release.

## Controls and auxiliary panels

- EC11 encoder: throttle; direction button: locomotive direction.
- Thumbsticks and buttons: boost/brake, whistle/bell, couplers, help/status activation, speed stop, and Linux shutdown gesture, as documented in `stevocab_buttons.py` and StevoHelp.
- StevoHelp: full-screen control reference.
- StevoStatus: full-screen system diagnostics with System, Processes, Threads, Logs, and Settings tabs.
- StevoHUD: persistent child process of PyCab for the pending ramp target; it is shown during ramp adjustment and hidden when the ramp is sent.

The red GPIO23 button belongs to StevoDefib, not the PyCab buttons file. Do not instantiate a second GPIO Zero `Button(23)` in `stevocab_buttons.py`.

## Validation and regression checklist

From the `stevocab` directory with the virtual environment active:

```bash
ruff check *.py
python -m py_compile *.py
```

On the Pi, verify:

1. StevoDefib starts PyCab and the splash display completes.
2. Engine selection and direction work.
3. RAMP mode shows the pending HUD and sends the expected ramp.
4. ABSOLUTE mode sends discrete speed commands, then restore RAMP.
5. Whistle, bell, boost/brake, couplers, and speed stop work.
6. Help and Status panels open and close correctly; Settings persists the selected mode.
7. Red-button recovery restarts PyCab.
8. Stopping and restarting StevoDefib leaves no orphaned PyCab transient unit.
9. PyCab and StevoDefib logs are available through the commands above.

## Notes for future deployment

This document records the tested `stevopi4` arrangement, not a portable installer. Paths, user IDs, display variables, network base address, GPIO ownership, and systemd user-manager availability must be adapted on a different host. Compare the installed service with the checked-in service and confirm the current implementation before changing production behavior.
