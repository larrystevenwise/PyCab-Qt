# StevoCab 1.0 Installation and Recovery Notes

> Working deployment notes for `stevopi4`, assembled from successful bench tests. This is not yet an automated installer. Verify paths, dependencies, and GUI-session settings before deploying to another machine.

## Current architecture

- **Host:** `stevopi4`, Raspberry Pi 4 running the StevoCab 1.0 console.
- **User:** `swise`.
- **GUI:** PyCab-Qt, launched from `/home/swise/launch_pycab.bash` in the existing LightDM/labwc desktop session.
- **Physical controls:** `stevocab/stevocab_buttons.py`, loaded using PyCab-Qt's `-buttons_file` argument.
- **Recovery:** `stevocab/stevodefib.py`, supervised by the system service `stevodefib.service`.
- **Recovery input:** red button, BCM GPIO23 (physical header pin 16), active low with internal pull-up. Hold for 3 seconds.
- **Recovery action:** identify the PyCab process, send SIGTERM using a Linux pidfd, escalate to SIGKILL after 3 seconds if necessary, then relaunch PyCab in a *separate* transient **user** systemd unit.

The GUI's ALL STOP control remains available, but it is not a substitute for an independent hardware emergency stop if the GUI hangs. During StevoDefib testing, the physical red HALT button is assigned to recovery rather than locomotive HALT.

## Repository and Python environment

The tested paths are:

```text
/home/swise/Railroad/src/PyCab-QT/
  stevocab/
    stevocab_buttons.py
    stevodefib.py
    stevodefib.service
    requirements.txt
/home/swise/Railroad/venvs/pycab/
/home/swise/launch_pycab.bash
```

Activate the existing environment:

```bash
source /home/swise/Railroad/venvs/pycab/bin/activate
cd /home/swise/Railroad/src/PyCab-QT
```

The tested environment uses Python 3.13.5. PyCab-Qt and PyTrain were already installed and working before these notes were written. For a new machine, follow Dave's PyCab-Qt installation instructions first; do not assume `requirements.txt` installs the GUI itself.

## Python hardware dependencies

Keep `stevocab/requirements.txt` under version control:

```text
gpiozero
lgpio
gpiod
adafruit-blinka
adafruit-circuitpython-ads1x15
```

Install into the activated PyCab environment:

```bash
python -m pip install -r stevocab/requirements.txt
```

Check the GPIO packages:

```bash
python -m pip show gpiozero gpiod lgpio
```

All three were confirmed installed on `stevopi4`. That does not alone establish which pin factory GPIO Zero chose at runtime. The Adafruit packages provide the `board`, `busio`, and ADS1115 Python interfaces used by StevoCab.

The ADS1115 uses I2C. Ensure I2C is enabled on the host and the ADC is correctly wired; transient `TimeoutError: [Errno 110]` failures have occurred. The control polling loop now catches I2C `OSError`, logs the failure, and clears boost/brake activity before retrying.

## PyCab-Qt startup

Dave's `make_pycab` generated `/home/swise/launch_pycab.bash`, which launches:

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

The launcher sets `DISPLAY=:0` when neither `DISPLAY` nor `WAYLAND_DISPLAY` is already set, changes into `/home/swise/Railroad/venvs/pycab`, and uses `exec` to run Python. It was successfully invoked over SSH and displayed on the Pi touchscreen.

For a manual launch:

```bash
/home/swise/launch_pycab.bash
```

The existing desktop autostart arrangement starts PyCab at login. Do **not** add a second permanent GUI autostart mechanism without disabling the original, or duplicate PyCab instances may result.

### Selection API

The old Tk `EngineGui` is no longer created by StevoCab. The buttons file uses:

```python
from pytrain_ui import cab_selection

selection = cab_selection.current
pytrain_state = selection.state
```

Subscribe to selection changes with `cab_selection.subscribe(callback)`. The selection snapshot contains scope and TMCC ID; `.state` resolves the corresponding live PyTrain component state. Restrict throttle controls to `CommandScope.ENGINE` and avoid long-running work in selection callbacks (they run on the Qt GUI thread).

StevoCab retains its local *pending throttle target* for the 150 ms encoder debounce. Before a new adjustment, it synchronizes from PyTrain's `target_speed` if no adjustment is pending. This prevents a stale target after GUI ALL STOP. Grade crossing uses PyTrain's `GRADE_CROSSING_SEQ`, and a held quilling-horn level is retransmitted approximately every 500 ms.

## StevoDefib installation

The systemd unit is stored in Git as `stevocab/stevodefib.service` and installed in `/etc/systemd/system/`:

```bash
sudo cp stevocab/stevodefib.service /etc/systemd/system/stevodefib.service
sudo systemd-analyze verify /etc/systemd/system/stevodefib.service
sudo systemctl daemon-reload
sudo systemctl enable --now stevodefib.service
```

The tested service configuration is equivalent to:

```ini
[Unit]
Description=StevoDefib - StevoCab Recovery Monitor
After=multi-user.target

[Service]
Type=exec
User=swise
Group=swise
WorkingDirectory=/home/swise/Railroad/src/PyCab-QT
ExecStart=/home/swise/Railroad/venvs/pycab/bin/python /home/swise/Railroad/src/PyCab-QT/stevocab/stevodefib.py
Restart=on-failure
RestartSec=3
Environment=DISPLAY=:0
Environment=XDG_RUNTIME_DIR=/run/user/1000
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
```

Review the checked-in unit against the live one before copying it. `stevodefib.service` is a **system** unit, even though it runs as `swise`.

