"""Activity rosters follow reported startup/speed and preserve both Deck targets."""

# Test dependencies are declared in tests/requirements.txt.
# noinspection PyPackageRequirements
import pytest

from tests.ui.native_deck_support import run_native_program


# QML and protocol API spellings are retained in the isolated native scenario.
# noinspection SpellCheckingInspection
SCENARIO = r"""
from threading import Thread
from pytrain.protocol.constants import CommandScope
from pytrain.protocol.command_req import CommandReq
from pytrain.protocol.tmcc2.tmcc2_constants import TMCC2EngineCommandEnum as EngineCommand
from pytrain_ui import cab_selection
from tests.ui.native_deck_support import populate_deck_store, run_deck_checks, wait_until, visual_named

store = populate_deck_store()
train = store.get_state(CommandScope.TRAIN, 42)
train.initialize(CommandScope.TRAIN, 42)
train.comp_data.engine_type = 0
train.comp_data.control_type = 2
for seeded_scope in (CommandScope.ENGINE, CommandScope.TRAIN):
    for state in store.get_all(seeded_scope):
        state.comp_data.speed = 0
        state.comp_data.control_type = 2

def report(scope, address, command, data=0):
    # Update simulated received state only; never send a command to hardware.
    store.get_state(scope, address).update(CommandReq.build(command, address, data=data, scope=scope))

report(CommandScope.ENGINE, 1, EngineCommand.START_UP_IMMEDIATE)
report(CommandScope.ENGINE, 2, EngineCommand.ABSOLUTE_SPEED, 5)
report(CommandScope.TRAIN, 41, EngineCommand.START_UP_IMMEDIATE)
report(CommandScope.TRAIN, 42, EngineCommand.ABSOLUTE_SPEED, 7)

def checks(_app, window, deck):
    def request(requested_scope, activity):
        results = []
        thread = Thread(target=lambda: results.append(cab_selection.request_roster_activity(requested_scope, activity)))
        thread.start()
        thread.join(timeout=2)
        assert not thread.is_alive()
        future = results[0]
        assert not future.done(), "Navigation must cross the Qt queue"
        wait_until(future.done)
        future.result(timeout=0)

    def ids(catalog_pane):
        return set(catalog_pane.evaluate('engineCatalog.rosterRows.map(row => row.tmccId)'))

    for side, pane, other in (("left", deck.left, deck.right), ("right", deck.right, deck.left)):
        deck.focusPane(side)
        before = [p.evaluate('window.activeTarget') for p in (pane, other)]
        for scope, started, moving in (("ENGINE", 1, 2), ("TRAIN", 41, 42)):
            request(scope, "active")
            wait_until(lambda: ids(pane) == {started, moving}, "Started and moving targets must be included")
            assert [p.evaluate('window.activeTarget') for p in (pane, other)] == before
            assert pane.evaluate('engineCatalog.activityFilter') == "active"
            request(scope, "moving")
            wait_until(lambda: ids(pane) == {moving}, "A started stationary target is not moving")
            state_scope = CommandScope[scope]
            report(state_scope, moving, EngineCommand.ABSOLUTE_SPEED, 0)
            wait_until(lambda: not ids(pane), "Stopping must update the moving roster automatically")
            empty = visual_named(pane.workspace, "emptyActivityRosterMessage")
            assert empty is not None and empty.isVisible()
            assert empty.property("text") == "No moving " + ("trains" if scope == "TRAIN" else "engines")
            report(state_scope, started, EngineCommand.SHUTDOWN_IMMEDIATE)
            request(scope, "active")
            wait_until(lambda: not ids(pane), "Shutdown must remove the stationary target")
            assert empty.property("text") == "No active " + ("trains" if scope == "TRAIN" else "engines")
            assert [p.evaluate('window.activeTarget') for p in (pane, other)] == before
            pane.evaluate('engineCatalog.clearSearch()')
            wait_until(lambda: {started, moving} <= ids(pane), "Clearing must restore ordinary rows")
            assert pane.evaluate('engineCatalog.activityFilter') == ""
            report(state_scope, started, EngineCommand.START_UP_IMMEDIATE)
            report(state_scope, moving, EngineCommand.ABSOLUTE_SPEED, 7)
    assert not window.showApplicationRosterActivity("ENGINE", "invalid")

run_deck_checks(checks)
"""


@pytest.mark.qt_gui
def test_active_and_moving_rosters_update_live_in_each_deck_pane():
    result = run_native_program(SCENARIO, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
