# StevoCab V2 Project Bible

## Status

Concept only.

No hardware purchases are currently planned due to a spending freeze.

Current project focus remains:

- Running trains
- Refining StevoCab V1
- Improving PyTrain integration
- Gathering operational experience
- Discussions with Dave regarding future integration

StevoCab V2 remains a future concept project.

---

# Mission

StevoCab V2 should become a self-contained battery-powered handheld controller for PyTrain and Lionel Legacy locomotives.

Primary goals:

- Internal battery power
- Portable operation
- Reduced size and weight
- Retain successful V1 controls
- Simplified user experience

---

# Lessons Learned From V1

## Control Layout Works

Current controls have proven useful during operation.

Retain:

- EC11 throttle encoder
- Direction button
- HALT button
- Two thumbsticks
- Two thumbstick pushbuttons

Current assumption:

The V1 control layout carries forward largely unchanged.

---

## Dedicated Buttons Matter

Early concern:

- HALT button might be unnecessary
- PWR button might be unnecessary

Actual experience suggests both buttons are valuable.

Current assumption:

Keep both.

Do not sacrifice controls for packaging unless absolutely necessary.

---

## Software Is Proven

StevoCab V1 has demonstrated:

- GPIO support
- ADS1115 integration
- Thumbstick controls
- PyTrain integration
- Multi-engine operation

Current conclusion:

V2 is primarily a packaging problem, not a software problem.

---

# SBC Requirements

## Required

- WiFi
- Linux
- Python
- GPIO
- I²C
- Tkinter
- PyTrain
- 2GB RAM minimum

## Desired

- Low power
- Small size
- Low profile

## Not Required

- Ethernet
- High performance graphics
- Heavy compute capability
- 4K video

---

# Memory Requirements

Observed on StevoCab V1:

```text
PyTrain RSS ~= 900MB
```

Current conclusion:

```text
Minimum:
    2GB RAM

Preferred:
    4GB RAM
```

---

# SBC Candidates

Current shortlist:

- Orange Pi Zero 3
- Radxa Zero 3
- CM4 Lite

Current favorite:

```text
Orange Pi Zero 3
```

Reasons:

- Small
- Low power
- Available with 2GB/4GB RAM
- Good GPIO support
- Cost effective

---

# Thermal Design

Current assumption:

```text
Passive Cooling Only
```

Preferred:

- Existing StevoCab ventilation slots
- Small heatsink if needed

Avoid:

- Fans
- Fan wiring
- Fan noise
- Additional thickness

V2 should assume passive cooling until testing proves otherwise.

---

# Battery Strategy

## Goal

Internal rechargeable battery.

Preferred operating model:

```text
Power Off
    ↓
Charge

Power On
    ↓
Operate From Battery

Power Off
    ↓
Recharge
```

---

## Candidate Battery

Current example:

```text
3.7V LiPo
10000mAh

112 x 65 x 8.8mm
```

Advantages:

- Thin
- Good runtime potential
- Fits inside current enclosure width

Current thinking:

Battery thickness is no longer the primary packaging challenge.

---

# UPS / Power System

## Important Realization

StevoCab may not require a true UPS.

Requirements:

- Charge battery
- Protect battery
- Generate stable 5V output

UPS functionality is considered a bonus.

---

## Candidate Power Board

Current interesting candidate:

```text
NDUP1APA

60 x 18 x 6mm
```

Provides:

- Battery charging
- Boost conversion
- UPS support

Advantages:

- Extremely compact
- Very low profile
- Inexpensive
- Appears suitable for handheld packaging

Open questions:

- Real-world current capability
- Charging while operating
- Reliability
- Actual switchover behavior

---

## Custom UPS Board

Current answer:

```text
No
```

Reasons:

- Unnecessary complexity
- Requires hardware design effort
- Solves a problem not yet proven to exist

Future possibility:

```text
Maybe
```

but only after V2 architecture is better understood.

---

# Mechanical Design

## Primary Constraint

Maximum desirable thickness:

```text
~31mm
```

Current StevoCab internal width:

```text
~80mm
```

---

## Packaging Rule

Prefer:

```text
Longer
```

over:

```text
Thicker
```

A slightly longer controller is acceptable.

A substantially thicker controller is not.

---

## Current Thinking

Avoid vertical stacking:

```text
Display
SBC
UPS
Battery
```

Current preferred concept:

```text
Display

Battery | SBC | UPS

Control Chassis
```

or similar side-by-side layouts.

Design goal:

Components should occupy horizontal space whenever practical.

---

