# StevoCab

**StevoCab 1.0: Handheld hardware controller for Lionel Legacy locomotives**

> Project status: Working prototype in alpha testing.

StevoCab is a custom handheld controller that combines physical controls with the PyTrain and PyCab-Qt software ecosystem.

The goal is to provide CAB-2-style operation using dedicated hardware controls while retaining PyCab's touchscreen interface, locomotive selection, and PyTrain's command-processing capabilities.

StevoCab is a hobby project under active development. It is not a finished commercial product.

## Features

- Physical rotary throttle and direction control
- Selectable RAMP and ABSOLUTE throttle modes
- Momentum-aware speed ramping through PyTrain
- Persistent throttle-target HUD
- Analog thumbstick controls
- Legacy quilling whistle and bell control
- Front and rear coupler operation
- Boost and brake commands
- Grade-crossing whistle sequence
- Per-engine local control state
- Full-screen hardware-control reference (StevoHelp)
- Full-screen system diagnostics (StevoStatus)
- Persistent configuration and Settings interface
- Hardware-triggered PyCab recovery (StevoDefib)
- systemd-managed PyCab startup and shutdown

## Hardware

The current StevoCab 1.0 prototype uses:

- Raspberry Pi 4 with 2 GB RAM
- Waveshare 4.3-inch capacitive touchscreen
- EC11 rotary encoder
- Dedicated direction button
- Two analog thumbsticks with pushbuttons
- ADS1115 analog-to-digital converter
- Dedicated red recovery button
- Green Linux power button
- External USB-C power bank
- Custom 3D-printed enclosure and internal control chassis

The enclosure and internal hardware supports were designed in Tinkercad.

The prototype includes a removable wiring harness to facilitate maintenance and experimentation.

## Software Architecture

StevoCab builds on:

- Python 3
- PyTrain
- PyCab-Qt
- PySide6 / Qt
- GPIO Zero
- Adafruit ADS1115 libraries
- Linux systemd
- Raspberry Pi OS graphical desktop environment

PyCab-Qt provides the locomotive-selection interface.

StevoCab supplies physical input through:

`stevocab_buttons.py`

The buttons module uses PyCab-Qt's selection API to determine the currently selected locomotive and its associated PyTrain state.

StevoCab delegates locomotive command processing, momentum handling, and command sequences to PyTrain wherever possible.

### Main Components

| Component | Purpose |
|-----------|---------|
| `stevocab_buttons.py` | Physical controls and locomotive commands |
| `stevocab_config.py` | Persistent configuration management |
| `stevocab.ini` | User-selectable configuration |
| `stevodefib.py` | PyCab recovery and lifecycle management |
| `stevodefib.service` | systemd supervisor service |
| `stevosplash.py` | Startup progress display |
| `stevohud.py` | Pending throttle-target display |
| `stevohelp.py` | Hardware-control reference |
| `stevostatus.py` | System diagnostics and Settings |
| `INSTALL.md` | Installation and recovery documentation |
| `TESTING.md` | Testing procedures |

## Hardware Controls

### EC11 Rotary Encoder

**Clockwise rotation**

Increases the selected locomotive's target speed.

**Counterclockwise rotation**

Decreases the selected locomotive's target speed.

The command behavior depends on the configured throttle mode.

### Direction Button

Pressing the direction button:

1. Commands the selected locomotive to speed zero.
2. Toggles between forward and reverse.

### Left Thumbstick

| Action | Function |
|--------|----------|
| Up | BOOST |
| Down | BRAKE |
| Left | StevoHelp |
| Right | StevoStatus |
| Pushbutton | Stop selected locomotive |

BOOST and BRAKE commands repeat while their respective controls remain engaged.

#### StevoHelp

Moving the left thumbstick left displays the hardware-control reference.

The Help display is active while the control is held and closes when released.

#### StevoStatus

Moving the left thumbstick right toggles the diagnostic display.

One activation opens StevoStatus; another closes it.

### Right Thumbstick

| Action | Function |
|--------|----------|
| Up | Bell |
| Down | Quilling whistle |
| Left | Rear coupler |
| Right | Front coupler |
| Pushbutton | Grade-crossing whistle sequence |

The quilling whistle provides proportional Legacy horn control.

Bell operation supports short and sustained activation.

The grade-crossing sequence is provided by PyTrain.

### Linux Shutdown

Press and hold both thumbstick pushbuttons for approximately one second.

This initiates a Linux shutdown.

### Red Recovery Button

The red button is managed independently by StevoDefib.

Hold it for approximately three seconds to restart PyCab.

**Important:** This button is not a locomotive HALT command or a substitute for an independent hardware emergency stop.

## Throttle Modes

StevoCab supports two selectable throttle behaviors.

### RAMP Mode

RAMP is the default mode.

Rotating the encoder adjusts a pending target speed.

StevoHUD displays that target while the encoder is being operated.

