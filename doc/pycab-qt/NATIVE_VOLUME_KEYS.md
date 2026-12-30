# Steam Deck native volume keys

In Deck mode, the physical + and − keys adjust the focused engine/train's master volume.
The Controls & Bindings guide lists these keys under Engines / Trains and Focus / Help.
Holding a key repeats at most five times per second. Rosters, modal editors,
Help, Manage PyTrain, and non-engine/train scopes suppress these commands.

The reader opens the Deck's physical i8042 keyboard through Linux evdev, creates
an equivalent uinput keyboard, and then takes exclusive access with EVIOCGRAB.
Volume keys and their scan codes are consumed by PyCab; all other keys, including
Power and modifier keys, are forwarded with their press, release, and repeat
values. It does not change KDE shortcuts or Steam Input layouts. The physical
keyboard is released on shutdown or process exit, restoring speaker-volume keys.

## Deck setup

Install or update PyCab's Linux dependencies (`evdev-binary` provides `evdev` without a compiler on Linux x86_64 and is included in both package
variants and `requirements-common.txt`). Then, from the PyCab-Qt checkout, run:

```sh
sudo bash scripts/deck-volume-setup.sh
```

This installs `/etc/udev/rules.d/70-pycab-native-volume.rules`, loads uinput on this boot and future boots, and
grants the active local session access to the keyboard and `/dev/uinput`.
It only runs on recognized physical Deck models. Start PyCab as your normal user.
The app never needs to run as root or join the system-wide input group.

For Flatpak builds, refresh the dependency lock to include `evdev-binary` and retain
`--device=all`. Host udev permissions are still required; a sandbox cannot grant
them. The app must see `/sys/class/dmi/id`, `/dev/input`, and `/dev/uinput`.

A successful capture logs `Native Deck volume keys captured from ...; other keys
forwarded`. Missing permissions, an existing exclusive grab, or a missing evdev
installation log a warning; PyCab leaves the ordinary keys available if capture
cannot start. It retries device setup while running, except when evdev is missing.

To remove access, close PyCab, delete the rule above and `/etc/modules-load.d/pycab-uinput.conf`, then reload/retrigger udev
(or reboot). Do not remove or change the Deck's stock keyboard rules.

## Verification on hardware

1. Note the Deck speaker-volume level. With an engine selected in each pane,
   focus the left pane and press +/−; repeat for the right pane and a Train.
   Only the focused equipment's volume should change; speaker volume stays fixed.
2. Hold each volume key, then release it. Commands stop immediately on release.
   Open a roster, Help, or an editor; native volume keys must send no train commands.
3. Verify a short Power press retains its ordinary Deck behavior and that other
   keys sharing the physical device still work.
4. Close PyCab and confirm +/− once again adjusts Deck speaker volume.

The automated tests use simulated evdev/uinput devices. Physical capture,
permissions, SteamOS behavior, and forwarding to its session consumers require
this hardware check in Desktop Mode and Gaming Mode.
