# StevoCab 1.0 Installation and Recovery Notes

> Working deployment notes for **stevopi4**, based on successful bench and cold-boot tests. This is not an automated installer. Paths and GUI-session settings are specific to this host and must be reviewed for another machine.

## 1. Architecture and startup ownership

- **Host:** `stevopi4`, Raspberry Pi 4; **user:** `swise`.
- **Desktop:** LightDM/labwc, Wayland socket `/run/user/1000/wayland-0`; PyCab uses `DISPLAY=:0`.
- **GUI:** PyCab-Qt, invoked through `/home/swise/launch_pycab.bash`.
- **Controls:** `stevocab/stevocab_buttons.py`, passed with PyCab's `-buttons_file` argument.
- **Supervisor:** `stevodefib.service` (a **system** unit running as `swise`), executing `stevodefib.py`.
- **Splash:** `stevosplash.py`, a separate PySide6 fullscreen application displaying `splash.png` and receiving status updates over stdin.
- **Recovery input:** red button, BCM GPIO23, physical pin 16, active low with internal pull-up; hold 3 seconds.

**StevoDefib is the sole owner of PyCab startup and recovery.** PyCab's former desktop autostart is disabled. StevoDefib starts at boot, waits up to 60 seconds for labwc to respond, checks for an existing PyCab process, starts PyCab if absent, and arms GPIO23. If the desktop is unavailable, it logs an error, skips initial launch, and still arms the recovery button.

```text
systemd (system manager)
  └── stevodefib.service
        ├── wait for desktop (wlrctl; max 60s)
        ├── check for duplicate PyCab
        ├── launch StevoSplash (Qt, fullscreen)
        ├── systemd-run --user → unique transient PyCab unit
        ├── watch PyCab journal → status updates → StevoSplash stdin
        ├── detect PyCab window (wlrctl) → close splash
        └── monitor GPIO23 for recovery
```

A recovery hold terminates PyCab, displays StevoSplash, relaunches PyCab, and dismisses the splash when its window appears. If PyCab is absent, the button attempts a launch. Multiple detected PyCab processes are treated as an error rather than arbitrarily selecting one. StevoDefib stays alive if PyCab startup fails.

**Safety distinction:** The GUI ALL STOP and GPIO23 recovery control are not an independent hardware emergency stop. GPIO23 is assigned to application recovery, not locomotive HALT.

## 2. Repository and Python environment

Tested paths:

```text
/home/swise/Railroad/src/PyCab-QT/
  stevocab/
    stevocab_buttons.py
    stevodefib.py
    stevosplash.py
    splash.png
    stevodefib.service
    requirements.txt
    INSTALL.md
/home/swise/Railroad/venvs/pycab/
/home/swise/launch_pycab.bash
/home/swise/.config/autostart/pycab.desktop
/etc/systemd/system/stevodefib.service
```

```bash
source /home/swise/Railroad/venvs/pycab/bin/activate
cd /home/swise/Railroad/src/PyCab-QT
```

The tested environment uses Python 3.13.5 and PySide6 6.12.1. PyCab-Qt and PyTrain were installed separately before these notes. Follow the upstream PyCab-Qt installation instructions on a new machine; the StevoCab requirements file does **not** install the GUI.

### Python dependencies

`stevocab/requirements.txt`:

```text
gpiozero
lgpio
gpiod
adafruit-blinka
adafruit-circuitpython-ads1x15
```

```bash
python -m pip install -r stevocab/requirements.txt
python -m pip show gpiozero gpiod lgpio PySide6
```

All three GPIO packages were confirmed installed; this does not establish which GPIO Zero pin factory was selected at runtime. PySide6 is required for StevoSplash and is currently supplied by the PyCab environment.

The ADS1115 uses I2C; enable I2C and verify wiring. Transient `TimeoutError: [Errno 110]` errors have occurred. StevoCab's control loop catches I2C `OSError`, logs the failure, clears boost/brake activity, and retries.

### Host utilities

Install `wlrctl` for desktop readiness and window detection:

```bash
sudo apt install wlrctl
```

The host also needs systemd (`systemctl`, `systemd-run`, `journalctl`) and a working LightDM/labwc graphical session. **`swayimg` is no longer required:** StevoSplash replaced it.

## 3. PyCab launcher and desktop autostart

`/home/swise/launch_pycab.bash` remains the PyCab launcher, with no StevoDefib startup command and no old `swayimg` splash logic. The tested PyCab invocation is:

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

The launcher sets `DISPLAY=:0` if neither display variable is set, changes into the virtual environment directory, and uses `exec` to run Python. It has also been launched successfully over SSH.

**Disable the old desktop autostart** in `~/.config/autostart/pycab.desktop` by adding `Hidden=true`:

