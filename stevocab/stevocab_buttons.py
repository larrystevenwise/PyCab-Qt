#
# PyTrain: a library for controlling Lionel Legacy engines, trains, switches, and accessories.
#
# Copyright (c) 2024-2026 Dave Swindell <pytraininfo.gmail.com>
#
# SPDX-FileCopyrightText: 2024-2026 Dave Swindell <pytraininfo.gmail.com>
# SPDX-License-Identifier: LGPL-3.0-only
#
import logging
from pytrain import *
from threading import Thread
from time import sleep
import subprocess
import sys
from pathlib import Path
from pytrain_ui import cab_selection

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

    engine_db = {}

    def current_engine_state():
        selection = cab_selection.current

        if selection.scope != CommandScope.ENGINE or selection.tmcc_id is None:
            return None

        tmcc_id = selection.tmcc_id

        if tmcc_id not in engine_db:
            engine_db[tmcc_id] = StevoCabEngineState(tmcc_id)
            logger.info("Discovered engine %s", tmcc_id)

        return engine_db[tmcc_id]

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

    #
    # Rotary callbacks
    #

    def speed_changed():

        state = current_engine_state()
        if state is None:
            return

        # Sync with PyTrain before starting a new throttle adjustment
        if not state.speed_pending and pytrain_state is not None:
            state.pending_target_speed = pytrain_state.target_speed or 0

        val = encoder.value

        if val > 0:
            state.pending_target_speed = min(199, state.pending_target_speed + 1)

        elif val < 0:
            state.pending_target_speed = max(0, state.pending_target_speed - 1)

        else:
            return

        encoder.steps = 0

        state.last_throttle_activity = monotonic()
        state.speed_pending = True

        logger.info("PENDING SPEED=%s TMCC_ID=%s", state.pending_target_speed, state.tmcc_id)

    def toggle_direction():
        from pytrain import CommandReq, TMCC2EngineCommandEnum

        state = current_engine_state()

        if state is None or pytrain_state is None:
            return

        # Determine opposite direction
        if pytrain_state.direction == TMCC2EngineCommandEnum.FORWARD_DIRECTION:
            new_dir = TMCC2EngineCommandEnum.REVERSE_DIRECTION
        else:
            new_dir = TMCC2EngineCommandEnum.FORWARD_DIRECTION

        # Cancel pending throttle changes
        state.pending_target_speed = 0
        state.speed_pending = False

        # Stop locomotive before changing direction
        CommandReq(TMCC2EngineCommandEnum.ABSOLUTE_SPEED, state.tmcc_id, 0).send()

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
        from pytrain import CommandReq, TMCC2EngineCommandEnum

        #
        # Ignore if both thumbs are pressed;
        # shutdown logic owns that gesture.
        #
        if thumb2_btn.is_pressed:
            return

        state = current_engine_state()
        if state is None:
            return
        state.pending_target_speed = 0
        state.speed_pending = False
        logger.info("STOP TMCC_ID=%s", state.tmcc_id)
        CommandReq(TMCC2EngineCommandEnum.ABSOLUTE_SPEED, state.tmcc_id, state.pending_target_speed).send()

    def send_quill(quill, tmcc_id):
        from pytrain import CommandReq, TMCC2EngineCommandEnum

        logger.info("QUILLING_HORN=%s TMCC_ID=%s", quill, tmcc_id)
        CommandReq(TMCC2EngineCommandEnum.QUILLING_HORN, tmcc_id, quill).send()

    def crossing_whistle():
        if thumb1_btn.is_pressed:
            return

        state = current_engine_state()
        if state is None:
            return

        logger.info("GRADE_CROSTTING_SEQ TMCC_ID=%s", state.tmcc_id)
        CommandReq.send_request(SequenceCommandEnum.GRADE_CROSSING_SEQ, state.tmcc_id, 0, CommandScope.ENGINE)

    def process_bell(t2_ud, state):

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
                CommandReq(TMCC2EngineCommandEnum.RING_BELL, state.tmcc_id).send()

            #
            # Long push => Toggle Bell
            #
            else:
                state.bell_on = not state.bell_on

                if state.bell_on:
                    logger.info("BELL_ON TMCC_ID=%s", state.tmcc_id)
                    CommandReq(TMCC2EngineCommandEnum.BELL_ON, state.tmcc_id).send()

                else:
                    logger.info("BELL_OFF TMCC_ID=%s", state.tmcc_id)
                    CommandReq(TMCC2EngineCommandEnum.BELL_OFF, state.tmcc_id).send()

    def process_quilling(t2_ud, state):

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
        from pytrain import CommandReq, TMCC2EngineCommandEnum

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
                CommandReq(TMCC2EngineCommandEnum.REAR_COUPLER, state.tmcc_id).send()

            elif zone == 1:
                logger.info("FRONT_COUPLER TMCC_ID=%s", state.tmcc_id)
                CommandReq(TMCC2EngineCommandEnum.FRONT_COUPLER, state.tmcc_id).send()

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

    status_process = None

    def status_activated():
        nonlocal status_process

        if status_process is not None:
            if status_process.poll() is None:
                return
            status_process = None

        script = Path(__file__).with_name("stevostatus.py")

        try:
            status_process = subprocess.Popen(
                [sys.executable, str(script)],
                stdin=subprocess.DEVNULL,
            )
            logger.info("StevoStatus: ACTIVATED pid=%s", status_process.pid)
        except OSError:
            logger.exception("StevoStatus: launch failed")

    def status_released():
        nonlocal status_process

        if status_process is None:
            return

        if status_process.poll() is None:
            status_process.terminate()
            try:
                status_process.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                status_process.kill()
                status_process.wait()

        status_process = None
        logger.info("StevoStatus: RELEASED")

    status_action = AxisAction(
        on_activate=status_activated,
        on_release=status_released,
    )

    help_process = None

    def help_activated():
        nonlocal help_process

        if help_process is not None:
            if help_process.poll() is None:
                return
            help_process = None

        script = Path(__file__).with_name("stevohelp.py")

        try:
            help_process = subprocess.Popen(
                [sys.executable, str(script)],
                stdin=subprocess.DEVNULL,
            )
            logger.info("StevoHelp: ACTIVATED pid=%s", help_process.pid)
        except OSError:
            logger.exception("StevoHelp: launch failed")

    def help_released():
        nonlocal help_process

        if help_process is None:
            return

        if help_process.poll() is None:
            help_process.terminate()
            try:
                help_process.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                help_process.kill()
                help_process.wait()

        help_process = None
        logger.info("StevoHelp: RELEASED")

    help_action = AxisAction(
        on_activate=help_activated,
        on_release=help_released,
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

            process_quilling(t2_ud, state)
            process_bell(t2_ud, state)
            process_coupler(t2_lr, state)
            process_boost_brake(t1_ud, state)

            now = monotonic()

            if state.boost_active and now - state.last_boost_send > BOOST_PERIOD:
                logger.info("BOOST_SPEED TMCC_ID=%s", state.tmcc_id)
                CommandReq(TMCC2EngineCommandEnum.BOOST_SPEED, state.tmcc_id).send()
                state.last_boost_send = now

            if state.brake_active and now - state.last_brake_send > BOOST_PERIOD:
                logger.info("BRAKE_SPEED TMCC_ID=%s", state.tmcc_id)
                CommandReq(TMCC2EngineCommandEnum.BRAKE_SPEED, state.tmcc_id).send()
                state.last_brake_send = now

        for state in list(engine_db.values()):
            if state.speed_pending and monotonic() - state.last_throttle_activity >= 0.150:
                state.speed_pending = False

                logger.info("RAMP_SPEED=%s TMCC_ID=%s", state.pending_target_speed, state.tmcc_id)

                CommandReq.send_request(
                    SequenceCommandEnum.RAMP_SPEED_SEQ, state.tmcc_id, state.pending_target_speed, CommandScope.ENGINE
                )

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
