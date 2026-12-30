# Optional local voice support

For everyday setup and command examples, see [Voice commands](../VOICE_COMMANDS.md).
This page describes the shared runtime and advanced explicit configuration.

PyCab owns push-to-talk, bounded microphone capture and displayed feedback. PyTrainMcp owns a warm local whisper.cpp Vulkan server, roster
vocabulary, optional OpenAI text interpretation and the shared command session.
PyTrain owns the live roster and command delivery. One existing runtime is shared;
voice does not start another layout client or run benchmark scripts.

MCP 0.9.14 adds equipment-type browsing and live active/moving roster requests
through optional host interfaces. It also includes accessory display commits
through the shared selection bridge. Deck
commands reuse the pane displaying the target across engines, trains, switches,
routes, and accessories. A unique Show match displays directly in the cab;
multiple matches open a filtered roster. Both singular and plural equipment
words work.

The 0.9.14 shared session also recognizes “equipment” in engine browse requests
and matches “and”/“&” inside live railroad names. If a name has no literal match,
a uniquely best spelling/phonetic suggestion can open the roster for a manual
choice. Voice-only recovery of damaged display prefixes also requires live
roster evidence. These uncertain paths retain the original Heard transcript,
leave the operating target unchanged, and block implicit controls until a real
selection succeeds. Numeric IDs and model digits are not repaired; control
resolution, bindings, model weights, and the prompt-token limit are unchanged.

MCP 0.9.15 adds compatibility with Hugging Face Hub 2.8.0 while preserving
Hub 1.x support. Verified cached speech models remain usable without network
access. Publish that MCP release before installing the updated voice requirements.

MCP 0.9.9 separates engine, train, and locomotive category words (including plurals)
from named roster searches while retaining train scope and explicit TMCC IDs.

The optional `voice` extra pins the shared library
`pytrain-mcp[openai,local-voice]==0.9.15`. Publish MCP before building the
corresponding PyCab voice release. Version 0.9.8 adds frequency-ranked,
token-aware roster hints, generic named/model browsing, 120-second clarification
context, and route alignment by number or unique live name. Switch and route
operations follow the selected GUI target; pane focus can be changed by voice.
Command feedback consistently says “sent” and omits routine physical-execution
disclaimers. The OpenAI integration uses the tested 3.74.1 SDK and HTTPX2, with
successful request messages visible only in debug mode. Normal PyCab installations
do not require MCP. Both GUI distributions preserve this extra; the no-GPIO build uses its own
existing PyTrain dependency rather than adding a second PyTrain distribution.
For an installed no-GPIO release containing this extra:

```bash
python -m pip install "pycab-qt-nogpio[voice]"
```

New Mac voice installations use the tested GUI wheel with `[voice]` and resolve
MCP 0.9.15 from PyPI. Existing MCP 0.9.3 pilots retain their
installed dependency until rebuilt. The pilot checks the installed MCP version
before starting. Normal Deck Flatpak updates package MCP and the Vulkan runtime; model weights remain in a persistent cache.
Add `-voice` to Steam Launch Options to enable Deck voice. Without that flag, the
normal launcher starts the manual cab even when `.env` contains an OpenAI key.
The key enables only optional cloud text interpretation; local voice needs no key.
Use `pytrain-ogr-nogpio` 2.20.2 or newer for roster vocabulary and keep only one
PyTrain distribution installed.
The PyTrainMcp `openai` extra supplies optional cloud interpretation dependencies;
local interpretation can run without OpenAI credentials or its SDK. The native
binary and cached small.en model from the completed benchmark are reusable for
this source pilot; the Flatpak packages its own SDK-built native runtime.

Create an explicit JSON configuration, adjusting these example paths:

```json
{
  "enabled": true,
  "native_dir": "/home/deck/Downloads/PyTrainSpeechDeck/whisper-vulkan",
  "model_dir": "/home/deck/Downloads/PyTrainSpeechDeck/models/ggml-small.en",
  "vocabulary_file": "/home/deck/Downloads/PyTrainSpeechDeck/railway-vocabulary.txt",
  "roster_vocabulary": true,
  "cloud_env_file": ".env"
}
```

Relative paths are relative to the JSON file. `cloud_env_file` designates the
existing `.env` key check; it requires a literal `OPENAI_API_KEY` in that file.
An inherited key alone does not enable fallback. Model availability is checked;
`cloud_model` in JSON or `PYTRAIN_MCP_MODEL` in that file selects the model. Omit
`cloud_env_file` for local-only interpretation. Cloud fallback receives text and
its usual command/tool context; microphone recordings stay local. No automatic
cloud audio fallback or automatic retry of a control is enabled.

