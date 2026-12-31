#
# PyTrain: a library for controlling Lionel Legacy engines, trains, switches, and accessories.
#
# Copyright (c) 2024-2026 Dave Swindell <pytraininfo.gmail.com>
#
# SPDX-FileCopyrightText: 2024-2026 Dave Swindell <pytraininfo.gmail.com>
# SPDX-License-Identifier: LGPL-3.0-only
#
import logging
import os
from pytrain import *
from threading import Thread
from time import sleep
import subprocess
import sys
from pathlib import Path
from pytrain_ui import cab_selection
from pytrain.protocol.constants import ControlType

# PyCab loads this file via runpy; ensure local modules are importable.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from stevocab_config import read_throttle_mode

#
# StevoCab controls
#


def stevocab_thread(logger):
    from gpiozero import RotaryEncoder, Button

    import board
    import busio

    from adafruit_ads1x15.ads1115 import ADS1115
    from adafruit_ads1x15.analog_in import AnalogIn
    from time import monotonic

    class AxisAction:
        def __init__(self, on_activate, on_release):
            self.active = False
            self.on_activate = on_activate
            self.on_release = on_release

        def update(self, engaged):
            if engaged != self.active:
                self.active = engaged
                if engaged:
                    self.on_activate()
                else:
                    self.on_release()

    #
    # Engine database (temporary) to locally cache
    # speed and other state when controlling multiple
    # locos
    #
    class StevoCabEngineState:
        def __init__(self, tmcc_id):
            self.tmcc_id = tmcc_id

            self.pending_target_speed = 0
            self.speed_pending = 0
            self.last_throttle_activity = 0

            self.crossing_active = False

            self.last_quill = -1
            self.last_quill_send = 0

            self.boost_active = False
            self.brake_active = False

            self.last_boost_send = 0
            self.last_brake_send = 0

            self.bell_on = False
            self.bell_active = False
            self.bell_press_time = None

            self.last_coupler_zone = 0

    throttle_mode = read_throttle_mode()
    logger.info("StevoCab throttle mode: %s", throttle_mode)

    engine_db = {}
    last_unsupported_notice = 0.0

    def current_engine_state():
        selection = cab_selection.current

        if selection.scope != CommandScope.ENGINE or selection.tmcc_id is None:
            return None

        tmcc_id = selection.tmcc_id

        if tmcc_id not in engine_db:
            engine_db[tmcc_id] = StevoCabEngineState(tmcc_id)
            logger.info("Discovered engine %s", tmcc_id)

        return engine_db[tmcc_id]

    def tmcc1_selected():
        return pytrain_state is not None and pytrain_state.control_type == 1

    def allow_throttle_control():
        if tmcc1_selected():
            return True
        return allow_engine_control()

    def send_absolute_speed(tmcc_id, speed):
        command = TMCC1EngineCommandEnum if tmcc1_selected() else TMCC2EngineCommandEnum
        CommandReq(command.ABSOLUTE_SPEED, tmcc_id, speed).send()

    def allow_engine_control_on_selection(engine_state):
        if engine_state is None:
            return False
        kind = engine_state.control_type
        return kind is None or ControlType.by_value(kind).is_legacy

    def allow_engine_control():
        nonlocal last_unsupported_notice
        if pytrain_state is None:
            return False
        control_type = pytrain_state.control_type
        if control_type is None:
            return True  # Match PyCab's default to Legacy.
        if ControlType.by_value(control_type).is_legacy:
            return True
        now = monotonic()
        if now - last_unsupported_notice >= 2.0:
            show_hud_message("TMCC1 NOT SUPPORTED YET")
            last_unsupported_notice = now
        return False

    #
    # EC11 Rotary Encoder
    #

    encoder = RotaryEncoder(17, 27, wrap=False, threshold_steps=(0, 1))

    dir_btn = Button(22, pull_up=True, bounce_time=0.1)

    #
    # HALT Button
    #

    # XXX StevoDefib owns the red halt button now!
    # halt_btn = Button(23, pull_up=True, bounce_time=0.1)

    #
    # Thumbstick Buttons
    #

    thumb1_btn = Button(24, pull_up=True, bounce_time=0.1, hold_time=1.0)

    thumb2_btn = Button(25, hold_time=1.0)

    #
    # ADS1115
    #

    i2c = busio.I2C(board.SCL, board.SDA)

    ads = ADS1115(i2c)

    thumb1_updown = AnalogIn(ads, 0)
    thumb1_leftright = AnalogIn(ads, 1)

    thumb2_updown = AnalogIn(ads, 2)
    thumb2_leftright = AnalogIn(ads, 3)

    # Throttle HUD is a persistent child of PyCab, not a service.
    hud_process = None

    def start_hud():
        nonlocal hud_process

        if hud_process is not None and hud_process.poll() is None:
            return

        try:
            hud_process = subprocess.Popen(
                [sys.executable, str(Path(__file__).with_name("stevohud.py"))],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            os.set_blocking(hud_process.stdin.fileno(), False)
        except OSError as exc:
            logger.warning("StevoHUD launch failed: %s", exc)
            hud_process = None

    def show_throttle_target(target):
        start_hud()

        if hud_process is not None and hud_process.poll() is None:
            try:
                os.write(hud_process.stdin.fileno(), f"{target}\n".encode())
            except (BrokenPipeError, BlockingIOError, OSError, ValueError):
                pass

    def show_hud_message(message):
        start_hud()
        if hud_process is not None and hud_process.poll() is None:
            try:
                os.write(hud_process.stdin.fileno(), f"MSG:{message}\n".encode())
            except (BrokenPipeError, BlockingIOError, OSError, ValueError):
                pass

    # Start HUD hidden, ready for throttle input.
    start_hud()

    #
    # Rotary callbacks
    #

    def speed_changed():
        if not allow_throttle_control():
            encoder.steps = 0
            return

        state = current_engine_state()
        if state is None:
            return

        # Sync on a new ramp, or after an idle interval in absolute mode.
        if (
            (throttle_mode == "ramp" and not state.speed_pending)
            or (throttle_mode == "absolute" and monotonic() - state.last_throttle_activity > 0.3)
        ) and pytrain_state is not None:
            state.pending_target_speed = pytrain_state.target_speed or 0

        val = encoder.value

        if val > 0:
            state.pending_target_speed = min(31 if tmcc1_selected() else 199, state.pending_target_speed + 1)

        elif val < 0:
            state.pending_target_speed = max(0, state.pending_target_speed - 1)

        else:
            return

        encoder.steps = 0

        state.last_throttle_activity = monotonic()
        if throttle_mode == "absolute":
            state.speed_pending = False
            logger.info("ABSOLUTE_SPEED=%s TMCC_ID=%s", state.pending_target_speed, state.tmcc_id)
            send_absolute_speed(state.tmcc_id, state.pending_target_speed)
        else:
            state.speed_pending = True
            logger.info("PENDING SPEED=%s TMCC_ID=%s", state.pending_target_speed, state.tmcc_id)
            show_throttle_target(state.pending_target_speed)

    def toggle_direction():
        if not allow_throttle_control():
            return

        state = current_engine_state()

        if state is None or pytrain_state is None:
            return

        command = TMCC1EngineCommandEnum if tmcc1_selected() else TMCC2EngineCommandEnum
        if getattr(pytrain_state.direction, "name", None) == "FORWARD_DIRECTION":
            new_dir = command.REVERSE_DIRECTION
        else:
            new_dir = command.FORWARD_DIRECTION

        # Cancel pending throttle changes
        state.pending_target_speed = 0
        state.speed_pending = False

        # Stop locomotive before changing direction
        send_absolute_speed(state.tmcc_id, 0)

        CommandReq(new_dir, state.tmcc_id).send()

        logger.info("ENGINE %s: %s", state.tmcc_id, new_dir.name)

    """
    XXX StevoDefib owns the red halt button now!
    def halt():
        from pytrain import CommandReq, TMCC1HaltCommandEnum

        logger.info("HALT")
        CommandReq(TMCC1HaltCommandEnum.HALT).send()
    """

    def maybe_shutdown():

        if thumb1_btn.is_held and thumb2_btn.is_held:
            logger.info("SHUTDOWN")

            subprocess.run(["sudo", "shutdown", "-h", "now"], check=False)

    def stop_train():

        #
        # Ignore if both thumbs are pressed;
        # shutdown logic owns that gesture.
        #
        if thumb2_btn.is_pressed:
            return

        if not allow_throttle_control():
            return

        state = current_engine_state()
        if state is None:
            return
        state.pending_target_speed = 0
        state.speed_pending = False
        logger.info("STOP TMCC_ID=%s", state.tmcc_id)
        send_absolute_speed(state.tmcc_id, 0)

    def send_quill(quill, tmcc_id):
        from pytrain import CommandReq, TMCC2EngineCommandEnum

        logger.info("QUILLING_HORN=%s TMCC_ID=%s", quill, tmcc_id)
        CommandReq(TMCC2EngineCommandEnum.QUILLING_HORN, tmcc_id, quill).send()

    def crossing_whistle():
        if thumb1_btn.is_pressed:
            return

        if tmcc1_selected():
            show_hud_message("Not supported with TMCC1 Locos")
            return

        if not allow_engine_control():
            return

        state = current_engine_state()
        if state is None:
            return

        logger.info("GRADE_CROSTTING_SEQ TMCC_ID=%s", state.tmcc_id)
        CommandReq.send_request(SequenceCommandEnum.GRADE_CROSSING_SEQ, state.tmcc_id, 0, CommandScope.ENGINE)

    def process_bell(t2_ud, state):
        tmcc1 = tmcc1_selected()

        if t2_ud < STICK_CENTER:
            return

        #
        # Active whenever stick is up of center.
        #
        active = t2_ud > STICK_CENTER

        #
        # Rising edge
        #
        if active and not state.bell_active:
            state.bell_active = True
            state.bell_press_time = monotonic()
            return

        #
        # Falling edge (back to center)
        #
        if not active and state.bell_active:
            state.bell_active = False

            duration = monotonic() - state.bell_press_time
            state.bell_press_time = None

            #
            # Short push => Ding
            #
            if duration < 1.0:
                logger.info("BELL_DING TMCC_ID=%s", state.tmcc_id)
                command = TMCC1EngineCommandEnum if tmcc1 else TMCC2EngineCommandEnum
                CommandReq(command.RING_BELL, state.tmcc_id).send()

            #
            # Long push => Toggle Bell
            #
            else:
                state.bell_on = not state.bell_on

                if state.bell_on:
                    logger.info("BELL_ON TMCC_ID=%s", state.tmcc_id)
                    if tmcc1:
                        CommandReq(TMCC1EngineCommandEnum.RING_BELL, state.tmcc_id).send()
                    else:
                        CommandReq(TMCC2EngineCommandEnum.BELL_ON, state.tmcc_id).send()

                else:
                    logger.info("BELL_OFF TMCC_ID=%s", state.tmcc_id)
                    if tmcc1:
                        CommandReq(TMCC1EngineCommandEnum.RING_BELL, state.tmcc_id).send()
                    else:
                        CommandReq(TMCC2EngineCommandEnum.BELL_OFF, state.tmcc_id).send()

    def process_quilling(t2_ud, state):
        if tmcc1_selected():
            if t2_ud >= STICK_CENTER:
                state.last_quill = 0
                return
            if state.crossing_active:
                return
            now = monotonic()
            if state.last_quill != 1 or now - state.last_quill_send >= 0.1:
                logger.info("BLOW_HORN_ONE TMCC_ID=%s", state.tmcc_id)
                CommandReq(TMCC1EngineCommandEnum.BLOW_HORN_ONE, state.tmcc_id).send()
                state.last_quill_send = now
            state.last_quill = 1
            return

        QUILL_MAP = [
            (12000, 1),
            (11000, 2),
            (10000, 3),
            (9000, 4),
            (8000, 5),
            (7000, 6),
            (6000, 7),
            (5000, 8),
            (4000, 9),
            (3000, 10),
            (2500, 11),
            (2000, 12),
            (1500, 13),
            (1000, 14),
            (0, 15),
        ]

        if t2_ud > STICK_CENTER:
            return

        if state.crossing_active:
            return

        if t2_ud == STICK_CENTER:
            quill = 0
        else:
            quill = 15
            for threshold, q in QUILL_MAP:
                if t2_ud >= threshold:
                    quill = q
                    break

        now = monotonic()

        if quill != state.last_quill or (
            quill > 0 and now - state.last_quill_send >= 0.5
        ):
            send_quill(quill, state.tmcc_id)
            state.last_quill_send = now

        state.last_quill = quill

    REAR_COUPLER_THRESHOLD = 6000
    FRONT_COUPLER_THRESHOLD = 20000

    def process_coupler(t2_lr, state):
        command = TMCC1EngineCommandEnum if tmcc1_selected() else TMCC2EngineCommandEnum

        #
        # Zones:
        #
        # -1 = REAR (left of center)
        #  0 = CENTER
        #  1 = FRONT (right of center)
        #

        if t2_lr <= REAR_COUPLER_THRESHOLD:
            zone = -1

        elif t2_lr >= FRONT_COUPLER_THRESHOLD:
            zone = 1

        else:
            zone = 0

        #
        # Fire only when entering the zone
        #

        if zone is not state.last_coupler_zone:
            if zone == -1:
                logger.info("REAR_COUPLER TMCC_ID=%s", state.tmcc_id)
                CommandReq(command.REAR_COUPLER, state.tmcc_id).send()

            elif zone == 1:
                logger.info("FRONT_COUPLER TMCC_ID=%s", state.tmcc_id)
                CommandReq(command.FRONT_COUPLER, state.tmcc_id).send()

        state.last_coupler_zone = zone

    BOOST_PERIOD = 0.30
    BOOST_THRESHOLD = 20000
    BRAKE_THRESHOLD = 6000

    def process_boost_brake(t1_ud, state):

        state.boost_active = False
        state.brake_active = False

        if t1_ud >= BOOST_THRESHOLD:
            state.boost_active = True

        elif t1_ud <= BRAKE_THRESHOLD:
            state.brake_active = True

    STICK_CENTER = 13000
    STICK_DEADBAND = 500
    AXIS_RATIO = 1.5

    def normalize_stick(ud, lr):

        d_ud = abs(ud - STICK_CENTER)
        d_lr = abs(lr - STICK_CENTER)

        #
        # Apply deadband
        #

        if d_ud <= STICK_DEADBAND:
            ud = STICK_CENTER
            d_ud = 0

        if d_lr <= STICK_DEADBAND:
            lr = STICK_CENTER
            d_lr = 0

        #
        # Axis dominance
        #

        if d_ud > (d_lr * AXIS_RATIO):
            #
            # up/down wins
            #
            lr = STICK_CENTER

        elif d_lr > (d_ud * AXIS_RATIO):
            #
            # left/right wins
            #
            ud = STICK_CENTER

        else:
            #
            # Diagonal / ambiguous
            #
            ud = STICK_CENTER
            lr = STICK_CENTER

        return ud, lr

    HELP_LEFT_THRESHOLD = 6000
    STATUS_RIGHT_THRESHOLD = 20000

    # Latched Help / Status panels: activate to toggle, release does nothing.
    status_process = None
    help_process = None

    def stop_panel(proc):
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        return None

    def launch_panel(filename, name):
        script = Path(__file__).with_name(filename)
        try:
            proc = subprocess.Popen(
                [sys.executable, str(script)],
                stdin=subprocess.DEVNULL,
            )
            logger.info("%s: ACTIVATED pid=%s", name, proc.pid)
            return proc
        except OSError:
            logger.exception("%s: launch failed", name)
            return None

    def status_activated():
        nonlocal status_process, help_process
        if status_process is not None and status_process.poll() is None:
            status_process = stop_panel(status_process)
            logger.info("StevoStatus: CLOSED")
            return
        status_process = None
        help_process = stop_panel(help_process)
        status_process = launch_panel("stevostatus.py", "StevoStatus")

    def help_activated():
        nonlocal status_process, help_process
        if help_process is not None and help_process.poll() is None:
            help_process = stop_panel(help_process)
            logger.info("StevoHelp: CLOSED")
            return
        help_process = None
        status_process = stop_panel(status_process)
        help_process = launch_panel("stevohelp.py", "StevoHelp")

    status_action = AxisAction(
        on_activate=status_activated,
        on_release=lambda: None,
    )
    help_action = AxisAction(
        on_activate=help_activated,
        on_release=lambda: None,
    )
    pytrain_state = None

    def engine_changed(selection):
        nonlocal pytrain_state

        pytrain_state = None

        if selection.scope != CommandScope.ENGINE or selection.tmcc_id is None:
            return

        pytrain_state = selection.state

        if pytrain_state is None:
            return

        state = current_engine_state()

        if state is None:
            return

        if not allow_engine_control_on_selection(pytrain_state):
            state.speed_pending = False

        if not state.speed_pending:
            state.pending_target_speed = pytrain_state.target_speed or 0

        logger.info("StevoCab: TMCC_ID=%s TARGET SPEED=%s", state.tmcc_id, state.pending_target_speed)

    cab_selection.subscribe(engine_changed)
    engine_changed(cab_selection.current)

    #
    # Wire callbacks
    #

    encoder.when_rotated = speed_changed

    dir_btn.when_pressed = toggle_direction

    # XXX StevoDefib owns the red halt button now!
    # halt_btn.when_pressed = halt

    logger.info("StevoCab controls initialized")

    thumb1_btn.when_held = maybe_shutdown
    thumb1_btn.when_pressed = stop_train

    thumb2_btn.when_held = maybe_shutdown
    thumb2_btn.when_pressed = crossing_whistle

    #
    # Thumbstick polling loop
    #

    while True:
        from pytrain import CommandReq, TMCC2EngineCommandEnum, SequenceCommandEnum

        if pytrain_state is not None:
            # Live PyTrain state is available here.
            pass

        state = current_engine_state()
        if state is not None:
            #
            # ud == up/down == thumb stick up/down axis
            # lr == left_right == thumb stick left/right axis
            #
            try:
                t1_ud, t1_lr = normalize_stick(
                    thumb1_updown.value,
                    thumb1_leftright.value
                )
                t2_ud, t2_lr = normalize_stick(
                    thumb2_updown.value,
                    thumb2_leftright.value
                )

            except OSError as exc:
                logger.warning("ADS1115 I2C read failed: %s", exc)
                state.boost_active = False
                state.brake_active = False
                sleep(0.1)
                continue

            help_action.update(t1_lr <= HELP_LEFT_THRESHOLD)
            status_action.update(t1_lr >= STATUS_RIGHT_THRESHOLD)

            # Help/Status remain available for every engine type.
            if not allow_engine_control_on_selection(pytrain_state):
                if not allow_throttle_control():
                    state.speed_pending = False
                if tmcc1_selected():
                    process_boost_brake(t1_ud, state)
                    process_coupler(t2_lr, state)
                    process_bell(t2_ud, state)
                    process_quilling(t2_ud, state)
                else:
                    state.boost_active = False
                    state.brake_active = False
                if ((t2_lr != STICK_CENTER and not tmcc1_selected())
                        or (t1_ud != STICK_CENTER and not tmcc1_selected())):
                    allow_engine_control()  # Rate-limited HUD warning.
            else:
                process_quilling(t2_ud, state)
                process_bell(t2_ud, state)
                process_coupler(t2_lr, state)
                process_boost_brake(t1_ud, state)

            now = monotonic()
            boost_enum = TMCC1EngineCommandEnum if tmcc1_selected() else TMCC2EngineCommandEnum

            if state.boost_active and now - state.last_boost_send > BOOST_PERIOD:
                logger.info("BOOST_SPEED TMCC_ID=%s", state.tmcc_id)
                CommandReq(boost_enum.BOOST_SPEED, state.tmcc_id).send()
                state.last_boost_send = now

            if state.brake_active and now - state.last_brake_send > BOOST_PERIOD:
                logger.info("BRAKE_SPEED TMCC_ID=%s", state.tmcc_id)
                CommandReq(boost_enum.BRAKE_SPEED, state.tmcc_id).send()
                state.last_brake_send = now

        for state in list(engine_db.values()):
            if not state.speed_pending:
                continue
            if throttle_mode == "ramp" and monotonic() - state.last_throttle_activity >= 0.150:
                state.speed_pending = False

                logger.info("RAMP_SPEED=%s TMCC_ID=%s", state.pending_target_speed, state.tmcc_id)

                CommandReq.send_request(
                    SequenceCommandEnum.RAMP_SPEED_SEQ, state.tmcc_id, state.pending_target_speed, CommandScope.ENGINE
                )
                if hud_process is not None and hud_process.poll() is None:
                    try:
                        os.write(hud_process.stdin.fileno(), b"HIDE\n")
                    except (BrokenPipeError, BlockingIOError, OSError, ValueError):
                        pass

        sleep(0.05)


#
# Existing code
#
logger = logging.getLogger(__name__)

#
# Start StevoCab thread
#

Thread(
    target=stevocab_thread,
    args=(logger,),
    daemon=True,
    name="StevoCab",
).start()
