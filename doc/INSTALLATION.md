<!--
PyCab-Qt: Qt cab and layout controls for Lionel TMCC and Legacy trains.

Copyright (c) 2024-2026 Dave Swindell <pytraininfo.gmail.com>

SPDX-FileCopyrightText: 2024-2026 Dave Swindell <pytraininfo.gmail.com>
SPDX-License-Identifier: LGPL-3.0-only
-->

# Install PyCab-Qt on your Raspberry Pi

This guide gets the software onto a **Raspberry Pi 5 running Raspberry Pi OS
Trixie (64-bit) with Desktop**. The same installation provides PyCab, PyControls,
PyLCS, PyRoutes, and the `make_pycab` setup tool.

Choose the **PyPI package method** for straightforward installation and updates,
so you can focus on operating your layout. Choose the **GitHub method**
when you want to examine the PyCab-Qt source code and/or contribute to its development. Both methods
keep Python software in a private **virtual environment** rather than changing
the Pi's system Python.

## Contents

1. [Before you begin](#before-you-begin)
2. [Terminal and SSH](#terminal-and-ssh)
3. [Prepare the Pi](#prepare-the-pi)
4. [Choose organized folders](#choose-organized-folders)
5. [Method 1: install the PyPI package](#method-1-install-the-pypi-package)
6. [Method 2: install from GitHub](#method-2-install-from-github)
7. [Choose the railroad connection](#choose-the-railroad-connection)
8. [Create a launcher](#create-a-launcher)
9. [Start again and update](#start-again-and-update)
10. [Other computers](#other-computers)
11. [Troubleshooting](#troubleshooting)
12. [Appendix A: prepare a new Pi with Raspberry Pi Imager](#appendix-a-prepare-a-new-pi-with-raspberry-pi-imager)
13. [Sources](#sources)
14. [Glossary](#glossary)
15. [Index](#index)

## Before you begin

A [Raspberry Pi](https://www.raspberrypi.com/products/raspberry-pi-5/) is a small,
**single-board computer**: a computer built on one circuit board. Connected to a
screen, it can serve as a dedicated controller for your railroad.

<a href="https://www.raspberrypi.com/products/raspberry-pi-5/">
  <img src="https://assets.raspberrypi.com/static/c671804c05a51efc4e3c2a1bdcbafbcf/e58b5/raspberry-pi-5.png" alt="Raspberry Pi 5 single-board computer, showing its circuit board and connectors" width="360">
</a>

*Raspberry Pi 5. Product photograph from [Raspberry Pi](https://www.raspberrypi.com/products/raspberry-pi-5/).*

### Operating system

Use a Raspberry Pi 5 running **Raspberry Pi OS Trixie (64-bit) with Desktop** and
a working network connection. An **operating system** is the main software that
runs a computer or mobile device, such as Windows, macOS, or iOS. **Trixie** is
the release name of the Raspberry Pi operating system used in this guide;
**64-bit** identifies the operating-system version to choose.

**With Desktop** means it includes a familiar screen with windows, menus, and
icons. These programs use that desktop to display their controls. Choose this
edition from the [official Raspberry Pi OS downloads](https://www.raspberrypi.com/software/operating-systems/).

You need:

- A **Raspberry Pi 5 with at least 4GB of memory**, a suitable power supply,
  and a touchscreen that is connected and working. Install and configure
  [Raspberry Pi OS Trixie (64-bit) with Desktop, as described above](#operating-system).
  Connect the Pi to your network using **Wi-Fi or a wired Ethernet cable**.
  **Wi-Fi gives you more freedom to place the Pi around your layout** because
  you do not need to run a network cable to it. As with any Wi-Fi-connected
  device, a **strong, reliable Wi-Fi signal at the Pi's location is essential**.

  For the screen, consider Raspberry Pi's official **5-inch, 7-inch, or 10-inch
  Touch Display 2 LCD touchscreens**. [Compare the screen options](https://www.raspberrypi.com/products/touch-display-2/)
  and follow the [illustrated setup guide](https://www.raspberrypi.com/documentation/accessories/touch-display-2.html)
  for the hardware connections and software settings, including screen orientation.
  For **PyCab** on the Pi, use **portrait mode** (taller than it is wide).
  **PyControls, PyLCS, and PyRoutes** can use either portrait mode or
  **landscape mode** (wider than it is tall).
- A connection to your **Lionel Base 3's local network**, plus **internet access**
  on the Pi to download the software and updates.
- A **Lionel Base 3**, reached directly by this Pi or through another computer
  already running a **PyTrain Server**. A **Lionel LCS SER2 module** can provide
  the additional serial connection when your layout uses it.
- The account name and password you chose while installing Raspberry Pi OS.

The PyCab-Qt installation steps below assume that your Pi, touchscreen, and
network connection are already working. If you are preparing a new Pi, start
with [Appendix A: Raspberry Pi Imager](#appendix-a-prepare-a-new-pi-with-raspberry-pi-imager).
It walks through installing the operating system and choosing the Pi's name,
user account, network connection, and SSH access.

## Terminal and SSH

**Terminal** is a window where you give the Pi short written instructions. Open
the Terminal icon on the Pi's desktop. Paste or type one command, then press
Enter. Copy only the commands inside the boxes; they do not include a prompt.
`sudo` asks the Pi to perform an operating-system task as administrator. A
password entry may show no characters while you type.

**SSH** lets you use the Pi's Terminal from another computer. It is useful for
installation and updates, but it does **not** display the Pi's desktop.

**Raspberry Pi Imager** is the program you use on your Mac or Windows PC to
download **Raspberry Pi OS** and install it onto the Pi's memory card. You then
insert that card into the Pi, which uses it to start the operating system.
Imager also lets you choose the Pi's computer name, user name and password,
Wi-Fi connection, and SSH access before its first startup.
See [the Imager appendix](#appendix-a-prepare-a-new-pi-with-raspberry-pi-imager)
for the download link and instructions.

If you have a **Mac or Windows PC with a keyboard and mouse**, you may find it
much easier to install and update the software from that computer, especially
when the Pi has a small touchscreen. Open this guide on your computer and use
an **SSH window connected to the Pi**. You can then copy commands from the guide
and paste them into that window, using your computer's larger screen, keyboard,
and mouse. The commands run on the **Pi**, so the software is installed there.

First, enable SSH on the Pi in Raspberry Pi Imager's remote-access options or
the Pi's **Control Centre → Interfaces → SSH** setting.

You can also enable SSH using the Pi's **raspi-config** setup program. Open
Terminal on the Pi and run:

```sh
sudo raspi-config
```

Use the keyboard's arrow keys and Enter to choose **Interface Options → SSH**,
then select **Yes** to enable it. Select **OK**, then **Finish** to close the
setup program.

Connect from the other computer with your own account and the Pi's hostname,
for example:

```sh
ssh yourname@railroad-pi.local
```

`yourname` and `railroad-pi` are examples: replace them with the user name and
computer name you chose in [Raspberry Pi Imager](#appendix-a-prepare-a-new-pi-with-raspberry-pi-imager).
**Each Pi on your network must have its own unique computer name.** If you
name yours `yard-panel`, use `yard-panel.local` in the SSH command. The `.local`
ending follows the computer name; you do not enter it as part of the name in
Imager. You can also use the Pi's IP address instead of its hostname.

For the graphical programs, use the Pi's desktop
directly or a desktop-sharing connection such as Raspberry Pi Connect or VNC.
Do the first graphical setup from that desktop. See
[Raspberry Pi's remote-access instructions](https://www.raspberrypi.com/documentation/computers/remote-access.html).

## Prepare the Pi

Install the Python environment tools and the common display libraries:

```sh
sudo apt update
sudo apt install python3-venv python3-pip libegl1 libopengl0 libxkbcommon0 libxcb-cursor0
```

Many display libraries are already on a Desktop installation; `apt` keeps those
installed copies. `libxcb-cursor0` also supports Qt's X11 display path. PySide6
installs its matching Qt libraries, so you do not need Qt Creator or Qt development
packages just to run PyCab.
[Qt for Python installation](https://doc.qt.io/qtforpython-6/gettingstarted.html).

The normal Raspberry Pi package, `pycab-qt`, includes GPIO support through its
PyTrain dependency. On Trixie's Python 3.13, its current `lgpio` dependency may
need to be compiled. Prepare its build tools and library headers before installing:

```sh
sudo apt install build-essential python3-dev swig liblgpio-dev
```

`liblgpio-dev` comes from the Raspberry Pi OS package repository. These build
tools are for that GPIO dependency, not for compiling PyCab or Qt. Current
published `lgpio` ARM64 wheels stop at Python 3.12.
[GPIO installation guidance](https://github.com/waveform80/rpi-lgpio/blob/main/docs/install.rst),
[published lgpio files](https://pypi.org/project/lgpio/0.2.2.0/#files), and the
[Raspberry Pi package archive](https://archive.raspberrypi.org/debian/pool/main/l/lg-gpio/).

If this device will never use GPIO, `pycab-qt-nogpio` is an alternative. It does
not need the GPIO build packages above. Install **one** variant in an environment:
the two variants provide the same program names and must not be mixed.

For the GitHub method only, also install Git:

```sh
sudo apt install git
```

## Choose organized folders

Keep the software, its Python environment, and your railroad's saved data in
organized folders under `~/Railroad`. This arrangement keeps railroad software
out of the top level of your home folder:

```text
Railroad/
  venvs/                 Private Python environments
    pycab/               Released package installation
    pycab-source/        Alternative source-install environment
  layouts/
    main/
      pycab/             PyCab's cache, logs, history, and saved profile
      pycontrols/        Separate data folder if you also use PyControls
  src/
    PyCab-Qt/            Only needed for a GitHub installation
```

`~` and `$HOME` both refer to your home folder. You may replace `main` with your
railroad's name; simple names without spaces are convenient in Terminal.

The **working directory** is the folder the program starts from. Keep using the
same one so its runtime files stay together. It is different from the virtual
environment, which holds Python and installed packages. Qt also saves some
display preferences in the account's normal application settings.

## Method 1: install the PyPI package

This is the preferred method. PyPI is the Python package download service. First
create the folders and the private environment:

```sh
mkdir -p "$HOME/Railroad/venvs" "$HOME/Railroad/layouts/main/pycab" "$HOME/Railroad/layouts/main/pycontrols"
python3 -m venv "$HOME/Railroad/venvs/pycab"
. "$HOME/Railroad/venvs/pycab/bin/activate"
python -m pip install --upgrade pip
python -m pip install pycab-qt
cd "$HOME/Railroad/layouts/main/pycab"
```

If you chose the no-GPIO variant, use `python -m pip install pycab-qt-nogpio`
**instead of** the `pycab-qt` installation line. The standard package installs
`pytrain-ogr`; the no-GPIO package installs `pytrain-ogr-nogpio`. The installer
chooses a version satisfying PyCab's requirements; their version numbers need
not be identical. Do not install the other PyTrain variant alongside it.

The line beginning with a dot **activates** the environment for this Terminal.
It makes `python` and the program commands refer to this private installation.
There is no `sudo` in the `pip` commands. Raspberry Pi OS's private-environment
procedure avoids its externally managed system-Python restriction.
[Raspberry Pi Python environments](https://www.raspberrypi.com/documentation/computers/os.html#python).

For a layout with an existing PyTrain Server, try:

```sh
pycab-qt -client
```

When PyCab opens, continue with the [PyCab guide](PYCAB.md). Use
[make_pycab](MAKE_PYCAB.md) when you want a saved launcher and desktop startup.

The installed programs are:

| Command | Purpose | Operating guide |
| --- | --- | --- |
| `pycab-qt` | Operate engines, trains, switches, accessories, and routes | [PyCab](PYCAB.md) |
| `pycontrols` | Layout control and status panels | [PyControls](PYCONTROLS.md) |
| `pylcs-qt` | Lionel LCS module setup and inventory | [PyLCS](PYLCS.md) |
| `pyroutes-qt` | Route operation and Route Builder | [PyRoutes](PYROUTES.md) |
| `make_pycab` | Configure a PyCab or PyControls launcher | [Launcher setup](MAKE_PYCAB.md) |

## Method 2: install from GitHub

Use a separate environment for the source installation. A **checkout** is your
local copy of the GitHub files. Choose this method instead of installing the
PyCab package into the same environment.

```sh
mkdir -p "$HOME/Railroad/venvs" "$HOME/Railroad/src"
python3 -m venv "$HOME/Railroad/venvs/pycab-source"
. "$HOME/Railroad/venvs/pycab-source/bin/activate"
python -m pip install --upgrade pip
git clone https://github.com/cdswindell/PyCab-Qt.git "$HOME/Railroad/src/PyCab-Qt"
cd "$HOME/Railroad/src/PyCab-Qt"
python -m pip install -r requirements.txt
```

For a no-GPIO installation, use `requirements-nogpio.txt` instead. The selected
requirements install the matching PyTrain core and the graphical dependencies.
For macOS voice support, also include `-r requirements-voice.txt`; see
[Optional voice on Mac and Steam Deck](#optional-voice-on-mac-and-steam-deck).
You do not need an editable PyCab installation.

Launch the source scripts from the checkout's top folder:

```sh
python cli/pycab-qt.py -client
```

| Package command | Source-checkout equivalent |
| --- | --- |
| `pycab-qt` | `python cli/pycab-qt.py` |
| `pycontrols` | `python cli/pycontrols.py` |
| `pylcs-qt` | `python cli/pylcs-qt.py` |
| `pyroutes-qt` | `python cli/pyroutes-qt.py` |
| `make_pycab` | `python cli/make_pycab.py` |

Use the source form consistently. An installed command left over from another
environment could run a different copy. For this method, the checkout root is
also the working directory used in the examples and by source auto-detection.

## Choose the railroad connection

A **PyTrain Server** connects to the Lionel Base 3. A **PyTrain Client** uses that
server, so several screens can share the railroad. If a server already exists,
client operation is the usual choice for another touchscreen.

| Situation | Example using PyCab |
| --- | --- |
| Find an existing PyTrain Server automatically | `pycab-qt -client` |
| Use a specific PyTrain Server | `pycab-qt -server 192.168.1.20` |
| This Pi is the server; find the Lionel Base 3 | `pycab-qt -base` |
| This Pi is the server; use a specific Lionel Base 3 | `pycab-qt -base 192.168.1.30` |

The numbers are examples; substitute addresses from your network. `-server`
means the **remote PyTrain Server**, not the Lionel Base 3. `-base` selects the
direct connection to the Lionel Base 3. Do not combine client options with direct
server options.

These same connection options work with `pycontrols`, `pylcs-qt`, and
`pyroutes-qt`. Source users substitute the matching script from the table above.
For a direct **Lionel LCS SER2 module** connection in server operation, add
`-ser2 -port /dev/ttyUSB0 -baudrate 9600` to the appropriate `-base` command.
Use your actual serial device; `/dev/ttyUSB0` is an example, not a guarantee.

## Create a launcher

After installation, open `make_pycab` from the intended data folder on the Pi's
desktop. It creates a launcher for **either PyCab or PyControls**, with an
optional desktop shortcut and automatic start at desktop sign-in. It also
helps you choose the connection and screen layout. PyLCS and PyRoutes use their
own commands; they do not require a launcher made by this tool.
Follow the [Make Pycab guide](MAKE_PYCAB.md), including its
[PyCab](MAKE_PYCAB.md#configure-pycab) or
[PyControls](MAKE_PYCAB.md#configure-pycontrols) section.

The generated launcher is `~/launch_pycab.bash`. It remembers its Python
environment and working directory, so a desktop shortcut does not need an
activated Terminal. There is one default generated launcher per account;
installing a new configuration replaces the prior generated configuration.

Automatic startup is **desktop sign-in**, not a background system service. For
unattended startup after a reboot, configure the Pi to enter its graphical desktop
and sign in automatically as the account that installed the launcher. Review the
Pi's desktop/login settings or `sudo raspi-config`. A password-protected desktop
starts the application after you sign in manually.

## Start again and update

For a package installation in a new Terminal:

```sh
. "$HOME/Railroad/venvs/pycab/bin/activate"
cd "$HOME/Railroad/layouts/main/pycab"
pycab-qt -client
```

For PyControls, use its data folder and command instead. Installed launchers and
shortcuts already perform the directory and environment selection.

To update the package, exit the running application, activate the same
environment, and upgrade the same variant:

```sh
. "$HOME/Railroad/venvs/pycab/bin/activate"
python -m pip install --upgrade pycab-qt
```

Use `pycab-qt-nogpio` in the final line if that is what you installed.

For a source update:

```sh
. "$HOME/Railroad/venvs/pycab-source/bin/activate"
cd "$HOME/Railroad/src/PyCab-Qt"
git pull --ff-only
python -m pip install -r requirements.txt
```

Again, use the no-GPIO requirements when appropriate. If Git reports that your
own changes prevent the update, keep those changes and resolve them before
continuing; do not discard them just to make an update run. Relaunch to use the
updated code. In-app maintenance also provides installation-specific updates;
see [Manage PyTrain](PYCAB.md#manage-pytrain-and-exit).

When updating a macOS source installation with voice, include the voice
requirements again. For the no-GPIO base, use this dependency update command:

```sh
python -m pip install -r requirements-nogpio.txt -r requirements-voice.txt
```

## Other computers

The package supports Python 3.11–3.14. On macOS or a PC without GPIO, use a
private environment with `pycab-qt-nogpio`, or the source checkout's
`requirements-nogpio.txt`. Use that operating system's own Python and environment
activation instructions; the Pi's `apt` commands are Linux instructions.

macOS and Windows use a window in the setup tool. `-width 800 -height 480`
provides a useful small-screen preview, but fonts, window borders, graphics,
touch accuracy, and physical hardware behavior can differ from a Pi.

Steam Deck has a separate packaged Flatpak installation. Use the
[PyCab Flatpak release instructions](https://github.com/cdswindell/PyCab-Flatpak/releases/latest)
rather than this Pi installation procedure; `make_pycab` is not the Flatpak installer.

### Optional voice on Mac and Steam Deck

For a Mac package installation, activate your private Python environment and use:

```sh
python -m pip install --upgrade "pycab-qt-nogpio[voice]"
pycab-qt -voice
```

For a fresh Mac source checkout, activate its Python environment and run from
the repository root:

```sh
python -m pip install -r requirements-nogpio.txt -r requirements-voice.txt
python cli/pycab-qt.py -voice
```

To add voice to an already working source installation, use its existing
environment and install only the voice add-on:

```sh
python -m pip install -r requirements-voice.txt
python cli/pycab-qt.py -voice
```

Each requirements file needs its own `-r`. `requirements-nogpio.txt` installs
the Mac base dependencies; `requirements-voice.txt` adds the optional voice
runtime, microphone capture library, and CMake build tool. The base requirements
alone do not enable voice. If your existing environment uses `requirements.txt`
as its standard PyTrain base, keep that base and add the same voice requirements;
install only one base variant in an environment.

Mac source builds also need Apple's Command Line Tools and Git. Missing native
speech resources are built on first launch. Mac voice wheels include those
resources; first startup downloads the model only if missing. See
[Mac voice startup](pycab-qt/MAC_VOICE_STARTUP.md) for source build details.

Deck users receive the runtime through the normal Flatpak update. The default
Deck launcher enables voice only with `-voice` in Steam Launch Options.
Both platforms support local commands without a key; `OPENAI_API_KEY` in the
runtime `.env` enables optional cloud text interpretation. See
[Voice commands](VOICE_COMMANDS.md) for the Deck file location,
first-launch microphone permission, talk keys, and examples. Ordinary Pi installs
keep their existing dependency and model footprint.

## Troubleshooting

| What you see | What to check |
| --- | --- |
| Command not found | Activate the environment used for installation, or use its executable's full path. Source users use `python cli/...` from the checkout. |
| “externally managed environment” | The command is using system Python. Create/activate the private environment and use `python -m pip` there. |
| No matching PySide6 distribution | Confirm a supported Python and 64-bit Trixie. `getconf LONG_BIT` should print `64`; `uname -m` should identify `aarch64`. An older OS may have an incompatible system library. |
| `lgpio` compilation fails, or headers/SWIG are missing | Install the GPIO build prerequisites in [Prepare the Pi](#prepare-the-pi), then repeat the failed installation inside the environment. |
| Cannot connect or discover the server | Confirm the server is running, the devices can reach each other, and that you used the PyTrain Server's address for `-server`. Try the explicit address. |
| Cannot discover the Lionel Base 3 | Check its power/network and use its known address with `-base`. |
| Cannot open a display | Open the program from the signed-in Pi desktop. SSH alone does not create a graphical session. Setting `DISPLAY=:0` alone does not create one or grant access. |
| Qt reports a missing library or platform plugin | Keep the exact error. Confirm the packages above; install an identified missing runtime library rather than mixing in another Qt/PySide installation. |
| Cannot open the serial port | Check the actual adapter path and the account's serial-device permission. A changed USB connection can change `/dev/ttyUSB0`. |
| Screen is cramped | Use the program's display/text-size options; see [PyCab](PYCAB.md#make-the-screen-fit) or [PyControls](PYCONTROLS.md#make-the-display-fit). |

On an X11 session, a specific missing-keyboard-library error can require
`libxkbcommon-x11-0`. A Wayland session uses its Wayland libraries instead.
The normal Desktop installation already supplies its display session; do not
switch display systems merely because an unrelated error occurred.

For a serial **permission denied** error, inspect your actual adapter and groups:

```sh
ls -l /dev/ttyUSB0
id -nG
```

If the device belongs to `dialout` and your account is not in that group, run
this from your normal Pi account:

```sh
sudo usermod -a -G dialout "$USER"
```

Then sign out of the **entire desktop** and sign back in, or reboot; closing
Terminal alone does not refresh the desktop's group membership. Use your actual
device path in the check. USB serial adapters do not require enabling the Pi's
separate GPIO UART. [Debian's serial-access group guidance](https://wiki.debian.org/SystemGroups/).

## Appendix A: prepare a new Pi with Raspberry Pi Imager

**Raspberry Pi Imager** downloads **Raspberry Pi OS** and installs it onto the
Pi's memory card using your Mac or Windows PC. The Pi starts its operating
system from that card. Imager also sets up the Pi's name, login, and network.
Use this appendix for a new Pi; if yours already starts with a working desktop,
touchscreen, and network connection, return to [Prepare the Pi](#prepare-the-pi).

### Download Imager

Visit the [official Raspberry Pi Imager download page](https://www.raspberrypi.com/software/)
on your Mac or Windows PC and select the download for that computer.
On a Mac, open the downloaded `.dmg` file and drag Imager into Applications.
On Windows, run the downloaded installer and follow its prompts. Open Imager.

Have a microSD memory card and a card reader that connects to your computer.
A **32GB or larger card** is a useful starting point for this setup.

### Choose the Pi, operating system, and memory card

1. In **Device**, select **Raspberry Pi 5**.
2. In **OS**, choose **Raspberry Pi OS Trixie (64-bit) with Desktop**.
   Check the description for Trixie and the desktop edition.
3. Insert the microSD card into the reader. In **Storage**, select that card.
   **Writing the operating system erases the selected card.** Check its size
   and identity before continuing.

Select **Next** after each choice. Raspberry Pi's
[illustrated installation instructions](https://www.raspberrypi.com/documentation/computers/getting-started.html#install-using-imager)
show these steps.

### Choose your Pi's name, login, and network

Complete the **Customisation** screens before writing the card:

| Setting | What to enter |
| --- | --- |
| **Hostname** (computer name) | Choose a unique name for each Pi on your network, such as `railroad-pi` or `yard-panel`. Enter the name without `.local`. |
| **Localisation** | Your location, time zone, and keyboard layout. |
| **User** | A lowercase user name, such as `railroad`, and a password you will remember. This is your Pi login; it can differ from your Mac or Windows login. |
| **Wi-Fi** | Your network's name and password. Use the local network that reaches your Lionel Base 3 or PyTrain Server. With wired Ethernet, connect the Pi to your router using a cable instead. |
| **Remote access** | Turn on **SSH**. For the connection example below, select **password authentication**, which uses the Pi user name and password above. |

Record the computer name and user name, and keep the password somewhere safe.
Raspberry Pi's [Imager instructions](https://www.raspberrypi.com/documentation/computers/imager.html#customise-your-operating-system)
include pictures of these settings.

### Write the card and start the Pi

1. Review your choices in **Writing**, then select **Write** and confirm the
   card can be erased. Allow writing and verification to finish.
2. Eject the card safely. With the Pi powered off, insert the card into the Pi.
3. Follow the [touchscreen connection instructions](https://www.raspberrypi.com/documentation/accessories/touch-display-2.html).
   Connect Ethernet if you chose a wired network, then connect the Pi's power.
4. Let the Pi complete its first startup. Confirm that its desktop appears and
   that the touchscreen and network work.

From another computer on the same network, the example names above give this
SSH command:

```sh
ssh railroad@railroad-pi.local
```

Here, `railroad` is the **user name** and `railroad-pi` is the **computer name**
chosen in Imager. These are examples; substitute your own choices and add
`.local` after your Pi's computer name. Enter the **Pi's password** when prompted.
See [Terminal and SSH](#terminal-and-ssh) for using this connection, then
continue with [Prepare the Pi](#prepare-the-pi) to install PyCab-Qt.

## Sources

Installation prerequisites were checked against current project requirements and
these upstream references. They describe package support; they do not substitute
for trying the installation on your particular display and Pi.

- [Raspberry Pi OS and Python](https://www.raspberrypi.com/documentation/computers/os.html)
- [Raspberry Pi remote access](https://www.raspberrypi.com/documentation/computers/remote-access.html)
- [Qt for Python installation](https://doc.qt.io/qtforpython-6/gettingstarted.html)
- [PySide6 6.12.1 distributions](https://pypi.org/project/PySide6/6.12.1/)
- [Trixie Python environments](https://packages.debian.org/trixie/python3-venv)
- [Trixie Qt cursor runtime](https://packages.debian.org/trixie/libxcb-cursor0)
- [rpi-lgpio installation and incompatible GPIO packages](https://github.com/waveform80/rpi-lgpio/blob/main/docs/install.rst)
- [lgpio published wheels](https://pypi.org/project/lgpio/0.2.2.0/#files)
- [Raspberry Pi GPIO library packages](https://archive.raspberrypi.org/debian/pool/main/l/lg-gpio/)

## Glossary

- **Activate:** tell the current Terminal to use the chosen private Python environment.
- **Checkout:** a local copy of a GitHub repository.
- **Client / Server:** the touchscreen using a shared connection / the PyTrain device connected to the railroad.
- **GPIO:** the Pi's general-purpose input/output pins, used by custom hardware integrations.
- **Hostname:** the Pi's computer name on your network, such as `railroad-pi`.
- **Imager:** Raspberry Pi's program for downloading and installing the Pi's operating system onto its memory card, and choosing its initial settings.
- **IP address:** a network address such as `192.168.1.20`.
- **Launcher:** a small file that starts a program with your chosen settings.
- **PyPI:** the download service for released Python packages.
- **SSH:** a remote Terminal connection, not desktop sharing.
- **Terminal:** a window for written commands.
- **Virtual environment:** a private Python installation area for one set of software.
- **Working directory:** the startup folder used for runtime files and saved configuration.

## Index

[64-bit OS](#before-you-begin) · [Automatic startup](#create-a-launcher) ·
[Connection](#choose-the-railroad-connection) · [Folders](#choose-organized-folders) ·
[GitHub](#method-2-install-from-github) · [GPIO prerequisites](#prepare-the-pi) ·
[Imager](#appendix-a-prepare-a-new-pi-with-raspberry-pi-imager) ·
[make_pycab](#create-a-launcher) · [Packages](#method-1-install-the-pypi-package) ·
[Serial connection](#choose-the-railroad-connection) · [SSH](#terminal-and-ssh) ·
[Terminal](#terminal-and-ssh) · [Troubleshooting](#troubleshooting) ·
[Updates](#start-again-and-update) · [Virtual environments](#method-1-install-the-pypi-package)
