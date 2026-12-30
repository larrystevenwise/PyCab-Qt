<!--
PyCab-Qt: Qt cab and layout controls for Lionel TMCC and Legacy trains.

Copyright (c) 2024-2026 Dave Swindell <pytraininfo.gmail.com>

SPDX-FileCopyrightText: 2024-2026 Dave Swindell <pytraininfo.gmail.com>
SPDX-License-Identifier: LGPL-3.0-only
-->

# PyCab: operate your railroad from one screen

PyCab brings engines, trains, switches, accessories, and routes into one
touchscreen application. It operates through PyTrain and the **Lionel Base 3**,
with supported **Lionel LCS modules** supplying layout controls and feedback.
The available keys follow the selected equipment: a steam locomotive, a diesel,
an operating car, and an accessory need different controls.

If the software is not installed, start with the [installation guide](INSTALLATION.md).
Use [make_pycab](MAKE_PYCAB.md#configure-pycab) to save the initial equipment view,
connection, and desktop startup. For a panel focused on switches and track power
rather than driving, see [PyControls](PYCONTROLS.md).

## Contents

1. [Start and select equipment](#start-and-select-equipment)
2. [Find your way around](#find-your-way-around)
3. [Use a roster](#use-a-roster)
4. [Drive an engine or train](#drive-an-engine-or-train)
5. [Sounds, lights, and other controls](#sounds-lights-and-other-controls)
6. [Read the button marks](#read-the-button-marks)
7. [Trains and operating cars](#trains-and-operating-cars)
8. [Switches](#switches)
9. [Routes](#routes)
10. [Accessories](#accessories)
11. [Equipment information and edits](#equipment-information-and-edits)
12. [Manage PyTrain and exit](#manage-pytrain-and-exit)
13. [Make the screen fit](#make-the-screen-fit)
14. [Steam Deck controls](#steam-deck-controls)
15. [Voice commands](#voice-commands)
16. [Useful startup options](#useful-startup-options)
17. [Glossary](#glossary)
18. [Index](#index)

## Start and select equipment

Open the launcher you installed with [make_pycab](MAKE_PYCAB.md). For a Terminal
launch, activate the installation's environment, change to its working directory,
and run:

```sh
pycab-qt -client
```

For the source installation, run `python cli/pycab-qt.py -client` from the checkout
root. Both find an existing **PyTrain Server**. The
[installation connection table](INSTALLATION.md#choose-the-railroad-connection)
explains a known server address or a direct **Lionel Base 3** connection.

Your startup choices determine whether you see a remembered target, a particular
Engine/Train ID, or a roster. Select **Engine** or **Train** and open its roster
to choose different equipment. An unavailable startup target opens the roster.
Selecting equipment does not itself command movement.

![Example portrait PyCab engine operating screen with All Stop, operating tabs, controls, throttle, and scope buttons](images/pycab-controls.png)

*Sample-data Qt capture from the project's documented screen set. The artwork
and enabled controls depend on the selected locomotive and its reported capabilities.*

## Find your way around

The buttons along the bottom choose **Engine**, **Train**, **Accessory**,
**Switch**, or **Route** scope. Scope means the kind of equipment you are addressing.

- Tap a scope button to return to its selected equipment or roster. Tapping the
  active Engine/Train/Accessory scope again switches between its controls and roster
  where a selection exists.
- Hold or quickly double-tap a scope button to open its TMCC ID keypad.
  A double-tap is two taps on the same control within 400 ms.
- Open the title menu for **Roster**, **Manage PyTrain**, **Route Builder**, or
  **LCS Device Manager**.
- **Back**, **Close**, and **Cancel** leave the panel indicated by their labels.
  If you have an unfinished edit, **Keep Editing** retains it and **Discard**
  abandons it before continuing.
- **ALL STOP** sends the layout-wide halt command and cancels held application
  inputs. It remains available above overlays. Release a held control before
  starting another action. It is different from the selected engine's Emergency
  action and from switching off a track-power district.

## Use a roster

A roster is a list of the equipment PyTrain knows about. Search by the displayed
name, road number, TMCC ID, or the supported equipment type. Tap the search field
on the Pi to use the on-screen keyboard. Swipe vertically to see more rows.

![Example PyCab Engine roster with search, sort buttons, equipment filters, and badges](images/pycab-roster.png)

The stacked badge identifies the equipment category, its **TMCC ID**, and its
smaller **road number**. Leading zeros in a road number are preserved. A road
number is a nameplate number and need not be the command address.

- **TMCC ID / Name / Road #** sorts the list. Double-tap or hold a sort button
  to apply that order and return to the first row.
- Type filters appear only when matching equipment exists. Swipe the tab strip
  if some tabs are off screen.
- On **Switch, Route, and Accessory** rosters, **Options** opens display choices
  such as **Show Unnamed** and **Row Height** where appropriate. Changes preview
  behind the panel, with roster actions dimmed until you close Options.
- **Show Unnamed** includes records without user-supplied identity details.
  An equipment address may exist even when this choice hides it from the list.
- In those Options panels, choose **Small** to see more rows, or **Large** for
  larger text and controls. The shared choice applies to **Switch, Route,
  Accessory, and My LCS Modules**. Engine/Train rosters retain their own layout
  and do not have this Options/row-height selector.

Tap an Engine/Train row to open its operating screen. The roster's **Cab** button
returns to the selected target when one exists. Engine/Train IDs can have up to
four digits. Enter an ID and use the selection/enter action to choose it. Do not
confuse selection with **Set**, which is an address-programming action.

Engine/Train rows can show reported speed and direction while moving. Their
green active fill follows reported startup/speed state, not simply the fact you
touched the row. Available information depends on the locomotive and connection.

## Drive an engine or train

Check the name and TMCC ID before moving a control. The screen shows **Current
Speed** as reported and the throttle's requested target separately.

1. Select the correct Engine or Train.
2. Use **Start Up** where the locomotive supports it.
3. Choose the intended direction with the direction control.
4. Move the throttle gradually. You can also use its **− / +** step keys.
5. Return to zero for a normal stop. The **Speed/Vol** tab also provides supported
   speed presets and the selected target's **Emergency** action.

The speed markings depend on the control type. Lionel LEGACY and TMCC absolute
speed controls have different step ranges. A CAB-1 relative throttle instead
centers at **0**, uses **−5 through +5**, and springs back when released. Holding
a relative control requests continued change; its centered value is not a
reported locomotive speed.

The narrower secondary slider changes with the selected function—such as horn,
brake, or momentum. A horn/quilling control returns to neutral on release.
The labels identify which function it currently operates.

Double-tap a locomotive image to open its information. Active equipment tiles
offer a quick way to return to another active engine. On Steam Deck, tap the tile
body to select it. To remove a tile from Active, hold its **×** for about
three-quarters of a second until the progress bar fills. A brief tap on **×**
does not remove the tile; sliding off the button or scrolling cancels the hold.
Selecting or removing an active tile is distinct from sending that locomotive
a shutdown command.

## Sounds, lights, and other controls

Tabs and keys vary by the equipment's type and capabilities. A disabled key is
not an instruction to press harder; the requested function may be unavailable
or depend on another state.

| Area | Typical use |
| --- | --- |
| **Controls** | Bell, horn/whistle, startup, shutdown, couplers, and type-specific operations |
| **Speed/Vol** | Railroad speed presets, sound levels, and supported fuel/water/coal controls |
| **Crew / Tower / Station** | Contextual announcements and dialogs offered by the selected equipment |
| **Lights** | Supported headlight, cab, marker, ditch, and other lighting choices |
| **Info** | Equipment identity and reported configuration |

Tap a supported railroad-speed preset to request a ramp to that speed. Where the
key offers an alternate held action, its mark tells you so. Resource gauges may
offer a held refill action. **Set Address** is programming, not a way to select
another locomotive; use it only as part of that equipment's programming procedure.

Operating cars show their own sounds and lights rather than a locomotive
throttle. Cranes, transformers, electric locomotives, and accessory-engine types
also have their own arrangements. The screen follows the known equipment type;
it does not make unsupported locomotive functions available.

## Read the button marks

Small marks in the upper corner distinguish a tap from a hold:

| Mark | Meaning |
| --- | --- |
| Overlapping squares | Holding opens another control panel. |
| **+** | Holding uses the supported alternate action. |
| Circular repeat arrow | A held/repeating or momentary operation; release ends the held input as defined by that control. |

A progress bar at the top shows a guarded hold. Keep your finger on the control
until the required hold is complete. Dragging away cancels an input where the
control supports cancellation. Scroll a list with a deliberate swipe rather than
holding one of its operating keys.

Keys do not all have double-tap actions. Use the behavior described for the
specific control; two taps on an ordinary command can send it twice.

## Trains and operating cars

**Train** scope addresses a Lionel train/consist rather than one Engine address.
Choose its roster entry and operate the resulting train screen. Its **Active Cars**
area lists its operating cars, followed by other active train tiles when present.
Tap a car for its supported functions or another train tile to change selection.

The current train is not repeated as its own Active Cars tile. Engine scope's
active list contains engines, not these other train entries. Confirm the selected
scope and ID when moving between individual locomotive and train operation.

A **Lionel LCS BPC2 module** configured for eight-address **Train mode** also
appears in both the **Train** roster and **Accessory → Track Power / BPC2**.
Its Accessory badge says **TR**; it keeps its Train address and the same live
power state in both rosters. Select it in the Train roster to open its **On / Off**
controls. **Info** shows the district identity, output number, and board
configuration. Power remains **Unknown** until feedback is received. BPC2 modules
configured for **Accessory mode** also appear under **Accessory → Track Power / BPC2**,
using their Accessory addresses.
[PyControls Track Power](PYCONTROLS.md#track-power-and-power-districts) brings both
address types together on one screen.

## Switches

Open **Switch** scope. Use search, sorting, and **All / Thru / Out** filters to
find the turnout.

- Tap **Thru** for its straight path or **Out** for its diverging path.
- Double-tap the row body to toggle; an unknown position requests Thru.
- Green indicates Thru, amber indicates Out, and neutral means unknown.
- The pencil **Edit** key opens the name/number information. **Save** writes the
  edit; leaving an unfinished edit asks whether to keep or discard it.
- **Add…** creates a record through the displayed programming procedure. An entry
  supplied by a **Lionel LCS ASC2 module** uses the module's configuration rather
  than reprogramming an individual port as a separate Command Control switch.

Programming forms show their accepted ID range. The normal Switch/Route record
editors use **1–98**; follow the active form rather than assuming a road number
or a module's multi-output range is interchangeable with that field.

## Routes

Open **Route** scope to find and align a saved route. Tap **Align** or double-tap
the route row. The row flashes while the request is pending, then remains green
when alignment is reported. **All / Aligned / Unset** filters control what is
listed; they do not change the route.

Use the pencil **Edit**, roster **Add…**, or the title menu's **Route Builder**
to create or edit one. The [PyRoutes guide](PYROUTES.md#build-a-route) walks through
the same builder, including elements, turnout positions, order, Save, and Cancel.

## Accessories

Open **Accessory** scope. Its populated filters distinguish **Operating**,
**Track Power / BPC2**, **Accessory / ASC2**, **Motors / AMC2**, **Sensor / IRDA**,
and **TMCC**, plus **All**. Those shorter screen labels refer to Lionel hardware
where applicable. Empty equipment-type filters are hidden.

| Equipment | What to do |
| --- | --- |
| **Lionel LCS BPC2 module** | Use the entry's **On / Off** controls for its track-power block. |
| **Lionel LCS ASC2 relay output** | Use **On / Off**, or the separate **Hold** key for On while pressed and Off on release. |
| **Lionel LCS AMC2 module** | Open **Motors / Lights / Info** for its channel controls. |
| **Lionel IR Sensor Track** | Open **Action / Info** to inspect or select its available directional action. |
| Configured operating accessory | Open its illustrated, named operating panel. |
| Generic Lionel TMCC accessory | Open its numeric/function keypad and supported relative control. |

The full-row color and selected keys follow known state: green for On, amber for
Off, and neutral when unknown. A momentary Hold may show the local request while
waiting for feedback; that indication alone is not a physical relay acknowledgment.

### Uncoupling tracks

A **Lionel LCS ASC2 module** in its single-address **Mode 1** offers **Uncouplers**
keys **1–8**, one for each output. A key requests a **one-second pulse**; it does
not keep repeating while held. Its separate **Relays** page offers latched
On/Off controls and explicitly warns against latching an uncoupling track on.
Use the pulsed Uncouplers controls for that job, following
[Lionel's ASC2 instructions](https://control.lionel.com/lcs/products/asc2/).

### Motors and lamps

For the **Lionel LCS AMC2 module**, a single Off preserves the remembered level;
On restores it. Double-tap On for 100%, or Off for zero. Moving an off channel's
slider above zero requests On at the chosen level when released.

**Synchronize** brings the slower motor up to the faster running motor's speed
while retaining its direction. Off counts as zero, so this action can start an
off motor at the other motor's running speed. Matching speeds, including both
off, disable it. Consult the
[Lionel AMC2 product/manual reference](https://control.lionel.com/lcs/products/amc2/)
for the electrical loads the hardware supports.

### Operating accessories

Configured instances use PyTrain's accessory registry and your layout's
assignments. The picture identifies the accessory; its action keys use its
specific artwork and operation names. A latching power key shows the next action:
On while off, Off while on. Other actions can depend on power first being on.
Held outputs end when released or when leaving the page.

#### Set up an operating accessory

Use PyTrain's guided **Accessory Configurator** rather than writing its settings
file by hand:

1. Activate the same Python environment and change to the working directory used
   by PyCab or PyControls.
2. Run `configure` in Terminal. The PyTrain dependency supplies this command.
3. Follow its accessory-type, variant, display-name, and command-address prompts.
   Match the assignments to the actual accessory and connected Lionel hardware.
   If a configuration already exists, choose **Append** to keep its existing
   accessories while adding one; `configure --append` makes that the default.
4. When finished adding accessories, answer **No** to adding another. Check the
   printed **Wrote:** location for the saved `accessory_config.json`.
5. Return to **Manage PyTrain → Reload Accessories** to refresh the running
   program, or restart it. Then look in the Operating filter/roster.

A working-directory `accessory_config.json` takes priority over a cached copy in
`cache/config`. A shared layout configuration may arrive through that cache;
coordinate edits with the layout owner instead of making unintended local
overrides. Managed configuration publication can also update an existing active
file and save its previous contents as a backup. The configurator offers
validation with `--verify-existing` before its normal editing flow. The
[PyTrain configuration-distribution reference](https://github.com/cdswindell/PyLegacy/blob/master/doc/cache-distribution.md)
describes shared configuration for maintainers.

**ACC**, when offered, supplies the underlying address's standard controls.
**Info** lists the configured operation assignments. These are different from
editing a generic accessory's Lionel Base 3 record. Configured Launch Pads use
their own Engine address and optional track-power Accessory address; the default
launch address is 39. Configuration does not replace the ordinary Engine operating screen for
that address. [PyControls](PYCONTROLS.md#launch-pad) offers the Launch Pad screen too.

## Equipment information and edits

Open Info from the relevant page, the roster's pencil key, or a supported
image double-tap. Read the identity, control type, configuration, and board
information before changing anything.

- **Road Name** and **Road Number** are identity fields, not speed controls.
- Tap a field on the Pi for its touch keyboard or keypad. **Aa** offers title
  casing where shown. Numbers can preserve their leading zeros.
- **Save** commits an identity edit. **Cancel / Back / Close** have the displayed
  meaning and ask about unsaved changes where necessary.
- If another device updates the same record during your edit, review the
  conflict message. **Reload** uses the received information; keeping your edit
  does not silently approve overwriting the remote change.
- LCS-backed entries can disable Clear because the module owns that entry.
  A guarded Clear action removes stored information; it is not a normal exit key.

**LCS… / Configure** opens the owning Lionel LCS module's setup. Its changes
apply to the **whole module**, not only the selected output. Use the
[PyLCS guide](PYLCS.md) before changing addresses or modes.

## Manage PyTrain and exit

Open **Manage PyTrain** from the title menu. It shows versions, connection and
network information, and database status.

- Hold **Reload Database** for one second to synchronize with the **Lionel
  Base 3**. **Reloading…** flashes during a sync, even when another device began it.
- **Reload Accessories** and **Refresh Images** refresh those resources.
- **Logging** and **Debugging** control diagnostic output.
- Supported hardware can offer **Button Haptics** for local touch feedback.
- **Restart**, **Reboot**, update actions, **Quit**, and **Shutdown** use
  three-second holds. Watch the top progress bar.

In Client operation, **Local** targets the PyTrain instances on this device;
**All** targets the server and connected clients. Server maintenance uses **All**
for the layout-wide action. Check that scope before a maintenance operation.

**Quit** closes the application. **Shutdown** shuts down the device; it is not a
synonym for stopping one locomotive. Stop railroad operation before a maintenance
action that interrupts control. In a desktop window, the normal window close
action is another way to exit, subject to unsaved-edit confirmation.

Update availability depends on how PyCab was installed. Native package/source
updates use that installation method; a Steam Deck Flatpak update uses its host
launcher. See [updating](INSTALLATION.md#start-again-and-update).

<a id="make-the-cab-fit"></a>

## Make the screen fit

The Pi normally uses the detected display in full screen. Small/large rows for
Switch, Route, Accessory, and My LCS Modules are a saved local preference.
When the shared row-height control reports
that the interface is busy or a layout was not confirmed, allow the current
transition to finish and review the displayed size before trying again.

For startup sizing, use **make_pycab → Advanced → Interface scale**, default **1**.
A smaller value fits more content; a larger value enlarges controls and text.
`-scale-by` provides the same startup choice from Terminal. Width and height
choose a window's dimensions, not the physical display's resolution.

Info layouts keep their fields and footer visible rather than becoming a long
scroll page. Other panels can scroll when appropriate; a scrollbar or directional
hint identifies additional content.

## Steam Deck controls

The Deck layout has two independently selected cabs in one landscape window.
Each keeps its own roster, selection, and pane-local dialogs; both emergency
headers remain reachable. The shipped Flatpak is installed separately as noted
in the [installation guide](INSTALLATION.md#other-computers).

Use the on-screen **Controls & Bindings** guide for the active controller profile,
button names, and the current page's functions. Selecting a custom profile can
change bindings, so this guide does not assume that one physical button always
means the same action. Joysticks follow the visible control or list context.
Return a relative-control stick to center to stop repeating input.

For contributors or custom profiles, see the active
[workspace input reference](pycab-qt/WORKSPACE_INPUT.md) and
[controller test plan](pycab-qt/STEAM_DECK_CONTROLLER_TEST_PLAN.md).

## Voice commands

Voice is optional on Mac and included as an optional feature in the Deck Flatpak.
Follow the [voice setup and command guide](VOICE_COMMANDS.md) to enable it. Mac
source and package launches use `-voice`; add the same flag to Steam Launch
Options for the Deck Flatpak. Local voice needs no API key. An OpenAI key in
`.env` independently enables optional cloud text interpretation.

Hold **F8** on Mac (**fn + F8** on media-key keyboards) or **L4/R4** on Deck,
wait for **Listening**, speak, and release to submit. If both Deck talk grips are
held, release both. Mac shows an expanded banner with a hold-to-talk button;
Deck keeps the compact text-only footer. Both show recognized words and results.
The normal All Stop controls remain available.

| Say | Result |
| --- | --- |
| “Select engine 737” | Makes that engine the displayed control target. |
| “Show me my E8s” | Displays one match in the cab, or opens a filtered roster for multiple matches. |
| “Ring the bell three times” | Operates the selected engine's supported bell action. |
| “Throw switch 12 out” | Operates and selects the switch; “throw thru” uses that switch afterward. |
| “Align the upper loop route” | Fires and selects one uniquely named route. |
| “Switch focus” | Changes the active Deck pane. |

Replace example names and IDs with entries from your own roster. If PyCab asks
which coupler, press the talk key again and answer “Front” or “Rear.” Engine
clarification context lasts up to 120 seconds; changing the target clears it.
Live voice commands submit without a confirmation dialog. Target validation,
equipment capabilities, and configured speed limits still apply.

## Useful startup options

Examples assume a package environment and the chosen working directory:

```sh
pycab-qt -client
pycab-qt -server 192.168.1.20
pycab-qt -base
pycab-qt -scope engine -startup roster
pycab-qt 41 -scope train -startup target
pycab-qt -scope engine -startup remember -row-height small
pycab-qt -client -windowed -width 720 -height 1280 -scale-by 1
pycab-qt -help
```

On Mac, add `-voice` for optional voice startup; see [Voice commands](VOICE_COMMANDS.md).

Use `-base 192.168.1.30` for a known **Lionel Base 3** address. `-deck` selects
the Deck layout. `-echo` displays received commands; `-debug` enables detailed
logging. A normal launch needs no custom Python file. For custom GPIO work,
the [selection API](SELECTION_API.md) is a separate technical reference.

Source users replace `pycab-qt` with `python cli/pycab-qt.py` from the checkout
root. To save ordinary startup choices without remembering these options, use
[make_pycab](MAKE_PYCAB.md).

## Glossary

- **Client:** a PyTrain device using another device's Server connection to the railroad.
- **Active tile:** a shortcut to equipment considered active; not a new command address.
- **Cab button:** returns from a roster to the selected equipment's operating screen.
- **Consist / Train:** a group addressed in Train scope rather than as one Engine.
- **Decorator:** a small button mark identifying a hold or alternate operation.
- **LCS:** Lionel's Layout Control System.
- **Server:** the PyTrain device connected to the Lionel Base 3 and optional Lionel LCS SER2 module.
- **Relative throttle:** a spring-centered control requesting speed changes rather than an absolute speed.
- **Road number:** the equipment's identity number, distinct from its TMCC command ID.
- **Roster:** the list of known equipment.
- **Scope:** Engine, Train, Accessory, Switch, or Route addressing.
- **TMCC:** Lionel's TrainMaster Command Control; a **TMCC ID** is a target's command address.

## Index

[Accessories](#accessories) · [All Stop](#find-your-way-around) · [Button marks](#read-the-button-marks) ·
[Couplers](#sounds-lights-and-other-controls) ·
[Engine selection](#start-and-select-equipment) · [Info and editing](#equipment-information-and-edits) ·
[Lights](#sounds-lights-and-other-controls) · [Maintenance](#manage-pytrain-and-exit) ·
[Motors](#motors-and-lamps) · [Relative throttle](#drive-an-engine-or-train) ·
[Routes](#routes) · [Rows](#use-a-roster) · [Screen sizing](#make-the-screen-fit) ·
[Sounds](#sounds-lights-and-other-controls) ·
[Steam Deck](#steam-deck-controls) · [Switches](#switches) ·
[Trains](#trains-and-operating-cars) · [Uncoupling tracks](#uncoupling-tracks) ·
[Voice commands](#voice-commands)
