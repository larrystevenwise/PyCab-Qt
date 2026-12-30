<!--
PyCab-Qt: Qt cab and layout controls for Lionel TMCC and Legacy trains.

Copyright (c) 2024-2026 Dave Swindell <pytraininfo.gmail.com>

SPDX-FileCopyrightText: 2024-2026 Dave Swindell <pytraininfo.gmail.com>
SPDX-License-Identifier: LGPL-3.0-only
-->

# PyCab-Qt:<br>A Touchscreen Throttle and Control Panel for Your Layout

PyCab-Qt puts train operation and layout controls on a Raspberry Pi touchscreen.
It uses PyTrain to communicate with your **Lionel Base 3** and supported
**Lionel Layout Control System (LCS) modules**. With Python installed, these
programs also run on Macs and Windows PCs, including desktops, laptops, and
Windows tablets, for layout control and monitoring.

For Mac and Windows installation, see [Other computers](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/INSTALLATION.md#other-computers).

## Contents

- [Choose a program](#choose-a-program)
- [Get running on a Raspberry Pi](#get-running-on-a-raspberry-pi)
- [Optional voice commands](#optional-voice-commands)
- [Documentation](#documentation)
- [For contributors](#for-contributors)
- [Glossary](#glossary)
- [Index](#index)

The PyCab-Qt suite includes (click on an image to enlarge):

### PyCab

Operate engines, trains, switches, accessories, and routes from one screen.

| Engine Controls | Engine Roster | Operating Accessory |
| --- | --- | --- |
| <a href="https://github.com/cdswindell/PyCab-Qt/blob/master/doc/screenshots/pycab-engine-controls.md"><img src="https://raw.githubusercontent.com/cdswindell/PyCab-Qt/master/doc/images/pycab-controls.png" alt="PyCab engine controls with locomotive image, horn and bell keys, direction controls, and speed slider" width="240"></a> | <a href="https://github.com/cdswindell/PyCab-Qt/blob/master/doc/screenshots/pycab-engine-roster.md"><img src="https://raw.githubusercontent.com/cdswindell/PyCab-Qt/master/doc/images/pycab-roster.png" alt="PyCab Engine roster with named locomotives, TMCC IDs, search, and sorting controls" width="240"></a> | <a href="https://github.com/cdswindell/PyCab-Qt/blob/master/doc/screenshots/pycab-operating-accessory.md"><img src="https://raw.githubusercontent.com/cdswindell/PyCab-Qt/master/doc/images/pycab-accessory-screenshot.png" alt="PyCab milk-loader operating accessory with artwork and Power, Conveyor, and Eject controls" width="240"></a> |

After installation and setup, follow the [PyCab operating guide](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/PYCAB.md)
for step-by-step instructions.

### PyControls

See real-time layout status and operate track-power, switch, and route controls quickly.

| Track Power | Switches | Routes |
| --- | --- | --- |
| <a href="https://github.com/cdswindell/PyCab-Qt/blob/master/doc/screenshots/pycontrols-track-power.md"><img src="https://raw.githubusercontent.com/cdswindell/PyCab-Qt/master/doc/images/pycontrols-screenshot.png" alt="PyControls Track Power panel at 800 by 480 with ten power-district tiles" width="240"></a> | <a href="https://github.com/cdswindell/PyCab-Qt/blob/master/doc/screenshots/pycontrols-switches.md"><img src="https://raw.githubusercontent.com/cdswindell/PyCab-Qt/master/doc/images/pycontrols-switches-screenshot.png" alt="PyControls Switches panel with turnout names, state colors, sorting, and filters" width="240"></a> | <a href="https://github.com/cdswindell/PyCab-Qt/blob/master/doc/screenshots/pycontrols-routes.md"><img src="https://raw.githubusercontent.com/cdswindell/PyCab-Qt/master/doc/images/pycontrols-routes-screenshot.png" alt="PyControls Routes panel with named route tiles, state colors, sorting, and filters" width="240"></a> |

After installation and setup, follow the [PyControls operating guide](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/PYCONTROLS.md)
for step-by-step instructions.

### PyLCS

View and configure supported Lionel LCS modules on your layout.

| Lionel LCS SensorTrack | Lionel LCS ASC2 |
| --- | --- |
| <a href="https://github.com/cdswindell/PyCab-Qt/blob/master/doc/screenshots/pylcs-sensortrack.md"><img src="https://raw.githubusercontent.com/cdswindell/PyCab-Qt/master/doc/images/pylcs-sensor-screenshot.png" alt="Lionel LCS SensorTrack configuration at TMCC ID 50 with Begin Run and End Run selected" width="240"></a> | <a href="https://github.com/cdswindell/PyCab-Qt/blob/master/doc/screenshots/pylcs-asc2.md"><img src="https://raw.githubusercontent.com/cdswindell/PyCab-Qt/master/doc/images/pylcs-asc2-screenshot.png" alt="Lionel LCS ASC2 configuration in switch pulse mode with TMCC IDs 21 through 24" width="240"></a> |

After installation and setup, follow the [PyLCS operating guide](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/PYLCS.md)
for step-by-step instructions.

### PyRoutes

Create, edit, and operate routes on your layout.

The Route Builder example combines three switches and the
**Roundhouse to Service Track** subroute.

| Routes Roster | Route Builder |
| --- | --- |
| <a href="https://github.com/cdswindell/PyCab-Qt/blob/master/doc/screenshots/pyroutes-roster.md"><img src="https://raw.githubusercontent.com/cdswindell/PyCab-Qt/master/doc/images/pyroutes-screenshot.png" alt="PyRoutes roster with search, sorting, Align buttons, and pencil edit buttons" width="240"></a> | <a href="https://github.com/cdswindell/PyCab-Qt/blob/master/doc/screenshots/pyroutes-builder.md"><img src="https://raw.githubusercontent.com/cdswindell/PyCab-Qt/master/doc/images/pyroutes-builder-screenshot.png" alt="Route Builder with three switches and the Roundhouse to Service Track subroute" width="240"></a> |

After installation and setup, follow the [PyRoutes operating guide](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/PYROUTES.md)
for step-by-step instructions.

### Make Pycab

Configure a launcher for PyCab or PyControls, including automatic startup when you turn on your Raspberry Pi.

<a href="https://github.com/cdswindell/PyCab-Qt/blob/master/doc/screenshots/make-pycab.md"><img src="https://raw.githubusercontent.com/cdswindell/PyCab-Qt/master/doc/images/make-pycab-setup.png" alt="Make Pycab setup window with application and connection choices, Preview, Test launcher, and Install launcher" width="240"></a>

After installing the software, follow the [Make Pycab guide](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/MAKE_PYCAB.md)
to configure your launcher.

## Choose a program

| I want to… | Use | Read and do this |
| --- | --- | --- |
| Operate engines, trains, switches, accessories, and routes from one screen | **PyCab** (`pycab-qt`) | [Install](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/INSTALLATION.md), [configure its launcher](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/MAKE_PYCAB.md#configure-pycab), then follow the [PyCab guide](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/PYCAB.md). |
| See real-time layout status and operate switches, track power, and other controls quickly | **PyControls** (`pycontrols`) | [Install](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/INSTALLATION.md), [choose your control panels](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/MAKE_PYCAB.md#configure-pycontrols), then follow the [PyControls guide](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/PYCONTROLS.md). |
| Set up supported Lionel LCS modules and inspect the modules found on my layout | **PyLCS** (`pylcs-qt`) | [Install](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/INSTALLATION.md), then follow the [PyLCS guide](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/PYLCS.md). |
| Build, edit, and align routes without opening PyCab | **PyRoutes** (`pyroutes-qt`) | [Install](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/INSTALLATION.md), then follow the [PyRoutes guide](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/PYROUTES.md). |

## Get running on a Raspberry Pi

A [Raspberry Pi](https://www.raspberrypi.com/products/raspberry-pi-5/) is a small,
**single-board computer**: a computer built on one circuit board. Connected to a
screen, it can serve as a dedicated controller for your railroad.

<a href="https://www.raspberrypi.com/products/raspberry-pi-5/">
  <img src="https://assets.raspberrypi.com/static/c671804c05a51efc4e3c2a1bdcbafbcf/e58b5/raspberry-pi-5.png" alt="Raspberry Pi 5 single-board computer, showing its circuit board and connectors" width="360">
</a>

*Raspberry Pi 5. Product photograph from [Raspberry Pi](https://www.raspberrypi.com/products/raspberry-pi-5/).*

Use a Raspberry Pi 5 running **Raspberry Pi OS Trixie (64-bit) with Desktop** and
a working network connection. An **operating system** is the main software that
runs a computer or mobile device, such as Windows, macOS, or iOS. **Trixie** is
the release name of the Raspberry Pi operating system used in this guide;
**64-bit** identifies the operating-system version to choose.

Follow the [Installation guide](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/INSTALLATION.md)
to prepare your Pi, install the software, and set it up for your railroad.

## Optional voice commands

PyCab supports push-to-talk voice commands on Mac and Steam Deck. Speak to select
an engine, browse the roster, control sounds and lights, or operate switches and
routes. Hold **F8** on Mac or **L4/R4** on Deck; the compact footer shows what PyCab
heard and the result. Speech recognition runs locally.

For a fresh macOS GitHub checkout, activate PyCab's Python environment and run
from the checkout's top folder:

```sh
python -m pip install -r requirements-nogpio.txt -r requirements-voice.txt
python cli/pycab-qt.py -voice
```

To add voice to an already working source installation, keep its existing base
dependencies and run `python -m pip install -r requirements-voice.txt` in the
same environment. Each requirements file needs its own `-r`; the base
requirements alone do not install voice support.

See [Voice commands](doc/VOICE_COMMANDS.md) for installation, command examples,
clarification replies, and optional cloud text interpretation. Voice is an extra
for Python installations; ordinary Raspberry Pi installs do not load its model
or require MCP. Deck Flatpak updates include the voice runtime.

## Documentation

| Guide | What you will find |
| --- | --- |
| [Installation](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/INSTALLATION.md) | How to prepare your Raspberry Pi, install the software, connect to a PyTrain Server or directly to your Lionel equipment, update, and troubleshoot startup. |
| [PyCab](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/PYCAB.md) | How to install PyCab and use it to operate your layout, including engines, trains, switches, accessories, and routes. |
| [Voice commands](doc/VOICE_COMMANDS.md) | Mac/Deck setup, push-to-talk keys, selection, command examples, clarification, and local/cloud behavior. |
| [PyControls](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/PYCONTROLS.md) | How to set up PyControls to monitor and operate your layout, choose control panels, adjust text size, and use motors, operating accessories, and Launch Pad. |
| [PyLCS](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/PYLCS.md) | How to use PyLCS to find and configure your Lionel LCS modules, choose modes and addresses, and review assignments. |
| [PyRoutes](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/PYROUTES.md) | How to use PyRoutes to build, edit, and align routes on your layout. |
| [Make Pycab](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/MAKE_PYCAB.md) | How to configure PyCab or PyControls to launch automatically when you turn on your Raspberry Pi. |

Each guide has a table of contents, a glossary, and a topic index. Screen examples
use demonstration names and addresses.

For Steam Deck hardware volume-key setup, see [Native volume keys](doc/pycab-qt/NATIVE_VOLUME_KEYS.md).
For optional `-voice` startup and the first-screen setup choice on Mac, see
[Mac voice startup](doc/pycab-qt/MAC_VOICE_STARTUP.md).
For microphone choices and the proposed Pi recognition benchmark, see
[Raspberry Pi voice input research](doc/pycab-qt/RASPBERRY_PI_VOICE.md).

## For contributors

Start with [Qt and PySide explained](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/QT_PYSIDE.md), then the
[PyCab and PyControls architecture](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/pycab-qt/QT_ARCHITECTURE.md).
The architecture describes the Python controllers, QML screens, PyTrain boundary,
event loop, and testing. See [controller input](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/pycab-qt/WORKSPACE_INPUT.md)
and the [selection API](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/SELECTION_API.md) for additional technical detail.

The installed commands are `pycab-qt`, `pycontrols`, `pylcs-qt`, `pyroutes-qt`, and
`make_pycab`. Use these command names when following the guides.

## Glossary

- **Controller:** a device or screen used to operate equipment on your railroad.
- **LCS:** Lionel's Layout Control System; its modules connect layout devices to commands.
- **Power district:** a separately switched section of track; see [Track Power and the Lionel LCS BPC2 module](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/PYCONTROLS.md#track-power-and-power-districts).
- **PyTrain Client:** a device that operates through an existing PyTrain Server.
- **PyTrain Server:** the device connected to the Lionel Base 3 and, where used, the Lionel LCS SER2 module.
- **Virtual environment:** a private collection of Python software for this installation.

## Index

[Accessories](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/PYCAB.md#accessories) · [Automatic startup](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/MAKE_PYCAB.md#desktop-shortcut-and-automatic-startup) ·
[Installation](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/INSTALLATION.md) · [Launchers](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/MAKE_PYCAB.md) ·
[Lionel LCS modules](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/PYLCS.md) · [Power districts](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/PYCONTROLS.md#track-power-and-power-districts) ·
[Routes](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/PYROUTES.md) · [Text size](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/PYCONTROLS.md#make-the-display-fit) ·
[Troubleshooting](https://github.com/cdswindell/PyCab-Qt/blob/master/doc/INSTALLATION.md#troubleshooting)