# Control Chassis

The V1 Control Chassis is considered successful.

Current assumption:

```text
Carry forward unchanged.
```

Future changes should be driven by operating experience rather than speculation.

---

# Software Direction

Current state:

StevoCab maintains a local per-engine state database.

Future goal:

Tighter PyTrain integration.

Areas of interest:

- Actual engine speed
- Bell state
- Momentum state
- Engine selection notifications
- Additional engine metadata

Discussion with Dave is ongoing.

---

# Momentum

Potential future feature.

Current status:

```text
Not implemented.
```

Action item:

Understand PyTrain's momentum implementation before designing a StevoCab version.

Avoid creating a parallel momentum system unless necessary.

---
## Packaging Study #4

Current V1 Internal Volume:

    180 x 80 x 31 mm

Current Control Chassis:

    65.9 x 80 x 31.5 mm

Remaining available electronics length:

    ~114 mm

Candidate V2 Electronics Package:

    ~113 mm length

Conclusion:

    V2 electronics nearly consume all
    remaining internal space in the V1
    enclosure.

    A V2 enclosure will likely require
    modest dimensional growth and should
    not assume full compatibility with
    the current V1 packaging.
---
# Candidate V2 Hardware

## Current Packaging Study Components

The following dimensions are based on currently identified candidate components and are being used for packaging studies.

All dimensions are:

```text
Length x Width x Height (mm)
```

### Battery

```text
112 x 60 x 12 mm
```

Description:

```text
3.7V LiPo
10000mAh
```

---

### Display

```text
106 x 68 x 7 mm
```

Description:

```text
Current StevoCab V1 display
```

---

### UPS / Battery Management Board

```text
65 x 13 x 6 mm
```

Description:

```text
NDUP1APA UPS / Charger / Boost Converter
```

Capabilities:

- LiPo charging
- Battery operation
- 5V output
- UPS support

---

### SBC

```text
60 x 30 x 12 mm
```

Description:

```text
Placeholder dimensions representing
Orange Pi Zero 3 class SBC
```

---
## V1 Mechanical Reference

Current V1 enclosure dimensions:

Internal volume:

    180 x 80 x 31 mm

Control chassis:

    65.9 x 80 x 31.5 mm

Notable design features:

- Large centered display opening
- Dedicated control area
- Passive ventilation slots
- Two-piece enclosure design
- Separate Control Chassis™

Current V2 designs assume the overall V1
ergonomics remain largely unchanged.

The V1 enclosure has proven comfortable
during actual train operation and serves
as the baseline for future development.

---
# Packaging Study Results

## Simple Three-Layer Stack

Layers:

```text
Top:
    Display

Middle:
    SBC + UPS

Bottom:
    Battery
```

Bounding box:

```text
113 x 68 x 31 mm
```

### Observations

Pros:

- Nearly fits inside existing V1 enclosure.
- Demonstrates that battery-powered operation is feasible.

Cons:

- Consumes essentially all available interior height.
- Leaves little or no allowance for:
    - wiring
    - standoffs
    - mounting bosses
    - cooling clearance
    - manufacturing tolerances

### Current Conclusion

Battery-powered StevoCab V2 appears mechanically feasible.

The primary challenge is packaging efficiency rather than total component volume.

---

### Packaging Study #5

Current preferred arrangement:

Upper Electronics Section

    Display
        over
    Battery

Lower Electronics Section

    SBC
        over
    UPS

The SBC/UPS assembly is positioned between the
display/battery assembly and the control chassis.

Approximate bounding dimensions:

    140 x 68 x 31 mm

This arrangement:

- Provides airflow between assemblies
- Avoids a full-height electronics stack
- Preserves the existing control chassis concept
- Appears mechanically feasible with currently
  selected candidate components
---
# Mechanical Architecture

## Control Chassis™

Carries:

- Thumbsticks
- Encoder
- Buttons
- ADS1115

Purpose:

Provide a self-contained operator control module.

Current status:

Successfully implemented in StevoCab V1.

---

## Electronics Chassis™ (Proposed)

Carries:

- SBC
- UPS / Power Board
- Battery
- Display Mounting Features

Purpose:

Provide a self-contained electronics module that can be installed into the enclosure independently of the control chassis.

Benefits:

- Cleaner assembly
- Easier maintenance
- Future SBC changes isolated
- Future battery changes isolated
- Better packaging flexibility
---
# Display Requirements

Current Display

    Waveshare 4.3"
    HDMI
    Capacitive Touch

Advantages:

    Proven
    Supported
    Reliable