After the throttle-input debounce interval, StevoCab sends a PyTrain ramp sequence.

PyTrain manages the locomotive's speed transition.

### ABSOLUTE Mode

ABSOLUTE mode sends discrete `ABSOLUTE_SPEED` commands as the encoder is rotated.

This mode is useful for experimenting with and comparing throttle response.

### Selecting a Mode

Open StevoStatus and select the **Settings** tab.

Choose:

- RAMP
- ABSOLUTE

The selection is saved immediately.

**Restart PyCab using the red recovery button to activate the new mode.**

Configuration is stored in the repository-local file:

`stevocab.ini`

Example:

```ini
[throttle]
mode = ramp
```

The configuration is read once when PyCab starts.

Missing or invalid throttle-mode settings default to RAMP.

## StevoHUD

StevoHUD is a lightweight Qt display used to show the pending throttle target.

The HUD process remains running while PyCab is active, avoiding the startup delay associated with launching a new display process for every throttle adjustment.

In RAMP mode:

1. Rotate the encoder.
2. StevoHUD displays the pending target speed.
3. The target updates as the encoder turns.
4. When the ramp command is sent, the HUD is hidden.

StevoHUD is a child process of PyCab, not a separate systemd service.

## StevoHelp

StevoHelp provides a full-screen reference describing the hardware controls and their assigned functions.

Its descriptions are maintained in Python rather than embedded in a large static help image.

This allows control descriptions to be updated as the software evolves.

## StevoStatus

StevoStatus provides a full-screen diagnostic interface.

Its tabs include:

- **System:** CPU, memory, temperature, uptime, and service status
- **Processes:** Process information and resource usage
- **Threads:** Thread-level diagnostics
- **Logs:** Diagnostic log output
- **Settings:** Persistent StevoCab configuration

The Settings tab currently supports throttle-mode selection.

Additional configurable controls may be considered in future versions.

## StevoDefib

StevoDefib is StevoCab's independent PyCab recovery supervisor.

It runs as a Linux systemd system service.

Its responsibilities include:

- Waiting for the graphical desktop
- Launching PyCab when necessary
- Monitoring the red recovery button
- Restarting an unresponsive PyCab instance
- Adopting an existing managed PyCab instance after supervisor restart
- Managing PyCab shutdown

### PyCab Process Management

PyCab runs in a transient systemd user service.

Unit names have the form:

```text
stevocab-pycab-XXXXXXXX.service
```

StevoDefib launches PyCab directly through `systemd-run --user`.

The previous `launch_pycab.bash` wrapper is no longer required by StevoDefib.

Using a separate transient user service prevents PyCab from being tied to StevoDefib's system-service process group.

StevoDefib can also locate and adopt an existing managed PyCab unit after the supervisor restarts.

### Recovery Operation

Holding the red recovery button requests a PyCab restart.

StevoDefib attempts to terminate the existing PyCab process and can escalate to SIGKILL if necessary.

It then launches a new PyCab instance.

Stopping StevoDefib intentionally also stops its managed PyCab unit.

This lifecycle has been tested on the Raspberry Pi prototype.

## Installation

See [INSTALL.md](INSTALL.md) for:

- Python environment setup
- Hardware dependencies
- systemd service installation
- PyCab startup configuration
- Recovery procedures
- Logging commands
- Configuration details
- Validation procedures

The installation instructions describe the tested `stevopi4` environment.

They are not an automated installer.

## Testing

See [TESTING.md](TESTING.md) for testing information.

Important areas include:

- Throttle and direction
- RAMP and ABSOLUTE modes
- Thumbstick controls
- Engine selection
- StevoHUD
- StevoHelp
- StevoStatus
- StevoDefib recovery
- systemd lifecycle management
- Shutdown and restart behavior

## Development Status

StevoCab 1.0 is an operational prototype undergoing alpha testing.

The hardware controls, PyCab integration, diagnostic utilities, and recovery system have been implemented and tested incrementally.

Current developmentphasize:

1. Reliability
2. Regression testing
3. Documentation
4. Simplification
5. Controlled experimentation

StevoCab is intentionally designed to reuse PyTrain functionality rather than duplicate its locomotive-control logic.

### Future Possibilities

Potential future enhancements include:

- Configurable hardware-control assignments
- Additional diagnostic settings
- Improvements to throttle-ramp behavior
- Expanded status and help functions
- Hardware and enclosure refinements

A possible StevoCab 2.0 design is being explored separately.

These ideas are not commitments for StevoCab 1.0.

## Acknowledgments

StevoCab builds on the PyTrain and PyCab-Qt projects developed by Dave Swindell.

Thanks to Dave for his work on PyTrain, PyCab, and the underlying Lionel command interfaces, as well as his guidance on integration.

## Project Philosophy

Keep it simple.

Build incrementally.

Test on real hardware.

Reuse existing functionality.

Commit working changes.

And above all, enjoy running trains.

**StevoCab: Physical controls for the digital railroad.**
