# Voice commands on Mac and Steam Deck

PyCab supports push-to-talk operation using the engines, trains, switches,
accessories, and routes in your live roster. This guide describes builds using
PyTrainMcp 0.9.15. Voice is optional for Python installations; Deck Flatpak updates
include its runtime. Ordinary Pi installations do not load a voice model.

## Contents

1. [Enable voice](#enable-voice)
2. [Hold to talk](#hold-to-talk)
3. [Select equipment and browse](#select-equipment-and-browse)
4. [Command examples](#command-examples)
5. [Answer a clarification](#answer-a-clarification)
6. [Local speech and cloud interpretation](#local-speech-and-cloud-interpretation)
7. [Troubleshooting](#troubleshooting)
8. [Glossary](#glossary)
9. [Index](#index)

## Enable voice

### Mac package installation

Activate the private Python environment used for PyCab, then run:

```sh
python -m pip install --upgrade "pycab-qt-nogpio[voice]"
pycab-qt -voice
```

The standard `pycab-qt[voice]` package also provides voice. Install one PyTrain
variant in an environment. See [installation](INSTALLATION.md#other-computers)
for the base setup.

### Mac GitHub installation

Activate the Python environment used for the checkout and run commands from its
top folder. For a fresh Mac installation, install the base and voice requirements
together:

```sh
python -m pip install -r requirements-nogpio.txt -r requirements-voice.txt
python cli/pycab-qt.py -voice
```

To add voice to an already working source installation, keep its existing base
dependencies and install just the voice add-on:

```sh
python -m pip install -r requirements-voice.txt
python cli/pycab-qt.py -voice
```

Each requirements file needs its own `-r`. The base file
`requirements-nogpio.txt` installs the PyTrain core and graphical dependencies;
`requirements-voice.txt` adds voice support, microphone capture, and CMake for
the native source build. Installing the base requirements alone does not install
voice support. When updating, rerun your chosen base requirements together with
`-r requirements-voice.txt`.

If an existing environment uses `requirements.txt` as its standard PyTrain base,
keep that base and add `-r requirements-voice.txt`; install only one base variant
in an environment. Source builds also need Apple's Command Line Tools and Git.
Source checkouts build missing native speech resources on first launch; package
wheels include those resources. See
[Mac voice startup](pycab-qt/MAC_VOICE_STARTUP.md) for compiler requirements and
advanced configuration.

On Mac, the first Setup screen of `make_pycab` also offers **Enable local voice
(Mac)**. Selecting it saves `-voice` in the launcher. Start normally without that
flag when you want the manual cab alone.

The first voice startup downloads the small.en speech model, about 500 MB, when
it is absent. Later starts reuse the verified cache; the model is not part of
the MCP Python package. Mac model files live under `~/.cache/pytrain-voice`.

### Steam Deck Flatpak

Install the normal PyCab Flatpak update and add **`-voice`** to PyCab's **Steam
Launch Options**. Fully exit and relaunch. To enable voice from a Desktop Mode
terminal, run:

```sh
flatpak run io.github.cdswindell.PyCab -voice
```

Removing `-voice` starts the manual cab. An API key does not enable voice by
itself. `--voice` is equivalent; an advanced explicit `-voice-config PATH` also
remains available.

Local transcription and local commands need no OpenAI key. For optional cloud
text interpretation, add `OPENAI_API_KEY` alongside existing entries in:

```text
/home/deck/.var/app/io.github.cdswindell.PyCab/data/runtime/.env
```

```dotenv
OPENAI_API_KEY=your-api-key
```

Replace `your-api-key` with your own key. You do not need to source this file.
The launcher downloads the model only when absent or changed. Wait for preparation
to finish and for **Hold L4 / R4 to talk** to appear. Updates retain the persistent
model cache. The [Flatpak installer](https://github.com/cdswindell/PyCab-Flatpak/releases/latest)
is separate from `make_pycab`.

## Hold to talk

| Platform | Record | Finish |
| --- | --- | --- |
| Mac | Hold the **Hold to talk / F8** button, **F8**, or **fn + F8** when the keyboard uses media keys | Release the button or key. |
| Steam Deck | Hold **L4** or **R4** | Release the grip; if both are held, release both. |

Wait for **Listening** before speaking. On the first Mac microphone permission
prompt, grant access, release, and press again. Granting permission does not start
recording automatically. Choose your default microphone in the system audio
settings. Each recording is limited to 20 seconds.

On Mac, the expanded banner includes a **Hold to talk / F8** button, recognized
words, status, timing, and a **Cancel** button. Hold the button to record and release
to submit; F8 remains available. Cancel discards pending recording or processing.

On Steam Deck, the footer is one compact text line. Hover over it to read the full
text; the Deck has no on-screen talk or Cancel button.
**Escape** cancels active recording or processing. A target/pane change or All
Stop also discards pending voice work. Cancellation cannot undo a command already
sent.

L4/R4 are the Deck talk grips. **L5/R5 keep engineer/tower chatter**. The physical
volume-button integration is separate. Both panes retain their visible All Stop
controls. While Manage PyTrain is open, L1/R1 do not also fire engine couplers.

## Select equipment and browse

Start with an explicit selection, for example **“Select engine 737.”** PyCab
shows that engine, and commands such as **“Ring the bell once”** use it. Replace
sample IDs and names with your roster entries. An explicit engine/train ID is a
TMCC command address, which can differ from its road number.

You can name a target within a command, such as **“Start my Amtrak switcher.”**
The name must resolve uniquely; a previous selection does not replace an
unresolved named target. A successful targeted control updates the displayed
selection.

**“Show my Biden engine,” “Show me my E8s,” “show my Pacific engines,”** and
similar requests use the current roster. **One unique match** selects and displays
that engine or train in the cab. **Multiple matches** open the roster with a
matching search so you can choose a row. Singular and plural equipment words
work, including numeric model plurals with an apostrophe such as **“E8's.”**

**“Select”** also displays a unique target and asks you to choose when a name is
ambiguous. **“List”** and **“Find”** always open the roster, including for one match.
Opening the roster retains the operating target until you choose a row. Make a
real selection before a target-free follow-up after a failed selection.

Equipment category words are removed from search text: “Select my Biden engine”
searches for “Biden”; “Select my Pacific engines” searches for “Pacific”. Train
requests still use the train roster.

“Equipment” is also an engine category word: **“Show my Delaware and Hudson
equipment”** browses the railroad name without including “equipment” in the
search. Railroad names using **“and”** or **“&”** use the literal spelling from
the live roster.

If speech changes a name or display prefix, MCP may offer a nearby live-roster
match. **Suggested matches require choosing a roster row, even for one engine.**
The original “Heard” text remains visible, and the operating engine stays
unchanged until selection succeeds. This recovery does not repair numeric IDs
or send controls based on an uncertain name.

A voice-operated switch, route, or accessory stays selected, with its row outlined in blue and
scrolled into view. An old roster filter does not hide that selection. After **“Throw switch 12 out,”**
**“throw thru”** uses that verified switch. **“Align route 10”** and **“align the
upper loop route”** fire and select the corresponding route. Named routes require
one unique live match; repeat the complete request with its ID if needed.

On Deck, **“Switch focus,” “change active pane,”** or **“toggle panel”** changes
which pane receives subsequent commands. A command naming a target already
displayed in either pane uses that pane and moves focus to it. Otherwise, switch,
route, and accessory commands reuse an open pane of the corresponding scope.
If neither pane matches, the focused pane displays the target. The other pane
keeps its contents. An existing engine/train operating tab or selected Train Link
car stays in place. Unsaved edits in the destination block the request instead
of redirecting it. L4/R4 remain the talk keys.

### Browse by type or activity

Say **“Show my diesels,” “Show my diesel switchers,” “Show my steam engines,”**
**“Show my electric engines,” “Show my crane cars,” “Show my freight cars,”** or
**“Show my passenger cars.”** These use the live roster's reported equipment type.
Singular/plural forms and “steam locomotives” are supported. Category requests
open a roster for you to choose from, without changing your operating target.

**“Show active engines”** includes engines reported as started or moving.
**“Show moving engines,” “Show at speed engines,”** and **“Show engines at speed”**
require reported speed above zero. Replace engines with trains for train rosters.
The filter updates with reported state; these are not measurements of physical
motion. An empty result says **“No active engines”** or **“No moving engines”**
(and the corresponding train wording). Clear the roster filter to show all rows.
No commands are sent by these browsing requests.

## Command examples

These examples use a selected engine/train unless they name another target.
Available functions and numeric ranges depend on the equipment and protocol.

| Function | Examples |
| --- | --- |
| Startup and shutdown | “Start up engine 737”; “shut her down.” |
| No startup/shutdown dialogue | “Start up silently”; “shut down without dialog”; “shut down immediately.” |
| Reset | “Reset.” |
| Speed and stop | “Set speed to 10”; “set her to slow speed”; “stop.” |
| Whole-layout stop | “Stop all engines”; “all stop”; “emergency.” |
| Direction | “Forward”; “reverse.” |
| Bell | “Ring the bell once”; “ring the bell three times”; “bell off.” |
| Horn or whistle | “Blow the horn twice”; “sound her whistle”; “sound the crossing horn.” |
| Lighting | “Turn the cab lights on”; “set the cab lights to auto.” |
| Headlight | “Turn the headlight on”; “turn the headlight off.” Both send one Aux 2 toggle. |
| Smoke | “Set smoke on”; “set smoke off”; “set smoke low”; “set smoke medium”; “set smoke high.” |
| Couplers | “Open front coupler”; “open the rear coupler on engine 737.” |
| Momentum | “Set momentum to low”; “set momentum to off.” |
| Brakes | “Set train brake to 3”; “release brakes.” |
| RPM and effects | “RPM up”; “labor down”; “effects up.” |
| Overall engine volume | “Volume up”; “volume down”; “louder”; “quieter.” |
| Auxiliary and numeric keys | “Send Aux1”; “issue Aux2”; “post numeric 3”; “send number 1.” |
| Switches | “Throw switch 12 out”; “throw thru.” |
| Routes | “Align route 10”; “align the upper loop route.” |
| Accessories | “Aux1 on accessory 3.” |

“Silently,” “without dialog,” and “immediate” choose the native immediate
startup/shutdown sequence, which omits dialogue without muting engine sound.
On Legacy engines, smoke **on** selects medium; on TMCC engines, low/medium/high
select smoke on. Legacy bells support separate dings. TMCC's toggle-only fallback
runs for about three seconds and assumes the bell starts off; it cannot guarantee
a ding count.

“Stop all engines” requests engine speed zero. “All stop,” “emergency,”
“emergency shutdown,” and “Houston, we have a problem” request global HALT.

Short compound requests work too: **“Start engine 737 then ring the bell once.”**
Commands are sent in order; **then** does not wait for dialogue or physical
completion. Labor and effects mean the same up/down control. Louder/quieter
changes overall engine/train volume.

Live voice commands submit without a confirmation dialog, including speed
increases. Target validation, equipment capability checks, stale-input rejection,
and configured backend speed limits still apply. **Sent** reports a submitted
request. **Confirmed**, where displayed, identifies a matching command echo
received by PyTrain.

## Answer a clarification

If you say **“Open the coupler on engine 737,”** PyCab asks which coupler. Press
the talk key again and say **“Front,” “Rear,”** or **“Back.”** The response keeps
engine 737 as the target instead of borrowing a different displayed engine.

Engine clarification context lasts up to **120 seconds** for the follow-up.
Changing the GUI target, canceling, or clearing the session discards it. If it
expires, repeat the complete request with its target. Ambiguous names still need
a unique selection; PyCab does not guess which matching engine or route you meant.

## Local speech and cloud interpretation

Speech is transcribed locally: Metal on Mac, Vulkan on Deck. Ordinary recording
stays in memory and is discarded after processing. It is not uploaded for
transcription or saved automatically. Roster words help the recognizer, with
frequent engine-name words prioritized when the hint cannot fit in full.

Common controls, selection, and roster browsing use local interpretation. Broader
questions or unfamiliar wording can use optional OpenAI **text** interpretation;
that sends recognized text and relevant roster/tool context to the service.
Provider data policies and API charges apply. A cloud error does not cause an
automatic control retry.

**Mac local commands can run without an API key.** For cloud interpretation,
create a working-directory `.env` containing `OPENAI_API_KEY` before first voice
setup. Existing custom configurations can set `cloud_env_file` to that file;
see [advanced configuration](pycab-qt/LOCAL_VOICE.md).

**Deck voice is enabled by `-voice` in Steam Launch Options.** Its `.env` key
controls optional OpenAI text interpretation independently. With no key, local
transcription and recognized local commands remain available. No API key enables
background listening.

## Troubleshooting

- **No voice footer on Deck:** add `-voice` to Steam Launch Options, then fully
  exit and relaunch after updating. A key is not required. Optional setup errors
  are reported in the launcher log.
- **No voice footer on Mac:** use `-voice` and install the optional voice extra in
  that same Python environment. On a source checkout, install
  `requirements-voice.txt` after your chosen base requirements.
- **No audio or incorrect words:** select the correct default microphone, wait for
  Listening, and adjust input level if recordings clip. Repeat with a full name
  or exact ID and check the recognized text.
- **Several matches:** choose a roster row or repeat the full command with its
  TMCC ID. A name in the result text alone does not select equipment.
- **Local wording is not recognized:** use a documented command or configure
  optional cloud text interpretation for broader language.

## Glossary

- **Active pane:** the focused left or right Deck workspace.
- **Cloud interpretation:** optional processing of recognized text by OpenAI.
- **Push-to-talk:** recording only while you explicitly hold a talk button, key, or grip.
- **Roster:** the live equipment names and command addresses supplied by PyTrain.
- **TMCC ID:** a command address; it can differ from a printed road number.

## Index

[API key](#local-speech-and-cloud-interpretation) · [Bell](#command-examples) ·
[Clarification](#answer-a-clarification) · [Couplers](#answer-a-clarification) ·
[Deck talk grips](#hold-to-talk) · [F8](#hold-to-talk) ·
[Installation](#enable-voice) · [Local/cloud](#local-speech-and-cloud-interpretation) ·
[Roster browsing](#select-equipment-and-browse) · [Routes](#select-equipment-and-browse) ·
[Stop and HALT](#command-examples)

When voice is enabled, Manage PyTrain shows the installed PyTrain-MCP version.
In client mode it follows the server version; in server mode it follows the
PyCab-Qt version. With voice disabled, the MCP version is hidden.