Disadvantages:

    Active display area is not centered
    within the outer glass dimensions.

Future Display Preference:

    4.3" HDMI
    Capacitive Touch
    Active display area centered
    within display boundaries
---
# Future Display Improvements

Current Waveshare display works well
for StevoCab.

Remaining concern:

    Active viewing area is offset within
    the outer glass dimensions.

Preferred future display:

    4.3"
    HDMI
    Capacitive touch
    Linux-compatible
    Centered active viewing area
---
# Startup Experience

Current V1 startup displays the Linux desktop and
PyTrain initialization process.

Future V2 investigation:

- Faster boot path
- Auto-login
- Kiosk mode
- Appliance-style startup
- Direct launch into PyTrain

Goal:

    Power On
        ↓
    StevoCab Interface

- without exposing the underlying desktop environment.
---
### Wiring Lessons Learned

The V1 wiring harness contributes significantly
to enclosure crowding.

For V2:

- Direct soldered wiring is preferred for fixed connections.
- Silicone insulated wire is preferred over PVC hookup wire.
- Connector count should be minimized.
- Internal wiring volume should be treated as a packaging constraint.

---
## Display Requirements

### Functional Requirements

- HDMI interface
- Capacitive touch
- Linux compatible
- 4.0" to 4.3"

### Mechanical Requirements

Preferred:

- Active viewing area centered left/right within the display glass.
- Symmetric glass margins where possible.

Reason:

A centered display allows symmetric faceplate design and permits mounting screws on both sides of the display opening.

The current StevoCab V1 display offset reduces available structure on one side of the faceplate and prevents use of a symmetric mounting arrangement.

---
## Packaging Study #6

Current optimized arrangement:

Battery
Display
SBC
UPS

with minimized vertical spacing and
improved component placement.

Bounding volume:

    146 x 68 x 22 mm

Estimated assembled enclosure thickness:

    ~27 mm external

Compared to Packaging Study #5:

    +6 mm length
    -9 mm height

Conclusion:

    Significant thickness reduction is
    achievable through component placement
    optimization without changing major
    hardware selections.
    
---
## Packaging Observation

A preliminary Tinkercad study indicates the
existing StevoCab1 Control Chassis™ can be
translated approximately 10 mm downward in
the Z axis while maintaining apparent control
clearance.

This suggests the current Control Chassis™
height may be larger than strictly necessary.

Future investigation:

- Determine minimum practical thumbstick depth.
- Determine minimum encoder depth.
- Determine minimum button depth.
- Design a dedicated StevoCab V2 Control Chassis™
  optimized for reduced enclosure thickness.
  
---
# Architectural Principle

StevoCab should remain a hardware control surface.

Whenever practical, locomotive behavior should be delegated to PyTrain.

Examples:

- Momentum
- Engine Labor
- Diesel RPM
- Sound synchronization
- Engine state tracking

Avoid duplicating PyTrain functionality inside StevoCab unless no suitable PyTrain interface exists.

Goal:

    StevoCab provides operator intent.

    PyTrain provides locomotive behavior.

---

# V2 Success Criteria

A successful V2 should:

- Operate wirelessly
- Run for several hours on battery
- Remain under ~31mm thick
- Retain current hardware controls
- Feel more like a train controller than a Raspberry Pi project

---

# Current V2 Vision

```text
Orange Pi Zero 3
       +
Flat LiPo Battery
       +
Small Power Management Board
       +
Waveshare 4.3" capacitive touch hdmi display
       +
Existing Control Chassis
       +
Passive Cooling
```

Battery-powered operation appears technically feasible.

The primary remaining challenge is mechanical packaging rather than software development.

## StevoCab 2.0: Single-Board Computer Selection

### Status: Under Evaluation

StevoCab 2.0 will replace the Raspberry Pi 4 used in StevoCab 1.0
with a smaller, potentially more power-efficient SBC suitable for
battery-powered operation.

Three candidate boards have been identified:

1. Radxa Zero 3W
2. Orange Pi Zero 2W
3. Radxa Zero 2 Pro

### Hardware Comparison