Launch with:

```bash
pycab-qt -deck -voice-config /absolute/path/to/voice.json
```

Hold **L4 or R4** to record; release to interpret the command. Target-free commands
use the focused pane; explicit targets follow the pane routing below. If both grips
are held, release both to send. While voice is enabled those grips replace their
volume bindings. **L5 still sends engineer chatter; R5 still sends tower chatter.**
The separate Steam Deck volume-key integration is unchanged. Keyboard F8 also
supports push-to-talk. Capture is limited to 20 seconds; Escape, focus/target
changes, disconnect, emergency halt and shutdown discard pending input. Canceling
pending work cannot undo a command already sent. Voice commands, including speed
increases, submit without
confirmation prompts. Write authorization, target identity, stale-input checks
and configured backend speed limits still apply.

A 28-pixel text-only voice footer is reserved on Steam Deck when explicitly configured.
The Deck has no talk or Cancel button; a tooltip exposes the full text. L4/R4 remain
the Deck talk keys. The two-pane layout and both All Stop keys remain available.
No microphone, MCP worker, model
or cloud client is created for ordinary PyCab. Raspberry Pi layouts are unchanged.
The first pilot uses the default microphone supporting 16 kHz mono PCM; select
that input in system audio settings before starting. Unsupported/missing input
leaves manual controls usable and reports a voice error.

Roster hints use `ComponentState.road_name_words()` and
`ComponentState.road_name_words_count()` from PyTrain/nogpio 2.20.2 at startup and
before each utterance. All five default scopes contribute unique words; engine
word frequencies prioritize the additions when the complete hint cannot fit.
Case-insensitive duplicates and number-only tokens are omitted. The complete hint
fits the native 223-token and 2048-byte limits. Unchanged vocabulary does not
repeat shortening warnings; debug logging lists included and omitted words. No
model reload or retraining is needed. Set `roster_vocabulary: false` for fixed-only
comparison. Recognition accuracy still needs real-user validation.

The tested `[BLANK_AUDIO]` and `(keyboard clicking)` outputs are discarded before
interpretation. Ambiguous annotation-bearing output is rejected without rewriting
commands or negations. This is an initial pilot, not a complete silence or false
activation guarantee. No audio/feedback collection is enabled; consent-based
correction collection remains on the roadmap.

Source validation covers mocked recognition, real Qt capture interfaces with a
fake microphone, grip exclusivity, selection synchronization and approval UI
compatibility. MCP tests cover direct voice speed submission and its safety checks. Real Deck audio, physical grip input, suspend/resume and Flatpak
Vulkan/audio permissions must still be validated in the packaged application.

## Mac cab support

The normal Mac cab also accepts `-voice-config /absolute/path/to/voice.json`.
Select `"backend": "metal"` in the configuration and provision a matching native
Mac build and the pinned small.en model. The `-deck` preview remains available;
normal Pi cab and layout interfaces do not accept the voice configuration.

The Mac cab reserves an expanded voice banner with Hold to talk and Cancel buttons
only when explicitly configured. Hold the talk button or F8,
then release to submit. On Mac keyboards configured for media keys, hold **fn + F8** instead. Voice is enabled
by the launch configuration; there is no separate microphone on/off switch.
The Preview row remains above the expanded voice banner. Capture, stale selection rejection,
text fallback and direct command submission use the same controller/session as
the Deck. Existing emergency controls remain enabled. macOS microphone permission is requested on an explicit capture
attempt; granting it never starts recording automatically. Press again afterward.

The private Mac pilot launcher supplies a native app identity and microphone
purpose string while running its isolated virtual environment. A signed Mac
application must retain that purpose string and appropriate signing/entitlements.
See PyTrainMcp's `doc/mac-voice.md` for the private bundle, model cache and Metal
build instructions. The existing installed PyCab and Deck pilot remain separate.


Microphone capture uses Qt's native input stream and drains audio into bounded
Python storage. It does not pass a Python `QIODevice.writeData` override into the
native capture callback. Release drains the final bytes before stopping; overflow
still discards the utterance. Native regression tests exercise pull-mode capture,
final draining, overflow rejection, and pointer access in Mac preview modes.

## Transcript and processing feedback