```ini
[Desktop Entry]
Type=Application
Name=PyCab
Exec=/bin/bash -c '/home/swise/launch_pycab.bash >> /home/swise/pycab.log 2>&1'
StartupNotify=false
Terminal=false
Hidden=true
```

Do not enable another PyCab autostart entry. `launch_pycab.bash` remains available for manual troubleshooting, but normal boot launch belongs to StevoDefib.

## 4. PyCab selection and controls

The old Tk `EngineGui` is no longer created by StevoCab. The buttons file uses:

```python
from pytrain_ui import cab_selection

selection = cab_selection.current
pytrain_state = selection.state
```

Use `cab_selection.subscribe(callback)` for selection changes. The selection snapshot carries scope and TMCC ID; `.state` resolves the live PyTrain component state. Restrict throttle controls to `CommandScope.ENGINE`; do not perform long-running work in callbacks on the Qt GUI thread.

StevoCab retains a pending throttle target for its 150 ms encoder debounce, resynchronizing from PyTrain `target_speed` when no adjustment is pending. Grade crossing uses `GRADE_CROSSING_SEQ`; a held quilling-horn level is retransmitted approximately every 500 ms.

## 5. Install and enable StevoDefib

The checked-in unit is `stevocab/stevodefib.service`. Review it against the live host configuration before installing:

```bash
sudo cp stevocab/stevodefib.service /etc/systemd/system/stevodefib.service
sudo systemd-analyze verify /etc/systemd/system/stevodefib.service
sudo systemctl daemon-reload
sudo systemctl enable --now stevodefib.service
```

Tested unit configuration (verify against the checked-in copy):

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

The unit is a **system service**, not a user service:

```bash
systemctl is-enabled stevodefib.service
systemctl status stevodefib.service
journalctl -u stevodefib.service -n 50 -f
journalctl -b -u stevodefib.service --no-pager
```

### Desktop readiness

StevoDefib probes labwc using `wlrctl output list` with `XDG_RUNTIME_DIR=/run/user/1000` and `WAYLAND_DISPLAY=wayland-0`. It waits up to 60 seconds, checking approximately once per second. Cold-boot testing observed desktop readiness about four to five seconds after the service began. This is a compositor-readiness check, not a guarantee that every desktop component is initialized.

If the desktop check times out, StevoDefib logs the failure and still arms GPIO23; it does not terminate itself or start a blind retry loop.

## 6. StevoSplash startup display

`stevosplash.py` is a standalone PySide6 fullscreen portrait window. It loads `splash.png` relative to the script, maintains image proportions against a black background, and overlays a status label. The tested status styling is **`#23D145`**, **20px**, positioned above the artwork's red border.

StevoDefib launches StevoSplash as a separate process with `stdin=subprocess.PIPE`. The splash receives one UTF-8 status line at a time. Its default message is `Initializing PyCab...`. StevoDefib watches the current PyCab transient unit's journal and sends **inferred next-step labels**, not percentages or claims of completed work:

| PyCab journal trigger | StevoSplash message |
|---|---|
| `Listening for client requests` | `Connecting to Lionel Base...` |
| `Registering listeners` | `Loading locomotive roster...` |
| `Initial state loaded from Lionel Base` | `Initializing StevoCab...` |
| `PyTrain Service registered successfully` | `Preparing PyCab display...` |

Each status includes elapsed seconds since the PyCab launch request. The displayed elapsed time is measured when StevoDefib processes the journal entry, not necessarily when PyCab originally emitted it. There is no artificial one-second pause between messages.

A separate watcher detects the **exact** PyCab window title:

```text
PyTrain — Engine Controls — PyCab
```

When that window appears, StevoDefib terminates StevoSplash and closes its stdin pipe. The splash also has a 180-second window-detection timeout. A window appearing does not prove all Base3 resources are initialized, but this behavior has been tested during recovery and cold boot.

Standalone StevoSplash test (from the activated environment):

```bash
cd /home/swise/Railroad/src/PyCab-QT/stevocab
DISPLAY=:0 python stevosplash.py
```

Type a line in the SSH terminal and press Enter to update the status; Ctrl+C exits. **Do not start a second splash while the normal boot/recovery splash is active.**

## 7. GPIO ownership and recovery

StevoDefib must exclusively own GPIO23. The StevoCab buttons file has both the original `halt_btn = Button(23, ...)` creation and `halt_btn.when_pressed = halt` assignment disabled. Removing only the callback is insufficient.

Recovery behavior:

