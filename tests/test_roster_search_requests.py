#
#  PyCab-Qt: Qt cab and layout controls for Lionel TMCC and Legacy trains.
#
#  Copyright (c) 2024-2026 Dave Swindell <pytraininfo.gmail.com>
#
#  SPDX-FileCopyrightText: 2024-2026 Dave Swindell <pytraininfo.gmail.com>
#  SPDX-License-Identifier: LGPL-3.0-only
#
"""Roster search is queued to the GUI without selecting an operating target."""

from concurrent.futures import CancelledError
from queue import Queue
from threading import Thread
from unittest.mock import Mock

# Test dependencies are declared in tests/requirements.txt.
# noinspection PyPackageRequirements
import pytest

from pytrain.protocol.constants import CommandScope
from pytrain_ui.selection import CabSelectionMonitor


@pytest.mark.parametrize("scope", [CommandScope.ENGINE, "engine", " TRAIN "])
def test_roster_search_completes_on_owner_without_selection_notification(scope):
    monitor = CabSelectionMonitor()
    monitor.report_selection("ENGINE", 1)
    before = monitor.current
    observed, results = [], []
    monitor.subscribe(observed.append)
    actions = Queue()
    search = Mock()
    monitor.bind_controller(Mock(), actions.put, roster_search=search)
    thread = Thread(target=lambda: results.append(monitor.request_roster_search(scope, " Union Pacific GP35 ")))
    thread.start()
    thread.join(timeout=2)
    assert not thread.is_alive()
    future = results[0]
    assert not future.done() and monitor.current == before
    actions.get_nowait()()
    assert future.result(timeout=0) is None
    expected_scope = scope if isinstance(scope, CommandScope) else CommandScope[scope.strip().upper()]
    search.assert_called_once_with(expected_scope, "Union Pacific GP35")
    assert monitor.current == before and not observed
    monitor.report_selection("ENGINE", 72)
    assert observed == [monitor.current]


@pytest.mark.parametrize(
    "scope,query",
    [
        ("SWITCH", "x"),
        (None, "x"),
        ("bad", "x"),
        ("ENGINE", ""),
        ("TRAIN", "x" * 2001),
        ("ENGINE", "two\nlines"),
        ("ENGINE", 3),
    ],
)
def test_invalid_roster_search_is_rejected_before_dispatch(scope, query):
    monitor = CabSelectionMonitor()
    dispatch = Mock()
    monitor.bind_controller(Mock(), dispatch, roster_search=Mock())
    with pytest.raises(ValueError):
        # Invalid argument types are intentional boundary-validation cases.
        # noinspection PyTypeChecker
        monitor.request_roster_search(scope, query)
    dispatch.assert_not_called()


def test_roster_search_requires_an_available_host_capability():
    monitor = CabSelectionMonitor()
    with pytest.raises(RuntimeError, match="not ready"):
        monitor.request_roster_search("ENGINE", "GP35")
    monitor.bind_controller(Mock(), Mock())
    with pytest.raises(RuntimeError, match="not ready"):
        monitor.request_roster_search("ENGINE", "GP35")


def test_close_cancels_search_and_stale_dispatch_cannot_change_a_new_session():
    monitor = CabSelectionMonitor()
    actions = Queue()
    search = Mock()
    monitor.bind_controller(Mock(), actions.put, roster_search=search)
    future = monitor.request_roster_search("ENGINE", "GP35")
    # Exercise the GUI-owned lifecycle hooks without constructing Qt.
    # noinspection PyProtectedMember
    monitor._finish_session()
    with pytest.raises(CancelledError):
        future.result(timeout=0)
    # The next GUI session reuses this public monitor.
    # noinspection PyProtectedMember
    monitor._begin_session()
    monitor.bind_controller(Mock(), actions.put, roster_search=Mock())
    actions.get_nowait()()
    search.assert_not_called()


def test_caller_can_cancel_a_queued_roster_search():
    monitor = CabSelectionMonitor()
    actions = Queue()
    search = Mock()
    monitor.bind_controller(Mock(), actions.put, roster_search=search)
    future = monitor.request_roster_search("ENGINE", "GP35")
    assert future.cancel()
    actions.get_nowait()()
    search.assert_not_called()


def test_roster_host_refusal_is_reported_without_a_selection_change():
    monitor = CabSelectionMonitor()
    monitor.report_selection("ENGINE", 1)
    before = monitor.current
    actions = Queue()
    monitor.bind_controller(Mock(), actions.put, roster_search=Mock(side_effect=RuntimeError("editor busy")))
    future = monitor.request_roster_search("ENGINE", "GP35")
    actions.get_nowait()()
    with pytest.raises(RuntimeError, match="editor busy"):
        future.result(timeout=0)
    assert monitor.current == before


@pytest.mark.parametrize("scope", ["ENGINE", "TRAIN"])
@pytest.mark.parametrize("activity", ["active", "moving"])
def test_activity_roster_request_is_queued_without_changing_selection(scope, activity):
    monitor = CabSelectionMonitor()
    monitor.report_selection("ENGINE", 1)
    before = monitor.current
    actions = Queue()
    activity_search = Mock()
    ordinary_search = Mock()
    monitor.bind_controller(Mock(), actions.put, roster_search=ordinary_search, roster_activity=activity_search)
    future = monitor.request_roster_activity(scope, activity)
    assert not future.done()
    actions.get_nowait()()
    assert future.result(timeout=0) is None
    activity_search.assert_called_once_with(CommandScope[scope], activity)
    ordinary_search.assert_not_called()
    assert monitor.current == before


@pytest.mark.parametrize("scope,activity", [("SWITCH", "active"), ("ENGINE", "started"), ("ENGINE", None)])
def test_invalid_activity_filter_is_rejected_before_gui_dispatch(scope, activity):
    monitor = CabSelectionMonitor()
    dispatch = Mock()
    monitor.bind_controller(Mock(), dispatch, roster_activity=Mock())
    with pytest.raises(ValueError):
        # Invalid types are deliberate public-boundary validation inputs.
        # noinspection PyTypeChecker
        monitor.request_roster_activity(scope, activity)
    dispatch.assert_not_called()


def test_queued_activity_request_cancels_on_close_and_reports_host_refusal():
    monitor = CabSelectionMonitor()
    actions = Queue()
    activity_search = Mock(side_effect=RuntimeError("editor busy"))
    monitor.bind_controller(Mock(), actions.put, roster_activity=activity_search)
    future = monitor.request_roster_activity("ENGINE", "moving")
    actions.get_nowait()()
    with pytest.raises(RuntimeError, match="editor busy"):
        future.result(timeout=0)
    pending = monitor.request_roster_activity("ENGINE", "active")
    # Exercise the GUI-owned teardown boundary without constructing Qt.
    # noinspection PyProtectedMember
    monitor._finish_session()
    actions.get_nowait()()
    assert pending.cancelled()
    assert activity_search.call_count == 1