| Feature | Radxa Zero 3W | Orange Pi Zero 2W | Radxa Zero 2 Pro |
|---------|---------------|-------------------|------------------|
| SoC | Rockchip RK3566 | Allwinner H618 | Amlogic A311D |
| CPU | 4x Cortex-A55 | 4x Cortex-A53 | 4x A73 + 2x A53 |
| Clock | 1.6 GHz | 1.5 GHz | 2.2/1.8 GHz |
| RAM | 1/2/4/8 GB | 1/1.5/2/4 GB | 4 GB |
| GPU | Mali G52 2EE | Mali G31 MP2 | Mali G52 MP4 |
| eMMC | Optional, up to 64 GB | None | Available |
| Wi-Fi | Wi-Fi 6 | Wi-Fi 5 | Wi-Fi 5 |
| Bluetooth | 5.4 | 5.0 | 5.0 |
| USB 3.0 | Yes | No | Yes |
| HDMI | Micro HDMI | Mini HDMI | Micro HDMI |
| GPIO Header | 40-pin | 40-pin | 40-pin |
| Dimensions | 65 x 30 mm | 65 x 30 mm | 65 x 36 mm |
| Supply | 5V/2A | 5V/2A | 5V/>2A |

Supply ratings represent recommended power supply capabilities,
not measured operating consumption.

### Selection Criteria

The following requirements are considered critical:

- Reliable operation of PyTrain and PyCab-Qt.
- Python 3 compatibility.
- Qt touchscreen display support.
- GPIO support for rotary encoder and pushbuttons.
- I2C support for the ADS1115 ADC.
- Reliable Wi-Fi connectivity.
- Compact physical dimensions.
- Support for graceful shutdown and recovery.

Additional desirable characteristics:

- Low idle and operating power consumption.
- Onboard eMMC storage.
- Minimal cooling requirements.
- Good Linux kernel and driver support.
- Long-term availability.

### Current Preferred Candidate: Radxa Zero 3W

The Radxa Zero 3W is currently the leading candidate.

Advantages:

- Compact 65 x 30 mm form factor.
- Rockchip RK3566 quad-core Cortex-A55 processor.
- Up to 8 GB RAM.
- Optional onboard eMMC.
- Wi-Fi 6 and Bluetooth 5.4.
- USB 3.0 host interface.
- Linux GPIO support through libgpiod.

A configuration with 4 GB RAM and 32 GB eMMC is proposed
for initial evaluation.

This is a preliminary preference, not a final hardware decision.

### Software Compatibility Risks

StevoCab 1.0 currently uses:

    gpiozero.RotaryEncoder
    gpiozero.Button
    board
    busio
    adafruit_ads1x15

These libraries must be validated on the selected SBC.

A 40-pin GPIO header does not guarantee Raspberry Pi software
or pin-numbering compatibility.

The GPIO and I2C implementations may require adaptation.

The existing StevoCab hardware-control logic should remain
independent of the selected SBC wherever practical.

### Battery Power Considerations

Actual power consumption must be measured under representative
operating conditions:

1. Linux idle.
2. PyCab-Qt running.
3. Touchscreen active.
4. Wi-Fi connected.
5. Continuous GPIO and ADS1115 polling.

Measurements should include average current, peak current,
operating temperature, and estimated battery runtime.

Published power supply recommendations must not be treated
as actual operating consumption.

### Required Bench Tests

Before final board selection:

- [ ] Boot a supported Linux distribution.
- [ ] Install Python and PyTrain.
- [ ] Launch PyCab-Qt successfully.
- [ ] Verify touchscreen operation.
- [ ] Verify EC11 rotary encoder input.
- [ ] Verify GPIO pushbuttons.
- [ ] Verify ADS1115 I2C communication.
- [ ] Verify Wi-Fi connectivity to PyTrain server.
- [ ] Test StevoDefib recovery functionality.
- [ ] Measure idle and operating power consumption.
- [ ] Verify graceful shutdown and restart.
- [ ] Evaluate thermal behavior inside an enclosure.

### Preliminary Ranking

1. **Radxa Zero 3W**
   Preferred balance of performance, size, storage, and features.

2. **Orange Pi Zero 2W**
   Strong alternative, particularly if power consumption or
   Linux compatibility proves superior.

3. **Radxa Zero 2 Pro**
   Highest CPU performance, but larger and potentially less
   suitable for a compact battery-powered controller.

### Decision

**OPEN**

No SBC has been formally selected for StevoCab 2.0.

Final selection depends on successful software compatibility
testing, measured power consumption, and mechanical integration.

### References

- Radxa Zero 3W:
  https://radxa.com/products/zeros/zero3w/

- Radxa Zero 2 Pro:
  https://radxa.com/products/zeros/zero2pro/

- Orange Pi Zero 2W:
  http://www.orangepi.org/html/hardWare/computerAndMicrocontrollers/details/Orange-Pi-Zero-2W.html

- Radxa Zero 3 documentation:
  https://docs.radxa.com/en/zero/zero3