1. Short red-button press: no recovery.
2. Continuous three-second hold: `StevoDefib: CLEAR! Recovery requested`.
3. Locate PyCab by exact `-m pytrain_ui.qt.pycab` arguments and current-user ownership; exclude the launcher and haptic helper.
4. Obtain a pidfd, revalidate the target, send SIGTERM, wait three seconds, then SIGKILL if needed.
5. Relaunch PyCab in its own transient **user** systemd unit, showing StevoSplash during startup.
6. If no PyCab process is found, attempt a launch; if multiple are found, log an error rather than selecting arbitrarily.

**SIGKILL prevents normal cleanup.** Use recovery when needed, not as a normal GUI shutdown mechanism. The process-identification/revalidation path should not be described as formally race-free merely because the final signal uses pidfd.

### Why PyCab uses separate transient units

`subprocess.Popen(start_new_session=True)` created a new Unix session, **not** a new systemd cgroup. In an early test, killing StevoDefib caused systemd to clean up PyCab processes in the same cgroup.

StevoDefib now invokes `systemd-run --user` with:

- `--collect` to clean up completed transient units;
- `--property=Type=exec`;
- display/runtime environment (`DISPLAY=:0`, `XDG_RUNTIME_DIR=/run/user/1000`);
- a unique name per launch, e.g. `stevocab-pycab-a78f72b0.service`.

A fixed unit name failed on repeated recovery because the previous failed unit remained loaded. Unique names avoided this collision. Transient definitions live under `/run/user/1000/systemd/transient/` and do not persist across reboots; journal history is separate.

```bash
systemctl status stevodefib.service
systemctl --user list-units --all 'stevocab-pycab*'
pgrep -fla pycab
```

`systemctl --user status stevodefib.service` is the wrong manager and may report “not found” even while the system service is running.

## 8. Validation, logs, and troubleshooting

Syntax and lint checks:

```bash
python -m py_compile stevocab/stevodefib.py stevocab/stevosplash.py stevocab/stevocab_buttons.py
ruff check stevocab/stevodefib.py stevocab/stevosplash.py stevocab/stevocab_buttons.py
ruff format --check stevocab/stevodefib.py stevocab/stevosplash.py stevocab/stevocab_buttons.py
```

StevoDefib system journal:

```bash
journalctl -u stevodefib.service -n 50 -f
```

List current PyCab transient units, then substitute the actual name:

```bash
systemctl --user list-units 'stevocab-pycab*'
journalctl --user-unit=stevocab-pycab-a78f72b0.service -n 50 --no-pager
```

The user-unit journal query worked without sudo on `stevopi4`. For a broad PyCab launcher log stream:

```bash
sudo journalctl -f -t launch_pycab.bash
```

**Verified on `stevopi4`:**

- StevoDefib enabled at boot and desktop readiness detected after reboot.
- Existing PyCab detected on StevoDefib restart; no duplicate launched.
- Desktop autostart disabled; StevoDefib alone successfully launched PyCab at cold boot.
- GPIO23 hold detected; SIGTERM timeout and SIGKILL escalation worked in observed tests.
- Repeated recovery worked with unique transient unit names and `--collect`.
- StevoSplash displayed fullscreen during recovery and cold boot, received live journal-derived status, and closed when the PyCab window appeared.
- The journal watcher initially required UTF-8 encoding when writing to the binary stdin pipe; that fix was tested.

After deployment, verify one PyCab main process is running, then test two recovery holds, allowing the relatively slow Base3 synchronization to finish between tests. Do not confuse PyCab's helper processes with duplicate GUI instances.

## 9. Developer utilities

`ruff` is a Python lint/format tool. `glow` renders Markdown over SSH; `cloc` counts source, comments, and blank lines. These are not runtime Python dependencies.

```bash
python -m pip install ruff
sudo apt install cloc
# Install glow using a package available for the target OS.
glow stevocab/INSTALL.md
cloc stevocab/
```

Check whether the target package repositories provide `glow` before assuming `apt install glow` is available.

## 10. Open deployment work

- Create an installer for the service unit, Python dependencies, desktop autostart setting, and host utilities.
- Document or automate GPIO/I2C enablement and permission checks.
- Record the selected GPIO Zero pin factory and pin/library version constraints.
- Test the **desktop-unavailable timeout path** and subsequent manual recovery (cold-boot readiness has already passed).
- Consider a separate independent physical HALT input rather than using GPIO23 exclusively for recovery.
- For StevoCab 2.0, evaluate SBC GPIO/I2C compatibility, Qt display support, power, and shutdown hardware separately.

## References to fill in

The original draft contained placeholder reference titles without valid URLs. Add verified upstream links when available: PyCab-Qt repository and launcher setup; GPIO Zero; Adafruit ADS1x15 and Blinka; Qt for Python; `systemd-run` and `journalctl` manuals.