The voice bar keeps the final "Heard:" transcript separate from the command
result until the next recording. Newer shared workers distinguish transcription
from command processing and provide separate speech/command times. Older workers
remain supported but do not publish these optional timing fields.

With MCP 0.9.2, ambiguous voice selections open the matching filtered roster.
With MCP 0.9.1 or newer, a failed voice selection blocks
subsequent component controls until a successful voice or GUI selection. This
prevents "Start up" from operating the old engine when a name was misrecognized.
Global HALT remains available. Always verify the displayed engine after selection;
queued commands do not confirm physical execution.

## Programmatic roster search

`cab_selection.request_roster_search("ENGINE", "Union Pacific GP35")` opens the
focused cab's engine roster and seeds its search box. `TRAIN` is also supported.
The method is available on `QtCabGui` handles as well. It returns a concurrent
future that completes after the filter is displayed, not after a row is chosen.
Do not wait on it on the GUI thread. Closing the GUI cancels queued requests;
unsaved editors refuse a request without discarding changes.

Opening the search retains the operating target. Choosing a result publishes the
normal selection notification, so voice follows that selection. Closing without
choosing restores the previous cab scope. The optional MCP adapter uses this
interface for ambiguous engine/train selection; older adapters simply do not call
it. No layout control is sent by a search request.

## Editable searches after voice requests

The shared session opens the roster for both ambiguous and unmatched engine/train
names. A uniquely best nearby spelling can seed a suggested roster filter for
manual selection; otherwise the recognized name is kept so the user can edit it.
“Show my Pacific engines” displays a unique match in the cab. If several engines
match, it opens the roster with “Pacific” in the search box. “List” and “Find”
always open the roster. No display/search request sends a physical control.
A prior failed selection still blocks engine controls until a successful unique
Show/Select or an explicit GUI selection. This routing uses shared MCP 0.9.15.

## Mac microphone capture

The optional voice extra uses sounddevice/PortAudio for Mac push-to-talk, with
16 kHz mono Int16 PCM and host-selected callback blocks. CoreAudio device-parameter
changes are disabled. No microphone stream opens until the user presses to talk;
wait for the Listening cue after the first audio frame. Early release, startup
timeout, callback errors and overflow discard the recording without transcription
or control. Audio remains bounded in memory and is not saved automatically.
Steam Deck and Linux retain the existing Qt capture backend. Recognition and
layout-control authorization remain in the shared MCP session.


## Deck target routing

Application selections support `ENGINE`, `TRAIN`, `SWITCH`, `ROUTE`, and `ACC`.
The Deck first reuses a pane whose committed target matches both scope and ID.
If both match, the focused pane wins. A parent train still displayed while a
Train Link car is active is also reused when the command names that train;
selection returns from the car to its train. For switches, routes, and accessories,
an already open pane of that scope is the next choice. Otherwise, selection
uses the focused pane. A successful request moves focus to the selected pane
and publishes one committed selection; the other pane remains unchanged.

Existing engine/train controls retain their current tab and selected Train Link
car. A matching pane with unsaved changes refuses navigation; the request does
not fall back to another pane. Missing targets are refused as before. Automatic
focus within the application selection commit does not cancel the voice request
that initiated it. Manual focus changes still cancel pending voice work.
Accessory control follow uses the pinned shared MCP adapter. Versions before
0.9.12 retain their existing switch/route/engine/train behavior.
L4/R4 and all other physical bindings are unchanged.


## Active and moving roster requests

“Show active engines” (also “show my active engines” or “list active engines”)
opens the engine roster with a live activity filter: reported startup or a
reported speed above zero. “Show moving engines,” “show at speed engines,” and
“show engines at speed” show only reported speeds above zero. Train equivalents
use the train roster. Requested speed alone does not qualify an entry as moving.
These are PyTrain state reports, not measurements of physical movement.

No equipment is selected automatically and no operating command is sent. On the
Deck, the roster opens in the focused pane and preserves both operating targets.
Membership updates with reported state. An empty result says “No active engines”
or “No moving engines” (or trains). The roster header names the activity filter;
use its clear-search action to return to the ordinary roster. Typing a new name
search or requesting an exact TMCC ID also clears the activity filter.

The optional `request_roster_activity(scope, activity)` application interface
marshals onto Qt like ordinary roster search. The shared MCP session invokes it
without encoding commands in search text or guessing addresses. Older hosts
report that activity filtering is unavailable. This feature requires the MCP
release containing the new activity interface as well as this PyCab update.
