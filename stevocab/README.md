# StevoCab

StevoCab is a handheld physical controller for PyTrain and Lionel Legacy locomotives.

The goal is to provide CAB-2 style operation using dedicated hardware controls instead of relying solely on the touchscreen interface.

Current hardware includes:

- EC11 rotary encoder
- Direction button
- HALT button
- Two analog thumbsticks
- Two thumbstick pushbuttons
- ADS1115 analog-to-digital converter
- Waveshare 4.3" capacitive touch screen
- Raspberry Pi 4 with 2GB memory running PyTrain
- Powered by an external USBC 10KmAh 5V3A Anker Power Bank

StevoCab operates alongside the PyTrain EngineGui and always controls whichever locomotive is currently selected in the GUI.

---

# Controls

## EC11 Encoder

### Rotate Clockwise

Increase speed by one step.

### Rotate Counter-Clockwise

Decrease speed by one step.

### Press

Sets speed to zero and toggles locomotive direction.

---

## HALT Button

Issues a layout-wide HALT command.

Equivalent to pressing the HALT button in PyTrain.

---

## Left Thumbstick

### Up

BOOST

Repeated BOOST_SPEED commands are sent while held.

### Down

BRAKE

Repeated BRAKE_SPEED commands are sent while held.

### Left / Right

Currently reserved for future use.

### Pushbutton

STOP TRAIN

Sets speed of the currently selected locomotive to zero.

---

## Right Thumbstick

### Up

Bell control.

Short push:

```text
Bell Ding
```

Long push (1 second or greater):

```text
Bell On
Bell Off
```

### Down

Quilling whistle.

Provides proportional whistle control using Legacy quilling horn commands.

### Left

Rear Coupler

### Right

Front Coupler

### Pushbutton

Grade crossing whistle sequence:

```text
LONG
LONG
SHORT
LONG
```

---

# Shutdown

To shutdown Linux:

```text
Press and hold both thumbstick buttons
for one second.
```

This prevents accidental shutdown during normal operation.

---

# Thumbstick Processing

Both thumbsticks are processed through a normalization layer.

Features include:

- Deadband around center position
- Axis dominance filtering
- Diagonal movement suppression

This helps eliminate:

- ADC noise
- Thumbstick drift
- Unintended diagonal commands

---

# Multi-Locomotive Support

StevoCab follows the locomotive currently selected in PyTrain.

A temporary local engine database tracks state for each discovered locomotive:

- Speed
- Bell state
- Quilling state
- Boost/brake timers
- Crossing whistle state
- Coupler state

This prevents one locomotive's speed setting from being inherited by another locomotive when switching selections.

Future versions may integrate directly with PyTrain's internal locomotive state tracking.

---

# Hardware Layout

## ADS1115 Channel Assignment

```text
A0 = Thumb1 Up/Down
A1 = Thumb1 Left/Right

A2 = Thumb2 Up/Down
A3 = Thumb2 Left/Right
```

## GPIO Assignment

```text
GPIO17 = Encoder A
GPIO27 = Encoder B

GPIO22 = Direction Button
GPIO23 = HALT Button

GPIO24 = Left Thumb Button
GPIO25 = Right Thumb Button
```

---

# Project Status

StevoCab is a working prototype and is currently in alpha testing.

Most primary Legacy locomotive functions are operational through the hardware controls, but both the hardware and software are still evolving. Control mappings, state management, enclosure design, and PyTrain integration are expected to continue changing as real-world operating experience is gained.

The current goal is proving the overall concept and refining the operator experience rather than delivering a finished product.