Check boot enablement and service status:

```bash
systemctl is-enabled stevodefib.service
systemctl status stevodefib.service
```

Follow its logs (systemd equivalent of `tail -f`):

```bash
journalctl -u stevodefib.service -n 50 -f
```

## GPIO ownership and recovery operation

StevoDefib must exclusively own GPIO23. The StevoCab buttons file has its original `halt_btn = Button(23, ...)` creation **and** `halt_btn.when_pressed = halt` assignment disabled for this configuration. Removing only the callback assignment is not sufficient.

With StevoDefib running:

1. A short red-button press should not trigger recovery.
2. A continuous three-second hold logs `StevoDefib: CLEAR! Recovery requested`.
3. StevoDefib finds the PyCab process by its exact Python module arguments (`-m pytrain_ui.qt.pycab`) and current-user ownership, excluding the launcher and haptic helper.
4. It obtains a pidfd, revalidates the target, sends SIGTERM, waits three seconds, and escalates to SIGKILL if needed.
5. After termination it invokes `systemd-run --user` to relaunch `/home/swise/launch_pycab.bash` in an independent transient user service.

**Important:** SIGKILL is a last-resort process termination and prevents normal application cleanup. Do not use the recovery button when PyCab has unsaved changes unless recovery is necessary. This mechanism restarts the application, not Linux.

### Why transient units use unique names

Launching PyCab directly from StevoDefib with `subprocess.Popen(start_new_session=True)` created a new Unix session **but not a new systemd cgroup**. When StevoDefib was killed, systemd also killed the PyCab processes that remained in its cgroup.

The replacement uses `systemd-run --user`, with:

- `--collect` for removal of completed transient units, including failed ones;
- `--property=Type=exec`;
- `--setenv=DISPLAY=:0` and `--setenv=XDG_RUNTIME_DIR=/run/user/1000`;
- a **unique** unit name per launch (for example, `stevocab-pycab-<random>.service`).

A fixed `--unit=stevocab-pycab` failed on repeated recovery because the previous transient unit was still loaded with `Result: signal`. Unique names resolved the collision in repeated tests. Transient units live under `/run/user/1000/systemd/transient/` and do not persist across reboots; journal history may persist separately.

The PyCab transient unit is managed by the **user** systemd manager, while StevoDefib is managed by the **system** manager:

```bash
systemctl status stevodefib.service
systemctl --user list-units --all 'stevocab-pycab*'
pgrep -fla pycab
```

Do not mistake `systemctl --user status stevodefib.service` returning “not found” for a missing system service.

## Validation and troubleshooting

Check Python syntax and Ruff diagnostics:

```bash
python -m py_compile stevocab/stevodefib.py stevocab/stevocab_buttons.py
ruff check stevocab/stevodefib.py stevocab/stevocab_buttons.py
ruff format --check stevocab/stevodefib.py stevocab/stevocab_buttons.py
```

The following tests were completed on `stevopi4`:

- Three-second GPIO23 hold detected independently of PyCab.
- Exact PyCab process discovery worked; the haptic helper and shell launcher were excluded.
- SIGTERM did not stop PyCab within three seconds in the observed test; SIGKILL did.
- PyCab was successfully relaunched from StevoDefib.
- A fixed transient unit name caused the second relaunch to fail; using unique names with `--collect` made repeated recovery work.
- systemd restarted StevoDefib after a deliberate SIGKILL. An earlier test was delayed because PyCab had inherited StevoDefib's cgroup; separating their units addressed the underlying ownership problem.

Suggested final checks after deployment:

```bash
systemctl status stevodefib.service
journalctl -u stevodefib.service -n 50 --no-pager
pgrep -fla pycab
```

Then test two consecutive red-button recovery holds, waiting for PyCab to finish its relatively slow Base3 resource/state synchronization between tests. Verify only one PyCab main process is running after each recovery.

## Developer and terminal tools

`ruff` is used for Python linting and formatting. `glow` renders Markdown nicely in SSH terminals; `cloc` counts code, comments, and blank lines. These are development/system utilities, not runtime Python dependencies.

```bash
python -m pip install ruff
sudo apt install cloc
# Install glow using an available package for the target OS, if provided.

glow stevocab/INSTALL.md
cloc stevocab/
```

Check availability of `glow` in the configured package repositories before assuming `apt install glow` is supported.

## Open deployment work

- Create a scripted installer to install the service unit and verify Python dependencies.
- Document or automate the host's GPIO/I2C enablement and permission checks.
- Confirm the selected GPIO Zero pin factory and record version constraints for reproducible rebuilds.
- Validate StevoDefib's graphical-session readiness after cold boot and when the desktop is not available.
- Consider making the recovery button a dedicated input again, preserving an independent physical HALT function.
- For StevoCab 2.0, separately evaluate SBC GPIO/I2C compatibility, Qt display support, power consumption, and shutdown hardware.

## References

- [PyCab-Qt repository](https://github.com/cdswindell/PyCab-Qt)
- [PyCab launcher setup](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/MAKE_PYCAB.md)
- [GPIO Zero installation](https://gpiozero.readthedocs.io/en/stable/installing.html)
- [Adafruit ADS1x15 driver](https://github.com/adafruit/Adafruit_CircuitPython_ADS1x15)
- [Adafruit Blinka](https://github.com/adafruit/Adafruit_Blinka)
- [systemd-run manual](https://www.man7.org/linux/man-pages/man1/systemd-run.1.html)

