#
#  PyCab-Qt: Qt cab and layout controls for Lionel TMCC and Legacy trains.
#
#  Copyright (c) 2024-2026 Dave Swindell <pytraininfo.gmail.com>
#
#  SPDX-FileCopyrightText: 2024-2026 Dave Swindell <pytraininfo.gmail.com>
#  SPDX-License-Identifier: LGPL-3.0-only
#
"""Regression coverage for the single-window Qt Steam Deck frontend."""

from __future__ import annotations

from textwrap import indent
from unittest.mock import patch

# pytest is declared in tests/requirements.txt rather than runtime dependencies.
# noinspection PyPackageRequirements
# Test dependencies are declared separately in tests/requirements.txt.
# noinspection PyPackageRequirements
import pytest

from pytrain.protocol.constants import CommandScope
from pytrain_ui.qt.app import run_cab, run_deck
from tests.ui.native_deck_support import DECK_RUN, DECK_SETUP, run_native_program


def test_deck_platform_uses_two_pane_entrypoint() -> None:
    with (
        patch("pytrain.utils.host_info.is_steam_deck", return_value=True),
        patch("pytrain_ui.qt.app.run_deck", return_value=7) as launch,
    ):
        assert run_cab(CommandScope.ENGINE, 12, ["--test"]) == 7
    launch.assert_called_once_with(CommandScope.ENGINE, 12, ["--test"])


@pytest.mark.parametrize(("width", "height"), [(0, 800), (1280, 0), (-1, 800)])
def test_deck_rejects_invalid_window_dimensions(width: int, height: int) -> None:
    with pytest.raises(ValueError, match="dimensions must be positive"):
        run_deck(CommandScope.ENGINE, 1, width=width, height=height)


# This source is shared by the actual full-app mouse and touch scenarios.
# noinspection SpellCheckingInspection
SEQUENTIAL_DOUBLE_TAP = r"""
def sequential_double_tap(window, item, pointer, timer, signal, points, *, current, device=None, before_press=None):
    from PySide6.QtCore import QCoreApplication, QEvent, QTimer
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtTest import QTest
    from PySide6.QtQml import QQmlEngine, QQmlExpression
    import sys
    assert current() is item, 'The gesture must start on the current target'
    assert timer.property('interval') == 400
    assert not timer.property('running'), 'A previous tap must not contribute to this gesture'
    original_clock = timer.property('timeSource')
    receipts, queued_work = [], []
    def received():
        receipts.append(current() is item)
    signal.connect(received)
    try:
        QTimer.singleShot(0, lambda: queued_work.append(True))
        for logical_time, point in zip((10000, 10100), points, strict=True):
            assert current() is item, 'The gesture target was replaced'
            expression = QQmlExpression(QQmlEngine.contextForObject(timer), timer,
                                       'timeSource = () => ' + str(logical_time))
            expression.evaluate()
            assert not expression.hasError(), expression.error().toString()
            if before_press is not None:
                before_press()
            for pressed in (True, False):
                if device is None:
                    event_type = QEvent.Type.MouseButtonPress if pressed else QEvent.Type.MouseButtonRelease
                    buttons = Qt.MouseButton.LeftButton if pressed else Qt.MouseButton.NoButton
                    event = QMouseEvent(event_type, QPointF(point), QPointF(window.mapToGlobal(point.toPoint())),
                                        Qt.MouseButton.LeftButton, buttons, Qt.KeyboardModifier.NoModifier)
                    QCoreApplication.sendEvent(window, event)
                else:
                    sequence = QTest.touchEvent(window, device, False)
                    if pressed:
                        sequence.press(0, point.toPoint(), window)
                    else:
                        sequence.release(0, point.toPoint(), window)
                    sequence.commit(False)
                assert pointer.property('pressed') is pressed, 'Actual pointer state must follow each event'
                assert queued_work == [], 'No event pump may consume the inter-tap interval'
        assert current() is item, 'The completed gesture must retain its current target'
        assert receipts == [True], 'Exactly one double gesture must originate on the current control'
    finally:
        primary = sys.exception()
        errors = []
        for cleanup in (lambda: signal.disconnect(received), lambda: timer.setProperty('timeSource', original_clock)):
            try:
                if cleanup() is False:
                    raise AssertionError('Gesture observer cleanup was not acknowledged')
            except BaseException as error:
                errors.append(error)
        if errors:
            if primary is None:
                primary = next((error for error in errors if not isinstance(error, Exception)), errors[0])
                raise primary
            cleanup_cancel = next((error for error in errors if not isinstance(error, Exception)), None)
            if isinstance(primary, Exception) and cleanup_cancel is not None:
                try:
                    cleanup_cancel.add_note('Original gesture failure: ' + repr(primary))
                except BaseException:
                    # Secondary reporting must not replace the selected cancellation.
                    pass
                raise cleanup_cancel
            for error in errors:
                try:
                    primary.add_note('Secondary gesture cleanup error: ' + repr(error))
                except BaseException:
                    # Secondary reporting must preserve the active primary exception.
                    pass
"""


# Exercise real Qt component contexts and native input routing in a separate process:
# Qt owns a process-wide application and must not share it with unrelated UI tests.
# noinspection SpellCheckingInspection
DECK_CHILD = (
    DECK_SETUP
    + r"""
from tests.ui.native_deck_support import wait_for_native_target as ready_sort_target
from tests.ui.native_sort_activation import click_native_sort_and_wait
from tests.ui.native_accessory_timing import observe_scene, observed_signal, classifier, timer_at
from tests.ui.native_pointer_timing import pointer_event
from tests.ui.native_deck_timing import fire_single_shot, fire_scope_hold
from tests.ui.native_cab_readiness import observe_selected_cab
from PySide6.QtCore import QMetaObject


def factory(argv):
    app = QGuiApplication(argv)
    def checks():
        try:
            windows = [window for window in app.allWindows() if window.isVisible()]
            assert len(windows) == 1, "Steam Deck must use one native window"
            window = native_window(app, 'deck')
            painted_frames = []
            window.frameSwapped.connect(lambda: painted_frames.append(monotonic()))
            assert (window.width(), window.height()) == (1280, 800)
            left = window.property("leftPane")
            right = window.property("rightPane")
            assert left is not right
            assert left.width() == right.width()
            assert left.width() < 640
            assert left.property("compactRosterTabs") and right.property("compactRosterTabs")
            # The controller is held by QML's host context, not by a cab.
            from PySide6.QtQml import QQmlEngine, QQmlExpression
            deck = QQmlEngine.contextForObject(window).contextProperty("deckController")
            assert deck.focusedPane == "right"
            # The Deck keeps search and sorting in a pane-sized popup and remembers edits on close.
            from tests.ui.native_deck_support import wait_for_native_layout as observe_roster_layout
            import json

            def current_profile_items(pane, workspace, scope, profile, resolve_items):
                if (pane.workspace is not workspace or workspace.property("activeScope") != scope
                        or workspace.property("previewProfile") != profile):
                    return None
                items = resolve_items()
                if items is None or any(item is None for item in items):
                    return None
                return [workspace, *items]

            def observe_profile(pane, workspace, scope, profile, resolve_items):
                try:
                    return observe_roster_layout(window, lambda: current_profile_items(
                        pane, workspace, scope, profile, resolve_items))
                except AssertionError as error:
                    error.add_note(f"Current profile layout: pane={id(pane)}, scope={scope}, profile={profile!r}")
                    raise

            def click_control(control):
                point = control.mapToScene(control.boundingRect().center())
                def input_pair():
                    pointer_event(window, point, "press")
                    pointer_event(window, point, "release")
                name = control.objectName()
                if name.endswith(("SearchSortKey", "SearchFilter", "SearchSortDone")):
                    signal = tools.closed if name.endswith("SearchSortDone") else tools.opened
                    with observed_signal(signal) as phase:
                        input_pair()
                        phase.wait()
                elif (control.metaObject().indexOfSignal("keyboardOpenChanged()") >= 0
                        and control.property("touchKeyboardEnabled") and not control.property("keyboardOpen")):
                    with observed_signal(control.keyboardOpenChanged) as keyboard:
                        input_pair()
                        keyboard.wait()
                else:
                    input_pair()
                observe_scene(window)

            def observe_current_roster(pane):
                workspace = pane.workspace
                def queried(item, expression):
                    query = QQmlExpression(QQmlEngine.contextForObject(item),item,expression)
                    result = query.evaluate()
                    assert not query.hasError(), query.error().toString()
                    result = result[0] if isinstance(result,tuple) else result
                    return json.loads(result)
                def current():
                    if pane.workspace is not workspace:
                        return None
                    scope = workspace.property("activeScope")
                    owner = pane.evaluate("window.controllerRoster")
                    if owner is None or not owner.isVisible():
                        return None
                    if scope in ("ENGINE","TRAIN"):
                        controller = pane.controllers["engineCatalogController"]
                        if owner.property("catalog") is not controller or owner.property("scope") != scope:
                            return None
                        records = controller.engines if scope == "ENGINE" else controller.trains
                    else:
                        controller = pane.controllers[{"SWITCH":"switchOpsController", "ROUTE":"routeOpsController",
                                                       "ACCESSORY":"accessoryCatalogController"}[scope]]
                        if owner.property("controller") is not controller:
                            return None
                        records = controller.rows
                    view = owner.property("inputRoster")
                    rows = queried(owner,"JSON.stringify(rosterRows)")
                    model = queried(view,"JSON.stringify(typeof model.get === 'function' ? "
                                         "Array.from({length:model.count},(_,i)=>model.get(i).rowData) : model)")
                    if rows != model or any(row not in records for row in rows):
                        return None
                    item = view.property("currentItem")
                    if rows and item is None:
                        return None
                    return [workspace,owner,view,*([item] if item is not None else [])]
                observe_roster_layout(window,current)
                assert current() is not None, "The current roster must retain its owning controller/model"

            def check_roster_gaps(workspace, roster, tabs):
                viewport = workspace.findChild(QObject, "cabPreviewViewport")
                scope_bar = workspace.findChild(QObject, "cabScopeBar")
                tabs_bottom = tabs.mapToItem(viewport, QPointF(0, tabs.height())).y()
                roster_top = roster.mapToItem(viewport, QPointF(0, 0)).y()
                roster_bottom = roster.mapToItem(viewport, QPointF(0, roster.height())).y()
                scope_top = scope_bar.mapToItem(viewport, QPointF(0, 0)).y()
                assert abs(roster_top - tabs_bottom - 5) <= 1, "Keep a five-pixel gap below the roster tabs"
                assert abs(scope_top - roster_bottom) <= 1, "Use the roster space down to the scope-button frame"

            def check_state_tiles(workspace, expected_scope="ENGINE"):
                origin = deck.left if deck.left.workspace is workspace else deck.right
                observe_profile(origin, workspace, expected_scope, workspace.property("previewProfile"), lambda: [
                    workspace.findChild(QObject, "operatingCabView"),
                    workspace.findChild(QObject, "cabStateTiles"),
                    visual_named(workspace, "stateTile_Mom"),
                    workspace.findChild(QObject, "cabScopeBar"),
                    visual_named(workspace, "scopeButton-SWITCH"),
                ])
                view = workspace.findChild(QObject, "operatingCabView")
                row = workspace.findChild(QObject, "cabStateTiles")
                tile = visual_named(row, "stateTile_Mom")
                base_height = 38 if view.property("compact") else 54
                if view.property("deckLayout"):
                    key = visual_named(workspace, "scopeButton-SWITCH")
                    viewport = workspace.findChild(QObject, "cabPreviewViewport")
                    bottom = row.mapToItem(viewport, QPointF(0, row.height())).y()
                    top = key.mapToItem(viewport, QPointF(0, 0)).y()
                    # The scope frame starts four pixels above its keys.
                    assert abs(top - bottom - 4) < 0.5
                    assert tile.height() == row.height()
                    assert tile.height() >= base_height, "Keep the enlarged tiles usable when controls need extra room"
                else:
                    assert tile.height() <= base_height, "Regular profiles must retain their existing tile height"

            for pane, workspace in ((deck.left, left), (deck.right, right)):
                workspace.setProperty("engineCatalogVisible", True)
                observe_profile(pane, workspace, "ENGINE", workspace.property("previewProfile"), lambda: [
                    pane.evaluate("window.controllerRoster"),
                    workspace.findChild(QObject, "engineRoster"),
                    workspace.findChild(QObject, "engineFilterTabs"),
                    workspace.findChild(QObject, "deckRosterSearchSortKey"),
                    pane.evaluate("window.controllerRoster").findChild(QObject, "cabMenuTitleLabel"),
                    workspace.findChild(QObject, "cabScopeBar"),
                ])
                roster = workspace.findChild(QObject, "engineRoster")
                tools_key = workspace.findChild(QObject, "deckRosterSearchSortKey")
                tools = workspace.findChild(QObject, "deckRosterSearchSortPopup")
                search_controls = workspace.findChild(QObject, "engineRosterSearchControls")
                sort_controls = workspace.findChild(QObject, "engineRosterSortControls")
                assert tools_key.isVisible() and tools_key.height() == 72
                roster_layout = roster.parentItem()
                roster_root = roster_layout.parentItem()
                title = roster_root.findChild(QObject, "cabMenuTitleLabel")
                title_center = title.mapToItem(workspace, QPointF(title.width() / 2, 0)).x()
                assert abs(title_center - workspace.width() / 2) <= 1, "The roster title must stay centered in its pane"
                assert not search_controls.isVisible() and not sort_controls.isVisible()
                assert roster.height() >= 8 * 64 + 7 * 6, "Closed tools must leave eight complete rows"
                check_roster_gaps(workspace, roster, workspace.findChild(QObject, "engineFilterTabs"))
                deck._timer.stop()
                # Exercise the real router: each stick navigates its own roster without commands.
                pane.evaluate('window.controllerRoster.inputRoster.currentIndex = 0')
                deck._router.clear()
                target = "left" if pane is deck.left else "right"
                other = deck.right if pane is deck.left else deck.left
                other_index = other.evaluate('window.controllerRoster.inputRoster.currentIndex')
                deck._router.handle(DeckAction("throttle", target, -1.0, "changed"))
                deck._router.tick(100.0)
                deck._router.tick(100.25)
                observe_current_roster(pane)
                assert pane.evaluate('window.controllerRoster.inputRoster.currentIndex') == 1
                assert other.evaluate('window.controllerRoster.inputRoster.currentIndex') == other_index
                assert pane.evaluate('window.controllerRoster.inputRoster.currentItem.controllerHighlighted')
                assert pane.evaluate('window.controllerRoster.inputRoster.currentItem.border.width') == 3
                deck._router.handle(DeckAction("throttle", target, 0.0, "changed"))
                deck._router.tick(100.5)
                assert pane.evaluate('window.controllerRoster.inputRoster.currentIndex') == 1
                deck._router.clear()
                deck._router.handle(DeckAction("dpad_up", target, 1.0, "pressed"))
                deck._router.handle(DeckAction("dpad_up", target, 0.0, "released"))
                observe_current_roster(pane)
                assert pane.evaluate('window.controllerRoster.inputRoster.currentIndex') == 0
                assert pane.evaluate('window.controllerRoster.inputRoster.currentItem.controllerHighlighted')
                deck._timer.start()
                click_control(tools_key)
                assert tools.property("visible") and search_controls.isVisible() and sort_controls.isVisible()
                assert pane.list_scroll_panel is None, "Search/Sort must block analog roster navigation"
                popup_left = tools.property("contentItem").mapToScene(QPointF(0, 0)).x()
                pane_left = workspace.mapToScene(QPointF(0, 0)).x()
                assert pane_left <= popup_left < pane_left + workspace.width()
                assert tools.property("width") <= workspace.width()
                search_field = workspace.findChild(QObject, "engineRosterSearchField")
                search_field.forceActiveFocus()
                QTest.keyClick(window, Qt.Key_8)
                name_sort = next(item for item in sort_controls.childItems() if item.property("text") == "Name")
                click_native_sort_and_wait(
                    window, id(pane), name_sort, sort_controls,
                    ready=ready_sort_target, click=click_control, wait=wait_until,
                    disconnect=QObject.disconnect)
                assert pane.evaluate('engineCatalog.sortMode') == "name"
                assert pane.evaluate('engineCatalog.filteredTargets().length') == 1
                done = tools.findChild(QObject, "deckRosterSearchSortDone")
                click_control(done)
                assert not tools.property("visible")
                filter_key = workspace.findChild(QObject, "deckRosterSearchFilter")
                clear_key = workspace.findChild(QObject, "deckRosterClearSearch")
                assert filter_key.isVisible() and filter_key.property("text") == "8"
                assert workspace.findChild(QObject, "deckRosterSortCaption").property("text") == "Name"
                click_control(filter_key)
                assert tools.property("visible")
                assert pane.evaluate('engineCatalog.searchText') == "8"
                search_field.setProperty("touchKeyboardEnabled", True)
                click_control(search_field)
                assert search_field.property("keyboardOpen"), "Deck search must retain its touch keyboard"
                assert tools.property("visible"), "The touch keyboard must not dismiss Search/Sort"
                pane.evaluate('engineCatalog.cancelTransientPanels()')
                assert not search_field.property("keyboardOpen")
                search_field.setProperty("touchKeyboardEnabled", False)
                click_control(filter_key)
                keypad = workspace.findChild(QObject,"engineTmccKeypad")
                with observed_signal(keypad.opened) as opened:
                    pane.evaluate('engineCatalog.openTmccKeypad()')
                    opened.wait()
                observe_scene(window)
                assert tools.property("visible"), "The address keypad must not dismiss Search/Sort"
                pane.evaluate('engineCatalog.cancelTransientPanels()')
                assert not tools.property("visible")
                click_control(clear_key)
                assert not clear_key.isVisible() and pane.evaluate('engineCatalog.searchText') == ""
                assert not pane.evaluate('cabMenu.visible'), "The clear key must not activate the title menu"
                assert pane.evaluate('engineCatalog.sortMode') == "name", "Clearing search must retain sorting"
                click_control(tools_key)
                with observed_signal(tools.closed) as closed:
                    QTest.keyClick(window, Qt.Key_Escape)
                    closed.wait()
                observe_scene(window)
                assert not tools.property("visible")
                click_control(tools_key)
                outside = roster.mapToScene(QPointF(roster.width() / 2, roster.height() - 10)).toPoint()
                with observed_signal(tools.closed) as closed:
                    pointer_event(window,QPointF(outside),"press")
                    pointer_event(window,QPointF(outside),"release")
                    closed.wait()
                observe_scene(window)
                assert not tools.property("visible") and workspace.property("engineCatalogVisible")
                pane.evaluate('engineCatalog.sortMode = "tmcc"')
                for info_scope, address in (("ENGINE", 1), ("TRAIN", 41)):
                    pane.evaluate(
                        'window.changeScope("' + info_scope + '", false); window.engineCatalogVisible = false'
                    )
                    pane.evaluate(
                        'operatingCabView.selectControlPage(1); window.openStateInfo("'
                        + info_scope
                        + '", '
                        + str(address)
                        + ', false, "", true)'
                    )
                    ready_sort_target(window,lambda: visual_named(workspace,"closeStateInfoButton"))
                    info_view = workspace.findChild(QObject, "operatingCabView")
                    close_info = info_view.findChild(QObject, "closeStateInfoButton")
                    assert close_info.isVisible() and close_info.property("text") == "Close"
                    click_control(close_info)
                    assert not workspace.property("stateInfoVisible")
                    assert not workspace.property("engineCatalogVisible")
                    assert info_view.property("currentPageIndex") == 0, "Close must return to Controls on Deck"
                pane.evaluate('window.changeScope("TRAIN", false); window.engineCatalogVisible = true')
                observe_current_roster(pane)
                click_control(tools_key)
                assert tools.property("visible") and pane.evaluate('engineCatalog.scope') == "TRAIN"
                pane.evaluate('window.changeScope("ENGINE", false)')
                assert not tools.property("visible"), "Scope navigation must close Search/Sort"
                workspace.setProperty("engineCatalogVisible", False)
            # Every roster uses the same key, search summary, and pane-sized popup on Deck.
            roster_scopes = (
                ("SWITCH", "switchOpsView", "deckSwitchRoster"),
                ("ROUTE", "routeOpsView", "deckRouteRoster"),
                ("ACCESSORY", "accessoryCatalog", "deckAccessoryRoster"),
            )
            for pane, workspace in ((deck.left, left), (deck.right, right)):
                for scope, view_name, prefix in roster_scopes:
                    pane.evaluate('window.changeScope("' + scope + '", false)')
                    # Resolve the current declared header graph before measuring; no settling pause or wanted bounds.
                    def current_title_items():
                        if pane.workspace is not workspace or workspace.property("activeScope") != scope:
                            return None
                        owner = pane.evaluate("window.controllerRoster")
                        if owner is None:
                            return None
                        current_tools = owner.findChild(QObject, prefix + "SearchSortPopup")
                        current_key = owner.findChild(QObject, prefix + "SearchSortKey")
                        current_search = owner.findChild(QObject, prefix + "SearchControls")
                        current_sort = owner.findChild(QObject, prefix + "SortControls")
                        current_title = owner.findChild(QObject, "cabMenuTitleLabel")
                        if any(item is None for item in (
                                current_tools, current_key, current_search, current_sort, current_title)):
                            return None
                        if current_tools.property("parent") is not owner:
                            return None
                        return [workspace, owner, current_title.parentItem(), current_title, current_key]
                    try:
                        measured_header = observe_roster_layout(window, current_title_items)
                    except AssertionError as error:
                        error.add_note(f"Current roster header: pane={id(pane)}, scope={scope}")
                        raise
                    roster_root, title, tools_key = measured_header[1], measured_header[3], measured_header[4]
                    tools = roster_root.findChild(QObject, prefix + "SearchSortPopup")
                    search_controls = roster_root.findChild(QObject, prefix + "SearchControls")
                    sort_controls = roster_root.findChild(QObject, prefix + "SortControls")
                    title_center = title.mapToItem(workspace, QPointF(title.width() / 2, 0)).x()
                    assert abs(title_center - workspace.width() / 2) <= 1, scope + " title must remain centered"
                    assert title.property("contentWidth") <= title.width() + 1
                    assert tools_key.isVisible() and not search_controls.isVisible() and not sort_controls.isVisible()
                    roster = roster_root.property("inputRoster")
                    pane.evaluate('window.controllerNavigate(0, -1)')
                    observe_current_roster(pane)
                    assert pane.list_scroll_panel is pane
                    assert pane.evaluate('window.controllerRoster.inputRoster.currentItem.controllerHighlighted'), scope
                    assert pane.evaluate('window.controllerRoster.inputRoster.currentItem.border.width') == 3, scope
                    tabs_name = (
                        "accessoryFilterTabs"
                        if scope == "ACCESSORY"
                        else "switchFilterTabs"
                        if scope == "SWITCH"
                        else "routeFilterTabs"
                    )
                    check_roster_gaps(workspace, roster, roster_root.findChild(QObject, tabs_name))
                    click_control(tools_key)
                    assert tools.property("visible") and tools.property("width") <= workspace.width()
                    field = workspace.findChild(QObject, prefix + "SearchField")
                    field.forceActiveFocus()
                    QTest.keyClick(window, Qt.Key_1)
                    QTest.keyClick(window, Qt.Key_2)
                    assert pane.evaluate(view_name + '.rosterRows.length') == 1, scope
                    name_sort = next(item for item in sort_controls.childItems() if item.property("text") == "Name")
                    click_native_sort_and_wait(
                        window, id(pane), name_sort, sort_controls,
                        ready=ready_sort_target, click=click_control, wait=wait_until,
                        disconnect=QObject.disconnect,
                        expected_key={"SWITCH": "roadName", "ROUTE": "roadName", "ACCESSORY": "NAME"}[scope],
                    )
                    click_control(tools.findChild(QObject, prefix + "SearchSortDone"))
                    assert not tools.property("visible")
                    assert workspace.findChild(QObject, prefix + "SortCaption").property("text") == "Name"
                    filter_key = workspace.findChild(QObject, prefix + "SearchFilter")
                    assert filter_key.isVisible() and filter_key.property("text") == "12"
                    click_control(filter_key)
                    query = QQmlExpression(QQmlEngine.contextForObject(roster),roster,"tmccKeypad")
                    keypad = query.evaluate()
                    assert not query.hasError(), query.error().toString()
                    keypad = keypad[0] if isinstance(keypad,tuple) else keypad
                    assert isinstance(keypad,QObject) and keypad.property("popupOwner") is roster_root, (
                        "The lexical address keypad must belong to the current roster")
                    with observed_signal(keypad.opened) as opened:
                        pane.evaluate(view_name + '.openTmccKeypad()')
                        opened.wait()
                    observe_scene(window)
                    assert tools.property("visible"), scope + " keypad must retain Search/Sort"
                    pane.evaluate(view_name + '.cancelTransientPanels()')
                    click_control(workspace.findChild(QObject, prefix + "ClearSearch"))
                    assert not filter_key.isVisible()
                    click_control(tools_key)
                    with observed_signal(tools.closed) as closed:
                        QTest.keyClick(window, Qt.Key_Escape)
                        closed.wait()
                    observe_scene(window)
                    assert not tools.property("visible")
                pane.evaluate('window.changeScope("ENGINE", false)')
            deck.focusPane("right")
            for pane in (deck.left, deck.right):
                for roster_name in ("engineCatalog", "switchOpsView", "routeOpsView", "accessoryCatalog"):
                    assert pane.evaluate(roster_name + ".compactTabs"), "Both Deck panes must compact every roster"
            left.setProperty("engineCatalogVisible", True)
            left.setProperty("deckPane", False)
            assert not left.property("compactRosterTabs"), "Regular cab tabs must keep their original spacing"
            if left.property("previewControlsAvailable"):
                for profile, compact in (("deck", True), ("pi", False), ("pycab", False)):
                    left.setProperty("previewProfile", profile)
                    observe_profile(deck.left, left, "ENGINE", profile, lambda: [
                        deck.left.evaluate("window.controllerRoster"),
                        left.findChild(QObject, "engineRoster"), left.findChild(QObject, "engineFilterTabs"),
                        left.findChild(QObject, "cabScopeBar"), visual_named(left, "scopeButtonFace-ENGINE"),
                        visual_named(left, "engineRosterRow"), visual_named(left, "engineRosterIdBadge"),
                    ])
                    check_roster_gaps(
                        left, left.findChild(QObject, "engineRoster"), left.findChild(QObject, "engineFilterTabs")
                    )
                    for roster_name in ("engineCatalog", "switchOpsView", "routeOpsView", "accessoryCatalog"):
                        assert deck.left.evaluate(roster_name + ".compactTabs") == compact
                    assert left.findChild(QObject, "deckRosterSearchSortKey").isVisible() == compact
                    assert left.findChild(QObject, "engineRosterSearchControls").isVisible() != compact
                    assert left.findChild(QObject, "engineRosterSortControls").isVisible() != compact
                    scope_face = visual_named(left, "scopeButtonFace-ENGINE")
                    assert scope_face.isVisible() and scope_face.property("beveled")
                    assert left.findChild(QObject, "cabScopeBar").height() == (64 if compact else 84)
                    roster = left.findChild(QObject, "engineRoster")
                    assert roster.property("spacing") == 6
                    row = next(item for item in roster.property("contentItem").childItems()
                               if item.objectName() == "engineRosterRow")
                    assert row.height() == (64 if compact else 94)
                    badge = row.findChild(QObject, "engineRosterIdBadge")
                    assert badge.height() == (58 if compact else 64)
                    assert badge.property("numberSize") == (20 if compact else 22)
                for scope, view_name, prefix in roster_scopes:
                    deck.left.evaluate('window.changeScope("' + scope + '", false)')
                    for profile, compact in (("deck", True), ("pi", False), ("pycab", False)):
                        left.setProperty("previewProfile", profile)
                        observe_profile(deck.left, left, scope, profile, lambda: [
                            deck.left.evaluate("window.controllerRoster"),
                            deck.left.evaluate("window.controllerRoster.inputRoster"),
                            left.findChild(QObject, "cabScopeBar"),
                            left.findChild(QObject, "accessoryFilterTabs" if scope == "ACCESSORY" else
                                           "switchFilterTabs" if scope == "SWITCH" else "routeFilterTabs"),
                        ])
                        assert left.findChild(QObject, prefix + "SearchSortKey").isVisible() == compact
                        assert left.findChild(QObject, prefix + "SearchControls").isVisible() != compact
                        assert left.findChild(QObject, prefix + "SortControls").isVisible() != compact
                        tools = left.findChild(QObject, prefix + "SearchSortPopup")
                        roster_root = tools.property("parent")
                        roster = roster_root.property("inputRoster")
                        tabs_name = (
                            "accessoryFilterTabs"
                            if scope == "ACCESSORY"
                            else "switchFilterTabs"
                            if scope == "SWITCH"
                            else "routeFilterTabs"
                        )
                        check_roster_gaps(left, roster, roster_root.findChild(QObject, tabs_name))
                deck.left.evaluate('window.changeScope("ENGINE", false)')
                left.setProperty("previewProfile", "")
            left.setProperty("deckPane", True)
            left.setProperty("engineCatalogVisible", False)
            assert deck.left.cab is not deck.right.cab
            assert deck.left.cab.selectAddress("ENGINE", 1)
            assert deck.right.cab.selectAddress("ENGINE", 2)
            left.setProperty("engineCatalogVisible", False)
            right.setProperty("engineCatalogVisible", False)
            assert deck.left.cab.tmccId == 1
            assert deck.right.cab.tmccId == 2
            for pane, workspace in ((deck.left, left), (deck.right, right)):
                observe_profile(pane, workspace, "ENGINE", workspace.property("previewProfile"), lambda: [
                    workspace.findChild(QObject, name) for name in (
                        "operatingCabView", "drivingSliders", "operatingColumns", "deckTargetSidebar",
                        "targetSpeedThrottle", "throttleThumb", "variableCabControl", "variableControlThumb",
                        "auxiliaryGrid", "cabStateTiles", "cabScopeBar")
                ])
                view = workspace.findChild(QObject, "operatingCabView")
                assert view.property("deckLayout"), "Only Deck mode should enable the sidebar layout"
                check_state_tiles(workspace)
                assert not workspace.findChild(QObject, "activeEngineTrainBar").isVisible()
                assert workspace.findChild(QObject, "cabScopeBar").height() == 64
                sidebar = workspace.findChild(QObject, "deckTargetSidebar")
                sliders = workspace.findChild(QObject, "drivingSliders")
                controls = workspace.findChild(QObject, "operatingColumns")
                assert sidebar.isVisible() and sidebar.x() >= sliders.x() + sliders.width()
                assert sidebar.y() == sliders.y(), "Top-align Active with the throttle panel"
                assert controls.x() + controls.width() <= sliders.x()
                throttle = workspace.findChild(QObject, "targetSpeedThrottle")
                thumb = throttle.findChild(QObject, "throttleThumb")
                analog = workspace.findChild(QObject, "variableCabControl")
                assert throttle.height() > 300, "Deck throttles need usable drag travel"
                assert thumb.width() >= 70
                assert thumb.height() <= 59 * .75, "Deck throttle thumb must be at least 25% shorter"
                assert analog.findChild(QObject, "variableControlThumb").height() <= 58 * 0.75, (
                    "Deck secondary thumb must be at least 25% shorter"
                )
                auxiliary = workspace.findChild(QObject, "auxiliaryGrid")
                assert auxiliary.y() + auxiliary.height() <= controls.height() + 1
                aux_sizes = []
                def check_aux_labels(item):
                    if item.objectName() == "functionButtonAuxLabel" and item.isVisible():
                        button = item.parentItem()
                        while button is not None and not button.property("auxFace"):
                            button = button.parentItem()
                        assert button is not None
                        center = item.mapToItem(button,QPointF(item.width()/2,0)).x()
                        assert abs(center-button.width()/2) <= 0.5, "Center Aux text on the whole key"
                        aux_sizes.append(item.property("font").pointSizeF())
                        assert abs(aux_sizes[-1] - item.property("fittedBasePointSize") - 5) < 0.01
                        assert item.property("contentWidth") <= item.width()+1, (
                            item.property("text"),item.width(),item.property("contentWidth"))
                    for child in item.childItems():
                        check_aux_labels(child)
                def current_aux_items():
                    current_grid = workspace.findChild(QObject, "auxiliaryGrid")
                    if current_grid is None:
                        return None
                    items = [current_grid]
                    def collect(item):
                        if item.objectName() == "functionButtonAuxLabel" and item.isVisible():
                            items.extend((item.parentItem(), item))
                        for child in item.childItems():
                            collect(child)
                    collect(current_grid)
                    return items
                observe_profile(pane, workspace, "ENGINE", workspace.property("previewProfile"), current_aux_items)
                check_aux_labels(auxiliary)
                assert len(aux_sizes) == 3 and len(set(aux_sizes)) == 1, "All Aux labels must share one font size"
                # Verify the actual pointer path and signal, without sending a train command.
                committed = []
                throttle.valueCommitted.connect(committed.append)
                center = throttle.mapToScene(QPointF(throttle.width() / 2, throttle.height() / 2)).toPoint()
                end = throttle.mapToScene(QPointF(throttle.width() / 2, 10)).toPoint()
                QTest.mousePress(window, Qt.LeftButton, Qt.NoModifier, center)
                QTest.mouseMove(window, end, 0)
                QTest.mouseRelease(window, Qt.LeftButton, Qt.NoModifier, end)
                assert committed and committed[-1] > 0
                throttle.valueCommitted.disconnect(committed.append)
            # Preview changes must restore the approved Pi/PyCab geometry.
            left.setProperty("deckPane", False)
            for profile in ("pi", "pycab", "deck") if left.property("previewControlsAvailable") else ("",):
                left.setProperty("previewProfile", profile)
                observe_profile(deck.left, left, "ENGINE", profile, lambda: [
                    left.findChild(QObject, name) for name in (
                        "operatingCabView", "drivingSliders", "operatingColumns", "targetSpeedThrottle",
                        "throttleThumb", "variableCabControl", "variableControlThumb", "cabStateTiles", "cabScopeBar")
                ])
                expected_deck = profile == "deck"
                assert left.property("steamDeckLayout") == expected_deck
                view = left.findChild(QObject, "operatingCabView")
                assert view.property("deckLayout") == expected_deck
                check_state_tiles(left)
                assert left.findChild(QObject, "deckTargetSidebar").isVisible() == expected_deck
                assert left.findChild(QObject, "activeEngineTrainBar").isVisible() != expected_deck
                assert left.findChild(QObject, "cabScopeBar").height() == (64 if expected_deck else 84)
                throttle = left.findChild(QObject, "targetSpeedThrottle")
                secondary = left.findChild(QObject, "variableCabControl")
                factor = .75 if expected_deck else 1
                base_throttle_height = round((74 if throttle.property("largeTouch") else 54) * .8)
                base_secondary_height = round((72 if secondary.property("largeTouch") else 46) * .8)
                assert throttle.findChild(QObject, "throttleThumb").height() == base_throttle_height * factor
                assert secondary.findChild(QObject, "variableControlThumb").height() == base_secondary_height * factor
                if not expected_deck:
                    assert left.findChild(QObject, "cabPageTabs").height() == 56
                    assert not left.findChild(QObject, "variableCabControl").property("fullWidthThumb")
            profile_changed_at = monotonic()
            left.setProperty("previewProfile", "")
            left.setProperty("deckPane", True)
            selection = deck.left.controllers["selectedEngineController"]
            # Smaller Active cards fit more targets; seed enough to exercise overflow.
            for address in range(9, 17):
                extra = store.get_state(CommandScope.ENGINE, address)
                extra.initialize(CommandScope.ENGINE, address)
                extra.comp_data.road_name = f"Deck engine {address}"
                extra.comp_data.control_type = 1
                extra.comp_data.engine_type = 0
                selection.selectEngine(address)
            for address in range(2, 9):
                selection.selectEngine(address)
            wait_until(lambda: selection.count >= 10, "Newly discovered selections must enter the working set")
            targets_ready_at = monotonic()
            target_list = left.findChild(QObject, "deckTargetList")
            from PySide6.QtQml import QQmlExpression
            original_content_y = target_list.property("contentY")

            def list_expression(source):
                expression = QQmlExpression(QQmlEngine.contextForObject(target_list), target_list, source)
                value = expression.evaluate()
                assert not expression.hasError(), expression.error().toString()
                return value[0] if isinstance(value, tuple) else value

            def current_active_model():
                if (deck.left.workspace is not left or left.property("activeScope") != "ENGINE"
                        or not left.property("steamDeckLayout")
                        or visual_named(left, "deckTargetList") is not target_list):
                    return None
                sidebar = visual_named(left, "deckTargetSidebar")
                if (sidebar is None or sidebar.property("selection") is not selection
                        or sidebar.property("links") is not None):
                    return None
                expected = [row for row in selection.selectedEngines if row["scope"] == "ENGINE"]
                displayed = list_expression("JSON.stringify(model)")
                if (not isinstance(displayed, str) or json.loads(displayed) != expected
                        or target_list.property("count") != len(expected)):
                    return None
                return expected

            observe_roster_layout(window, lambda: [left, target_list] if current_active_model() is not None else None)
            assert target_list.property("overflow"), "Long target lists must remain scrollable"
            for target_index in range(target_list.property("count")):
                # Scroll once as an explicit action, then observe without further positioning writes.
                list_expression(f"positionViewAtIndex({target_index}, ListView.Contain)")
                def current_active_items():
                    expected = current_active_model()
                    if expected is None or target_index >= len(expected):
                        return None
                    candidate = list_expression(f"itemAtIndex({target_index})")
                    if candidate is None:
                        return None
                    expression = QQmlExpression(QQmlEngine.contextForObject(candidate), candidate,
                                               "JSON.stringify(modelData)")
                    value = expression.evaluate()
                    assert not expression.hasError(), expression.error().toString()
                    data = value[0] if isinstance(value, tuple) else value
                    if not isinstance(data, str) or json.loads(data) != expected[target_index]:
                        return None
                    candidate_name = visual_named(candidate, "activeTargetName")
                    candidate_state = visual_named(candidate, "activeTargetState")
                    dismiss_key = visual_named(candidate, candidate.objectName().replace(
                        "deckTarget-", "deckDismiss-", 1))
                    if candidate_name is None or candidate_state is None or dismiss_key is None:
                        return None
                    return [left, target_list, candidate, candidate_name.parentItem(),
                            candidate_name, candidate_state, dismiss_key]
                target = observe_roster_layout(window, current_active_items)[2]
                top = target.y() - target_list.property("contentY")
                assert top >= -.5 and top + target.height() <= target_list.height() + .5, (
                    "The explicitly positioned Active card must be inside its viewport")
                name = visual_named(target, "activeTargetName")
                state = visual_named(target, "activeTargetState")
                gap = state.y() - name.y() - name.height()
                assert target.height() < 106, "Pack Active tile lines without shrinking the dismiss key"
                dismiss = visual_named(target, target.objectName().replace("deckTarget-", "deckDismiss-", 1))
                assert dismiss.width() == dismiss.height() == 44
                gap_diagnostic = {
                    "gap": gap, "target": target.objectName(),
                    "target_size": [target.width(), target.height()],
                    "name_geometry": [name.x(), name.y(), name.width(), name.height()],
                    "state_geometry": [state.x(), state.y(), state.width(), state.height()],
                    "name_implicit_height": name.implicitHeight(), "state_implicit_height": state.implicitHeight(),
                    "same_parent": name.parentItem() is state.parentItem(),
                    "parent_size": [name.parentItem().width(), name.parentItem().height()],
                    "deck_layout": left.property("steamDeckLayout"),
                    "profile_changed_at": profile_changed_at, "targets_ready_at": targets_ready_at,
                    "frame_count": len(painted_frames),
                    "last_frame_at": painted_frames[-1] if painted_frames else None,
                    "frame_after_targets_ready": any(frame >= targets_ready_at for frame in painted_frames),
                    "exposed": window.isExposed(), "scene_graph_ready": window.isSceneGraphInitialized(),
                }
                if not 0 <= gap <= 3:
                    # Observe recovery only after the original failure is captured. This must
                    # still fail even if an asynchronously incubated delegate later settles.
                    def snapshot():
                        layout = name.parentItem()
                        return {
                            "at": monotonic(), "gap": state.y() - name.y() - name.height(),
                            "target_y": target.y(), "viewport_height": target_list.height(),
                            "content_y": target_list.property("contentY"),
                            "target_visible": target.isVisible(),
                            "target_component_complete": target.isComponentComplete(),
                            "layout_component_complete": layout.isComponentComplete(),
                            "layout_size": [layout.width(), layout.height()],
                            "name_geometry": [name.x(), name.y(), name.width(), name.height()],
                            "state_geometry": [state.x(), state.y(), state.width(), state.height()],
                            "frame_count": len(painted_frames),
                            "last_frame_at": painted_frames[-1] if painted_frames else None,
                        }
                    try:
                        gap_diagnostic["initial_delegate"] = snapshot()
                        window.requestUpdate()
                        QTest.qWait(60)
                        gap_diagnostic["after_next_frame_request"] = snapshot()
                        maximum_y = max(0, target_list.property("contentHeight") - target_list.height())
                        target_list.setProperty("contentY", min(maximum_y, max(0, target.y())))
                        window.requestUpdate()
                        QTest.qWait(60)
                        gap_diagnostic["after_scroll_into_view"] = snapshot()
                    except Exception as diagnostic_error:
                        gap_diagnostic["observation_error"] = repr(diagnostic_error)
                assert 0 <= gap <= 3, gap_diagnostic
            target_list.setProperty("contentY", original_content_y)
            window.requestUpdate()
            observe_scene(window)
            assert target_list.height() >= 4 * 106, "At least four complete target tiles should fit"
            target_list.setProperty("contentY", max(0, target_list.property("contentHeight") - target_list.height()))
            assert target_list.property("contentY") > 0
            target_list.setProperty("contentY", 0)
            observe_scene(window)
            dismiss = visual_named(left, "deckDismiss-ENGINE-7")
            assert dismiss is not None, "The first active target must be available to dismiss"
            point = dismiss.mapToScene(dismiss.boundingRect().center()).toPoint()
            QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, point)
            observe_scene(window)
            assert deck.left.cab.tmccId == 8, "Tapping dismiss must not select its row"
            assert any(row["tmccId"] == 7 for row in selection.selectedEngines), (
                "A quick tap must keep the active target")
            QTest.mousePress(window, Qt.LeftButton, Qt.NoModifier, point)
            try:
                assert dismiss.property("pressed"), "The hold must reach the native dismiss control"
                wait_until(lambda: not any(row["tmccId"] == 7 for row in selection.selectedEngines),
                           "A completed hold must dismiss the active target")
            finally:
                QTest.mouseRelease(window, Qt.LeftButton, Qt.NoModifier, point)
            observe_scene(window)
            assert deck.left.cab.tmccId == 8, "Dismissing a target must not select its row"
            assert not any(row["tmccId"] == 7 for row in selection.selectedEngines)
            deck.left.evaluate('operatingCabView.sidebarTrainRequested(41)')
            observe_selected_cab(window,deck.left,"TRAIN",41,lambda:[left])
            assert left.property("activeScope") == "TRAIN" and deck.left.cab.tmccId == 41
            check_state_tiles(left, expected_scope="TRAIN")
            assert left.findChild(QObject, "deckTargetSidebar").isVisible()
            assert not left.findChild(QObject, "trainLinkedCarBar").isVisible()
            links = deck.left.controllers["trainLinkController"]
            wait_until(lambda: [row["tmccId"] for row in links.rows] == [8])
            assert [row["tmccId"] for row in links.rows] == [8]
            assert target_list.property("count") == 1 + len(selection.activeTrains), (
                "The selected train's cars must precede only other active trains")
            assert selection.count >= 2, "Unrelated engines remain active outside the train's car list"
            target_list.setProperty("contentY", max(0, target_list.property("contentHeight") - target_list.height()))
            observe_scene(window)
            car = visual_named(left, "deckTarget-CAR-8")
            assert car is not None, "The linked-car tile must appear in the target column"
            point = car.mapToScene(car.boundingRect().center()).toPoint()
            QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, point)
            observe_scene(window)
            assert links.selectedId == 8, "Train-linked cars must remain selectable from the Deck column"
            deck.left.evaluate('operatingCabView.sidebarEngineRequested(1)')
            assert left.property("activeScope") == "ENGINE" and deck.left.cab.tmccId == 1
            scope_bar = left.findChild(QObject, "cabScopeBar")
            scope_events = []
            scope_bar.scopePressed.connect(lambda scope, keypad: scope_events.append((scope, keypad)))
            switch_key = visual_named(left, "scopeButton-SWITCH")
            point = switch_key.mapToScene(switch_key.boundingRect().center()).toPoint()
            scope_timer = classifier(switch_key)
            assert not scope_timer.property("running")
            pointer_event(window,QPointF(point),"press")
            pointer_event(window,QPointF(point),"release")
            assert scope_events[-1] == ("SWITCH", False), "Deck scope switches on release without a tap-window delay"
            fire_single_shot(scope_timer)
            assert len(scope_events) == 1, "The tap timer must not repeat navigation"
            # Establish the roster before the timed gesture. First-navigation latency
            # has its own unchanged benchmark; it must not consume the double-tap window.
            deck.left.evaluate('window.changeScope("ENGINE", false); window.changeScope("ENGINE", false)')
            from tests.ui.native_deck_support import wait_for_native_target
            engine_key, _ = wait_for_native_target(window, lambda: visual_named(left, "scopeButton-ENGINE"))
            first = engine_key.mapToScene(QPointF(10, engine_key.height() / 2)).toPoint()
            second = engine_key.mapToScene(QPointF(engine_key.width() - 10, engine_key.height() / 2)).toPoint()
"""
    + indent(SEQUENTIAL_DOUBLE_TAP, "            ")
    + r"""
            timer = next(child for child in engine_key.children()
                         if child.metaObject().indexOfProperty("firstTapTime") >= 0)
            sequential_double_tap(window, engine_key, engine_key, timer, engine_key.doubleClicked,
                                  (QPointF(first), QPointF(second)),
                                  current=lambda: visual_named(left, "scopeButton-ENGINE"))
            assert scope_events[-2:] == [("ENGINE", False), ("ENGINE", True)]
            wait_until(lambda: left.findChild(QObject, "engineTmccKeypad").property("visible"),
                       "A physical double tap must open the Engine keypad in the full Deck")
            deck.left.evaluate('engineCatalog.cancelTransientPanels()')
            pointer_event(window,QPointF(first),"press")
            fire_scope_hold(engine_key)
            pointer_event(window,QPointF(first),"release")
            assert not timer.property("running")
            assert scope_events[-1] == ("ENGINE", True)
            assert len(scope_events) == 4, "Immediate singles must retain double-tap and hold keypad gestures"
            deck.left.evaluate('engineCatalog.cancelTransientPanels()')
            left.setProperty("engineCatalogVisible", False)
            deck.left.evaluate('window.changeScope("SWITCH", false)')
            assert left.property("activeScope") == "SWITCH"
            assert right.property("activeScope") == "ENGINE"
            deck.left.evaluate('window.changeScope("ENGINE", false)')
            left.setProperty("engineCatalogVisible", False)
            deck.focusPane("left")
            assert left.property("inputActive")
            assert not right.property("inputActive")
            with patch.object(deck.left, "on_engine_command") as left_command, \
                 patch.object(deck.right, "on_engine_command") as right_command:
                deck._router.handle(DeckAction("bell", "focused", 1.0, "pressed"))
                left_command.assert_called_once()
                right_command.assert_not_called()
                deck.focusPane("right")
                deck._router.handle(DeckAction("bell", "focused", 1.0, "pressed"))
                right_command.assert_called_once()
            # Independent sticks retain their original pane targets.
            with patch.object(deck.left, "nudge_throttle", return_value=3) as left_nudge, \
                 patch.object(deck.right, "nudge_throttle", return_value=4) as right_nudge:
                deck._router.handle(DeckAction("throttle", "left", 1.0, "changed"))
                deck._router.handle(DeckAction("throttle", "right", 1.0, "changed"))
                deck._router.tick(10.0)
                deck._router.tick(10.1)
                left_nudge.assert_called_once()
                right_nudge.assert_called_once()
            # A focus change cancels an active repeat before resolving 'focused' again.
            with patch.object(deck.left, "on_engine_command") as left_command, \
                 patch.object(deck.right, "on_engine_command") as right_command:
                deck._router.handle(DeckAction("boost", "focused", 1.0, "pressed"))
                deck.focusPane("left")
                deck._router.tick(20.0)
                deck._router.tick(20.2)
                left_command.assert_not_called()
                assert right_command.call_count <= 1
            # Both panes have the same current widgets, while help blocks train commands.
            deck.showControls()
            observe_scene(window)
            assert deck.controlsVisible and deck.left.controls_visible
            with patch.object(deck.left, "on_engine_command") as command:
                deck._router.handle(DeckAction("bell", "focused", 1.0, "pressed"))
                command.assert_not_called()
            deck.closeControls()
            assert not deck.controlsVisible
            # Admin chords use the existing on-screen hold guard, including cancellation.
            deck.focusPane("right")
            deck.right.evaluate('window.manageVisible = true')
            observe_scene(window)
            admin = deck.right.controllers["managePyTrainController"]
            with patch.object(admin, "canRun", return_value=True), patch.object(admin, "run") as run:
                admin.changed.emit()
                observe_scene(window)
                key = right.findChild(QObject,"adminCommand-QUIT")
                guard = timer_at(key,3000)
                deck.right.on_admin_command("QUIT", True)
                assert key.property("pressed") and guard.property("running")
                deck.right.on_admin_command("QUIT", False)
                assert not key.property("pressed") and not guard.property("running")
                assert QMetaObject.invokeMethod(guard,"triggered",Qt.DirectConnection)
                run.assert_not_called()
                deck.right.on_admin_command("QUIT", True)
                disconnect = DeckAction("disconnect", "global", 0.0, "disconnected")
                with patch.object(deck._provider, "poll", return_value=[disconnect]):
                    deck.poll()
                assert not guard.property("running") and not key.property("pressed")
                assert QMetaObject.invokeMethod(guard,"triggered",Qt.DirectConnection)
                run.assert_not_called()
                deck.right.on_admin_command("QUIT", True)
                assert key.property("pressed")
                fire_single_shot(guard)
                run.assert_called_once_with("QUIT", False)
                deck.right.on_admin_command("QUIT", False)
            deck.right.evaluate('window.manageVisible = false')
            deck.focusPane("left")
            deck.left.evaluate('window.changeScope("ACCESSORY", false)')
            assert right.property("activeScope") == "ENGINE"
            assert window.property("title") == "PyTrain — Accessories"
        except BaseException:
            traceback.print_exc()
            failures.append(True)
        finally:
            app.quit()
    when_native_ready(app, checks,
                      window_query=lambda: native_window(app, 'deck'),
                      on_failure=failures.append)
    return app

"""
    + DECK_RUN
)


# Reuse hardware-isolated setup and teardown, with separate native scenarios for button behavior.
# noinspection SpellCheckingInspection
BUTTON_CHILD = (
    DECK_SETUP
    + r"""
from tests.ui.native_accessory_timing import observe_scene
from tests.ui.native_input_timing import deck_clock
from pytrain.pdi.pdi_state_store import PdiStateStore
from pytrain.pdi.pdi_req import PdiReq
pdi_store = PdiStateStore()
for scope, packet in (
    (CommandScope.ACC, "d1461903190000000202020303010100000000000000000077df"),
    (CommandScope.IRDA, "d13232033200000005ffff64df"),
    (CommandScope.ACC, "d13e14031400000001197ddf"),
):
    request = PdiReq.from_bytes(bytes.fromhex(packet))
    pdi_store.register_pdi_device(request)
    store.get_state(scope, request.tmcc_id).update(request)
from pytrain.pdi.bpc2_req import Bpc2Req
from pytrain.pdi.constants import PdiCommand, Bpc2Action
power_config = Bpc2Req(60, PdiCommand.BPC2_SET, Bpc2Action.CONFIG, mode=2)
pdi_store.register_pdi_device(power_config)
store.get_state(CommandScope.ACC, 60).update(power_config)
from pytrain.pdi.asc2_req import Asc2Req
from pytrain.pdi.constants import Asc2Action
relay_config = Asc2Req(90, PdiCommand.ASC2_RX, Asc2Action.CONFIG, mode=0)
pdi_store.register_pdi_device(relay_config)
store.get_state(CommandScope.ACC,90).update(relay_config)
for address in (20, 25, 50, 60, 90):
    state = store.get_state(CommandScope.ACC, address)
    state.initialize(CommandScope.ACC, address)
    state.comp_data.road_name = "Accessory " + str(address)
store.get_state(CommandScope.ACC, 50)._parent = store.get_state(CommandScope.IRDA, 50)
# A held roster stick must have room to advance without local accessory configuration.
for address in range(70, 82):
    state = store.get_state(CommandScope.ACC, address)
    state.initialize(CommandScope.ACC, address)
    state.comp_data.road_name = "Navigation accessory " + str(address)

def factory(argv):
    app = QGuiApplication(argv)
    def checks():
        try:
            from contextlib import ExitStack
            from types import SimpleNamespace
            from pytrain_ui.controls.steam_deck_input import SteamDeckInputProvider
            from PySide6.QtQml import QQmlEngine
            window = native_window(app, 'deck')
            deck = QQmlEngine.contextForObject(window).contextProperty("deckController")
            deck._timer.stop()
            for target, pane in (("left", deck.left), ("right", deck.right)):
                deck.focusPane(target)
                for scope, view in (("ENGINE", "engineCatalog"), ("TRAIN", "engineCatalog"),
                                    ("SWITCH", "switchOpsView"), ("ROUTE", "routeOpsView"),
                                    ("ACCESSORY", "accessoryCatalog")):
                    pane.evaluate(
                        'window.changeScope("'
                        + scope
                        + '", false); window.engineCatalogVisible = true; window.controllerNavigate(0, -1)'
                    )
                    observe_scene(window)
                    pane.evaluate(view + '.openSearchSort()')
                    observe_scene(window)
                    assert pane.popup_visible and not pane.catalog_visible, scope
                    before = pane.evaluate('window.controllerRoster.inputRoster.currentIndex')
                    with ExitStack() as mocks:
                        operations = [mocks.enter_context(patch.object(controller, name)) for controller, name in (
                            (pane.cab, "selectAddress"),
                            (pane.controllers["switchOpsController"], "operateSwitch"),
                            (pane.controllers["routeOpsController"], "fireRoute"),
                            (pane.controllers["accessoryCatalogController"], "quickAction"),
                            (pane.controllers["accessoryCatalogController"], "setSensorSequence"),
                        )]
                        for name, button in (
                            ("dpad_down", None),
                            ("dpad_right", None),
                            ("dpad_left", None),
                            ("sequence_control", 0),
                            ("horn", 3),
                            ("startup", None),
                            ("shutdown", None),
                        ):
                            deck._router.handle(DeckAction(name, target, 1.0, "pressed", button))
                            deck._router.handle(DeckAction(name, target, 0.0, "released", button))
                        pane.evaluate('window.controllerNavigate(1); window.controllerSelect()')
                        assert pane.evaluate('window.controllerRoster.inputRoster.currentIndex') == before, scope
                        assert pane.evaluate(view + '.searchSortOpen'), scope
                        for operation in operations:
                            operation.assert_not_called()
                    # X dismisses the nested address keypad, then its Search/Sort parent.
                    pane.evaluate(view + '.openTmccKeypad()')
                    observe_scene(window)
                    assert pane.popup_visible
                    for remaining in (True, False):
                        deck._router.handle(DeckAction("reset", target, 1.0, "pressed", 2))
                        deck._router.handle(DeckAction("reset", target, 0.0, "released", 2))
                        observe_scene(window)
                        assert pane.evaluate(view + '.searchSortOpen') == remaining, scope
                    assert not pane.popup_visible, scope
                    # A standalone address keypad is also modal and closes with X.
                    pane.evaluate(view + '.openTmccKeypad()')
                    assert pane.popup_visible and not pane.catalog_visible
                    deck._router.handle(DeckAction("reset", target, 1.0, "pressed", 2))
                    deck._router.handle(DeckAction("reset", target, 0.0, "released", 2))
                    assert not pane.popup_visible
                    pane.evaluate(view + '.openSearchSort()')
                    observe_scene(window)
                    field_name = (
                        "engineRosterSearchField"
                        if scope in ("ENGINE", "TRAIN")
                        else "deck"
                        + {"SWITCH": "Switch", "ROUTE": "Route", "ACCESSORY": "Accessory"}[scope]
                        + "RosterSearchField"
                    )
                    field = pane.workspace.findChild(QObject, field_name)
                    field.setProperty("touchKeyboardEnabled", True)
                    QTest.mouseClick(
                        window, Qt.LeftButton, Qt.NoModifier, field.mapToScene(field.boundingRect().center()).toPoint()
                    )
                    observe_scene(window)
                    assert field.property("keyboardOpen"), scope
                    deck._router.handle(DeckAction("reset", target, 1.0, "pressed", 2))
                    deck._router.handle(DeckAction("reset", target, 0.0, "released", 2))
                    assert not field.property("keyboardOpen") and pane.evaluate(view + '.searchSortOpen'), scope
                    deck._router.handle(DeckAction("reset", target, 1.0, "pressed", 2))
                    deck._router.handle(DeckAction("reset", target, 0.0, "released", 2))
                    assert not pane.popup_visible
                    deck._router.clear()
                # Menu opens the roster, then returns to the retained Engine or Train cab.
                for scope, address in (("ENGINE", 1), ("TRAIN", 41)):
                    assert pane.cab.selectAddress(scope, address)
                    pane.evaluate('window.changeScope("' + scope + '", false); window.engineCatalogVisible = false')
                    for visible in (True, False, True, False):
                        deck._router.handle(DeckAction("scope_catalog", target, 1.0, "pressed", 7))
                        assert pane.workspace.property("engineCatalogVisible") == visible
                        assert pane.cab.tmccId == address and pane.cab.scope == scope
                    pane.evaluate('cabMenu.open()')
                    assert pane.popup_visible
                    deck._router.handle(DeckAction("scope_catalog", target, 1.0, "pressed", 7))
                    assert pane.workspace.property("engineCatalogVisible") and not pane.popup_visible
                    deck._router.handle(DeckAction("scope_catalog", target, 1.0, "pressed", 7))
                    assert not pane.workspace.property("engineCatalogVisible")
                # Joystick Right stays inert in a roster; D-pad Right and A are the confirm keys.
                pane.evaluate('window.engineCatalogVisible = true; window.controllerNavigate(0, -1)')
                with patch.object(pane.cab, "selectAddress") as select:
                    deck._router.handle(DeckAction("direction", target, 1.0, "changed"))
                    deck._router.handle(DeckAction("direction", target, 0.0, "changed"))
                    select.assert_not_called()
                deck._router.clear()
                # Highlight changes must not cancel a held accessory-roster stick.
                pane.evaluate('window.changeScope("ACCESSORY", false); window.controllerNavigate(0, -1)')
                deck._router.clear()
                deck._tokens = None
                with (
                    patch.object(deck._provider, "poll", return_value=[]),
                    deck_clock(100.0) as navigation_clock,
                ):
                    deck.poll()
                    deck._router.handle(DeckAction("throttle", target, -1.0, "changed"))
                    for _ in range(4):
                        navigation_clock.advance(.25)
                        deck.poll()
                    first = pane.evaluate("window.controllerRoster.inputRoster.currentIndex")
                    for _ in range(4):
                        navigation_clock.advance(.25)
                        deck.poll()
                    assert first > 0
                    assert pane.evaluate("window.controllerRoster.inputRoster.currentIndex") > first, (
                        scope, target, first, pane.evaluate("window.controllerRoster.inputRoster.count"))
                deck._router.clear()
                # The face keys operate the highlighted switch/route; sticks still navigate.
                for scope, controller_name, method in (("SWITCH", "switchOpsController", "operateSwitch"),
                                                        ("ROUTE", "routeOpsController", "fireRoute")):
                    pane.evaluate('window.changeScope("' + scope + '", false); window.controllerNavigate(0, -1)')
                    observe_scene(window)
                    with patch.object(pane.controllers[controller_name], method) as operate:
                        deck._router.handle(DeckAction("sequence_control", target, 1.0, "pressed", 0))
                        deck._router.handle(DeckAction("sequence_control", target, 0.0, "released", 0))
                        if scope == "SWITCH":
                            operate.assert_called_once_with(12, "THRU")
                        else:
                            operate.assert_called_once_with(12)
                        operate.reset_mock()
                        deck._router.handle(DeckAction("reset", target, 1.0, "pressed", 2))
                        deck._router.handle(DeckAction("reset", target, 0.0, "released", 2))
                        if scope == "SWITCH":
                            operate.assert_called_once_with(12, "OUT")
                        else:
                            operate.assert_not_called()
                        operate.reset_mock()
                        deck._router.handle(DeckAction("dpad_right", target, 1.0, "pressed"))
                        if scope == "SWITCH":
                            operate.assert_called_once_with(12, "THRU")
                        else:
                            operate.assert_called_once_with(12)
                    deck._router.clear()
                # Real LCS metadata supplies Sensor Track sequence options and initial state.
                pane.evaluate(
                    (
                        'window.changeScope("ACCESSORY", false); window.activeAccessoryKey = "irda:50"; '
                        'window.accessoryOperatingVisible = true'
                    )
                )
                observe_scene(window)
                assert pane.accessory["kind"] == "SENSOR"
                assert pane.accessory["sequence"] == 5
                sensor_list = visual_named(pane.workspace, "sensorSequenceList")
                with patch.object(pane.controllers["accessoryCatalogController"], "setSensorSequence") as write:
                    deck._router.handle(DeckAction("dpad_down", target, 1.0, "pressed"))
                    deck._router.handle(DeckAction("dpad_down", target, 0.0, "released"))
                    observe_scene(window)
                    assert sensor_list.property("currentIndex") == 6
                    assert visual_named(pane.workspace, "sensorSequence-6").property("selected")
                    write.assert_not_called()
                    deck._router.handle(DeckAction("sequence_control", target, 1.0, "pressed", 0))
                    write.assert_called_once_with("irda:50", 6)
                    assert not pane.workspace.property("accessoryOperatingVisible")
                    pane.evaluate('window.accessoryOperatingVisible = true')
                    deck._router.handle(DeckAction("dpad_down", target, 1.0, "pressed"))
                    deck._router.handle(DeckAction("dpad_down", target, 1.0, "pressed"))
                    deck._router.handle(DeckAction("dpad_right", target, 1.0, "pressed"))
                    assert write.call_args.args == ("irda:50", 7)
                    assert not pane.workspace.property("accessoryOperatingVisible")
                    pane.evaluate('window.accessoryOperatingVisible = true')
                    deck._router.handle(DeckAction("dpad_down", target, 1.0, "pressed"))
                    deck._router.handle(DeckAction("reset", target, 1.0, "pressed", 2))
                    assert not pane.workspace.property("accessoryOperatingVisible")
                    assert write.call_count == 2, "Cancel must not undo an applied Sensor Track choice"
                    assert write.call_args.args == ("irda:50", 7)
                    count = write.call_count
                    deck._router.handle(DeckAction("reset", target, 1.0, "pressed", 2))
                    assert write.call_count == count, "Cancel never writes an earlier choice"
                    pane.on_sensor_track_step(1)
                    pane.evaluate('window.accessoryOperatingVisible = false')
                    assert pane.evaluate('window.controllerSensorChoice') == -1
                    pane.evaluate('window.accessoryOperatingVisible = true')
                    observe_scene(window)
                    assert pane.evaluate('window.controllerSensorApplied') == -1
                    assert sensor_list.property("currentIndex") == 5
                # Roster keys operate the highlighted relay without navigating to its device image.
                pane.evaluate('window.changeScope("ACCESSORY", false); window.accessoryOperatingVisible = false; '
                              'accessoryCatalog.showUnnamedAccessories = true; accessoryCatalog.clearSearch()')
                observe_scene(window)  # Complete the previous panel's queued roster-position restoration.
                relay_controller = pane.controllers["accessoryCatalogController"]
                for kind in ("BPC2", "ASC2"):
                    pane.evaluate('accessoryCatalog.typeFilter = "ALL"')
                    observe_scene(window)
                    pane.evaluate('window.controllerNavigate(0, -1); window.controllerNavigate('
                                  'window.controllerRows.findIndex(row => row.kind === "' + kind + '" && '
                                  'row.quickActions.some(action => action.key === "ON")))')
                    row = pane.input_state["row"]
                    assert row["kind"] == kind and pane.catalog_context == "relay_catalog", (kind,pane.input_state)
                    with patch.object(relay_controller,"quickAction") as operate, \
                         patch.object(relay_controller,"holdQuickAction") as hold:
                        for name, button, expected in (("sequence_control",0,"ON"),("reset",2,"OFF"),
                                                       ("dpad_right",None,"ON"),("dpad_left",None,"OFF")):
                            deck._router.handle(DeckAction(name,"focused",1.,"pressed",button))
                            deck._router.handle(DeckAction(name,"focused",0.,"released",button))
                            assert operate.call_args.args == (expected,row["primaryTmccId"],kind)
                            assert not pane.workspace.property("accessoryOperatingVisible")
                        deck._router.handle(DeckAction("bell","focused",1.,"pressed",1))
                        if kind == "ASC2":
                            hold.assert_called_once_with(row["primaryTmccId"],True)
                            assert pane.evaluate('accessoryCatalog.powerStateFor(' + repr(row["key"]) + ')') == "on"
                            other_target = "right" if target == "left" else "left"
                            deck.focusPane(other_target)
                        deck._router.handle(DeckAction("bell","focused",0.,"released",1))
                        if kind == "ASC2":
                            assert hold.call_args.args == (row["primaryTmccId"],False)
                            assert hold.call_count == 2
                        else:
                            hold.assert_not_called()
                        deck.focusPane(target)
                    deck._router.handle(DeckAction("horn","focused",1.,"pressed",3))
                    deck._router.handle(DeckAction("horn","focused",0.,"released",3))
                    assert pane.workspace.property("stateInfoVisible"), "Y opens the relay record editor"
                    deck._router.handle(DeckAction("reset","focused",1.,"pressed",2))
                    assert not pane.popup_visible
                pane.evaluate('accessoryCatalog.typeFilter = "ALL"')
                for scope in ("SWITCH","ROUTE"):
                    pane.evaluate('window.changeScope("' + scope + '", false); window.controllerNavigate(0, -1)')
                    with patch.object(pane.controllers["switchOpsController"],"operateSwitch") as throw, \
                         patch.object(pane.controllers["routeOpsController"],"fireRoute") as align:
                        deck._router.handle(DeckAction("horn","focused",1.,"pressed",3))
                        deck._router.handle(DeckAction("horn","focused",0.,"released",3))
                        assert pane.popup_visible, "Y opens the existing " + scope + " editor"
                        throw.assert_not_called()
                        align.assert_not_called()
                        deck._router.handle(DeckAction("reset","focused",1.,"pressed",2))
                        assert not pane.popup_visible
                pane.evaluate('window.changeScope("ACCESSORY", false); window.accessoryOperatingVisible = true')
                # Trigger timing uses the same real router callback as the physical provider.
                for kind in ("BPC2", "ASC2"):
                    rows = pane.controllers["accessoryCatalogController"].rows
                    assert any(row["kind"] == kind for row in rows), (kind, rows)
                    key = next(row["key"] for row in rows if row["kind"] == kind)
                    pane.workspace.setProperty("activeAccessoryKey", key)
                    observe_scene(window)
                    assert pane.trigger_commands_immediate
                    events = []
                    pygame = SimpleNamespace(
                        JOYAXISMOTION=1, JOYBUTTONDOWN=2, JOYBUTTONUP=3, JOYDEVICEADDED=4, JOYDEVICEREMOVED=5
                    )
                    pygame.event = SimpleNamespace(get=lambda: list(events))
                    provider = SteamDeckInputProvider(
                        deck._profile, pygame_module=pygame, fires_on_press=deck._router.fires_on_press
                    )
                    with patch.object(pane.controllers["accessoryCatalogController"], "quickAction") as operate:
                        for axis, expected in ((2, "OFF"), (5, "ON")):
                            events[:] = [SimpleNamespace(type=1, axis=axis, value=1.0)]
                            for action in provider.poll(): deck._router.handle(action)
                            assert operate.call_args.args[0] == expected
                            count = operate.call_count
                            events[:] = [SimpleNamespace(type=1, axis=axis, value=-1.0)]
                            for action in provider.poll(): deck._router.handle(action)
                            assert operate.call_count == count, "Release must not duplicate On/Off"
                relay_key = next(row["key"] for row in relay_controller.rows if row["kind"] == "ASC2" and
                                 any(action["key"] == "HOLD" for action in row["quickActions"]))
                pane.workspace.setProperty("activeAccessoryKey", relay_key)
                assert pane.accessory["kind"] == "ASC2"
                with patch.object(relay_controller,"holdQuickAction") as hold:
                    pane.on_asc2_momentary(True)
                    pane.on_asc2_momentary(False)
                    assert hold.call_count == 2, "Operating panels retain their momentary path"
                pane.evaluate('window.changeScope("ENGINE", false); window.engineCatalogVisible = false')
                assert not pane.trigger_commands_immediate, "Engine triggers retain short/long behavior"
                deck._router.clear()
            help_text = deck.controlsText
            for label in ("A:", "B:", "X:", "Y:", "L1:", "R1:", "L2:", "R2:", "R4:", "L4:", "R5:", "L5:",
                          "View:", "Menu:", "L3:", "R3:", "L1 + R1", "L3 + R3", "L1 + X", "L1 + Y", "L1 + B", "L1 + A",
                          "HALT", "Sensor Track", "BPC2/ASC2", "Rosters", "Up:", "Down:"):
                assert label in help_text, label
        except BaseException:
            traceback.print_exc()
            failures.append(True)
        finally:
            app.quit()
    when_native_ready(app, checks,
                      window_query=lambda: native_window(app, 'deck'),
                      on_failure=failures.append)
    return app

"""
    + DECK_RUN
)


# Real touch events must scroll the actual Admin panel without starting a guarded command.
# noinspection SpellCheckingInspection
ADMIN_SCROLL_CHILD = (
    DECK_SETUP
    + r"""
from threading import Event
from PySide6.QtCore import QThread, Slot
from pytrain_ui.qt import admin_controller as admin_module
from pytrain_ui.qt import network_monitor as network_module

# Control external inputs, retaining the real queued producer/application paths.
ADMIN_READING = ("PyTrain Server fixture", "Admin fixture layout", True, False)
ADMIN_UPDATE = "Controlled PyCab update information\nPublished fixture status\nCurrent release\nLocal device\nReady"
ADMIN_NETWORK = network_module.NetworkReading(address="192.0.2.10")
admin_publications, network_publications = {}, {}
admin_update_gates = {}
original_status_apply = admin_module.AdminController._apply_status
original_update_apply = admin_module.AdminController._apply_update_status
original_network_apply = network_module.NetworkMonitor._apply


@Slot(object)
def apply_admin_status(owner, reading):
    assert QThread.currentThread() is owner.thread(), "Admin results must apply on the GUI owner thread"
    original_status_apply(owner, reading)
    if not owner._closed and owner._reading == reading:
        admin_publications.setdefault(id(owner), {})["status"] = reading


@Slot(object, object)
def apply_admin_update(owner, result, error):
    assert QThread.currentThread() is owner.thread(), "Admin results must apply on the GUI owner thread"
    original_update_apply(owner, result, error)
    if not owner._closed and error is None and owner.updateStatus == result:
        admin_publications.setdefault(id(owner), {})["update"] = result


@Slot(int, object)
def apply_admin_network(owner, generation, reading):
    assert QThread.currentThread() is owner.thread(), "Admin results must apply on the GUI owner thread"
    original_network_apply(owner, generation, reading)
    if (not owner._closed.is_set() and owner._owners and generation == owner._generation
            and owner.reading == reading.as_map()):
        network_publications[id(owner)] = (generation, reading.as_map())


def held_admin_update(gate, owner_key, work):
    # This worker closure holds only detached work, an Event and a scalar owner key.
    assert gate.wait(10), f"Admin {owner_key} initial panel layout did not release its update result"
    return work()


def release_admin_updates():
    for gate in tuple(admin_update_gates.values()):
        gate.set()


class ObservedAdminController(admin_module.AdminController):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        gate, owner_key, check = Event(), id(self), self._update_check
        admin_update_gates[owner_key] = gate
        self._update_check = lambda: held_admin_update(gate, owner_key, check)

    @Slot(object)
    def _apply_status(self, reading):
        apply_admin_status(self, reading)

    @Slot(object, object)
    def _apply_update_status(self, result, error):
        apply_admin_update(self, result, error)


class ObservedNetworkMonitor(network_module.NetworkMonitor):
    @Slot(int, object)
    def _apply(self, generation, reading):
        apply_admin_network(self, generation, reading)


def factory(argv):
    app = QGuiApplication(argv)
    def checks():
        try:
            from PySide6.QtCore import QPoint
            from PySide6.QtQml import QQmlEngine
            window = native_window(app, 'deck')
            deck = QQmlEngine.contextForObject(window).contextProperty("deckController")
            deck._timer.stop()
            touch = QTest.createTouchDevice()
            from tests.ui.native_deck_support import wait_for_native_layout as observe_admin_layout
            from tests.ui.native_deck_support import wait_for_native_target as ready_admin_target

            def admin_graph(pane, workspace, controller):
                if (pane.workspace is not workspace or not workspace.property("manageVisible")
                        or not pane.input_state.get("manageScroll")):
                    return None
                names = {"panel": "managePyTrainPanel", "scroll": "managePyTrainScroll",
                         "hint": "managePyTrainScrollHint", "bar": "managePyTrainScrollBar",
                         "close": "managePyTrainCloseButton", "body": "managePyTrainBody",
                         "update": "managePyCabUpdateStatus", "version": "managePyTrainVersion",
                         "network": "networkCard"}
                graph = {key: workspace.findChild(QObject, name) for key, name in names.items()}
                if any(item is None for item in graph.values()) or graph["panel"].property("admin") is not controller:
                    return None
                graph["flick"] = graph["scroll"].property("contentItem")
                return graph if graph["flick"] is not None else None

            def admin_map(value):
                if not isinstance(value, dict):
                    value = value.toVariant()
                assert isinstance(value, dict), "Admin network binding must expose an actual map"
                return value

            def current_admin_publication(pane, workspace, controller):
                graph = admin_graph(pane, workspace, controller)
                if graph is None:
                    return None
                published = admin_publications.get(id(controller), {})
                network = controller.network
                current_network = network_publications.get(id(network))
                if (published.get("status") != ADMIN_READING or published.get("update") != ADMIN_UPDATE
                        or current_network != (network._generation, ADMIN_NETWORK.as_map())):
                    return None
                # The shared network has its own notify path; panel.revision is NOT its generation.
                if (graph["panel"].property("revision") <= 0
                        or graph["version"].property("text") != controller.versionSummary
                        or graph["update"].property("text") != ADMIN_UPDATE
                        or admin_map(graph["network"].property("reading")) != ADMIN_NETWORK.as_map()):
                    return None
                return graph

            def publish_after_admin_layout(pane, workspace, controller):
                gate = admin_update_gates[id(controller)]
                assert not gate.is_set(), "Each Admin producer result is released once after its own initial layout"
                observe_admin_layout(window, lambda: admin_layout_items(pane, workspace, controller))
                initial = admin_graph(pane, workspace, controller)
                assert initial is not None
                previous_revision = initial["panel"].property("revision")
                initial_extent = (initial["body"].property("implicitHeight"),
                                  initial["flick"].property("contentHeight"))
                assert "update" not in admin_publications.get(id(controller), {})
                gate.set()
                wait_until(lambda: current_admin_publication(pane, workspace, controller) is not None,
                           "Current Admin producer results must reach their originating panel bindings")
                observe_admin_layout(window, lambda: admin_layout_items(pane, workspace, controller))
                current = current_admin_publication(pane, workspace, controller)
                assert current is not None and current["panel"].property("revision") > previous_revision
                published_extent = (current["body"].property("implicitHeight"),
                                    current["flick"].property("contentHeight"))
                assert published_extent[0] > initial_extent[0], (
                    "The controlled multi-line status must change real body size")
                assert published_extent[1] > initial_extent[1], "The real scroll extent must reflect that publication"
                print("ADMIN_UPDATE_TRANSITION", id(controller), initial_extent, published_extent, flush=True)

            def admin_extent(pane, workspace, controller):
                graph = current_admin_publication(pane, workspace, controller)
                assert graph is not None, "Current Admin producer data must be bound before measuring its extent"
                scroll, flick = graph["scroll"], graph["flick"]
                flick_range = flick.property("contentHeight") - flick.height()
                hint_range = scroll.property("contentHeight") - scroll.property("availableHeight")
                assert abs(flick_range - hint_range) <= .5, "Admin scroll and hint ranges must describe the same view"
                return (graph["panel"].property("revision"), graph["body"].property("implicitHeight"),
                        flick.property("contentHeight"), flick.height(), flick.property("originY"),
                        scroll.property("contentHeight"), scroll.property("availableHeight"),
                        network_publications[id(controller.network)][0])

            def admin_layout_items(pane, workspace, controller):
                graph = admin_graph(pane, workspace, controller)
                if graph is None:
                    return None
                return [workspace, *[graph[key] for key in ("panel", "scroll", "flick", "close", "body")],
                        *[graph[key] for key in ("hint", "bar") if graph[key].isVisible()]]

            def position_admin(pane, workspace, controller, flick, value):
                extent = admin_extent(pane, workspace, controller)
                before, changed, issued = flick.property("contentY"), [], [False]
                def observed():
                    if issued[0]:
                        changed.append(True)
                flick.contentYChanged.connect(observed)
                try:
                    issued[0] = True
                    flick.setProperty("contentY", value)
                    wait_until(lambda: before == value or bool(changed),
                               "The current Admin scroll action must be admitted")
                    observe_admin_layout(window, lambda: admin_layout_items(pane, workspace, controller))
                    graph = admin_graph(pane, workspace, controller)
                    assert graph is not None and graph["flick"] is flick
                    assert admin_extent(pane, workspace, controller) == extent, (
                        "Admin content changed after the one scroll action; do not retarget a stale extent")
                except BaseException as primary:
                    try:
                        assert flick.contentYChanged.disconnect(observed) is not False
                    except BaseException as cleanup:
                        primary.add_note("Admin position cleanup failed: " + type(cleanup).__name__)
                    raise
                else:
                    assert flick.contentYChanged.disconnect(observed) is not False

            def observe_admin_drag(pane, workspace, controller, flick, gesture):
                changed, issued = [], [False]
                def observed():
                    if issued[0]:
                        changed.append(True)
                flick.contentYChanged.connect(observed)
                try:
                    issued[0] = True
                    gesture()
                    wait_until(lambda: bool(changed) and not any(flick.property(key)
                               for key in ("dragging", "moving", "flicking")),
                               "The originating Admin drag must move and finish its actual motion")
                    graph = admin_graph(pane, workspace, controller)
                    assert graph is not None and graph["flick"] is flick
                    observe_admin_layout(window, lambda: admin_layout_items(pane, workspace, controller))
                    graph = admin_graph(pane, workspace, controller)
                    assert graph is not None and graph["flick"] is flick
                    assert not any(flick.property(key) for key in ("dragging", "moving", "flicking"))
                except BaseException as primary:
                    try:
                        assert flick.contentYChanged.disconnect(observed) is not False
                    except BaseException as cleanup:
                        primary.add_note("Admin drag cleanup failed: " + type(cleanup).__name__)
                    raise
                else:
                    assert flick.contentYChanged.disconnect(observed) is not False

            for target, pane in (("left", deck.left), ("right", deck.right)):
                deck.focusPane(target)
                workspace = pane.workspace
                controller = pane.controllers["managePyTrainController"]
                workspace.setProperty("manageVisible", True)
                publish_after_admin_layout(pane, workspace, controller)
                graph = admin_graph(pane, workspace, controller)
                assert graph is not None
                scroll, flick = graph["scroll"], graph["flick"]
                assert flick.property("contentHeight") > flick.height()
                hint = pane.workspace.findChild(QObject, "managePyTrainScrollHint")
                bar = pane.workspace.findChild(QObject, "managePyTrainScrollBar")
                close = pane.workspace.findChild(QObject, "managePyTrainCloseButton")
                assert hint.isVisible() and hint.property("text") == "More below ▼"
                assert bar.isVisible() and bar.width() == 14
                gap = close.mapToScene(QPointF(0,0)).y() - scroll.mapToScene(QPointF(0,scroll.height())).y()
                assert gap <= 40, "Use more of the former footer gap for scrolling"
                position_admin(pane, workspace, controller, flick, flick.property("contentHeight") - flick.height())
                assert hint.property("text") == "▲ More above"
                position_admin(pane, workspace, controller, flick, flick.property("contentHeight") / 3)
                assert hint.property("text") == "More below ▼", "Show one hint while mid-scroll"
                position_admin(pane, workspace, controller, flick, 0)
                admin = controller
                with (patch.object(admin, "canRun", return_value=True), patch.object(admin, "run") as run,
                      patch("pytrain_ui.qt.admin_controller.Thread") as command_jobs):
                    panel = graph["panel"]
                    previous_revision = panel.property("revision")
                    admin.changed.emit()
                    wait_until(lambda: panel.property("revision") > previous_revision,
                               "The current Admin view must acknowledge its controller availability")
                    observe_admin_layout(window, lambda: admin_layout_items(pane, workspace, controller))
                    for use_touch, start_on_button in ((False, False), (False, True), (True, False), (True, True)):
                        position_admin(pane, workspace, controller, flick, 0)
                        if start_on_button:
                            button = pane.workspace.findChild(QObject, "reloadDatabaseButton")
                            current_button, point = ready_admin_target(window, lambda: button
                                if admin_graph(pane, workspace, controller) is not None
                                and workspace.findChild(QObject, "reloadDatabaseButton") is button else None)
                            assert current_button is button
                        else:
                            point = flick.mapToScene(QPointF(flick.width() / 2, flick.height() * .65)).toPoint()
                        def perform_drag():
                            if use_touch:
                                QTest.touchEvent(window, touch).press(0, point, window).commit()
                            else:
                                QTest.mousePress(window, Qt.LeftButton, pos=point)

                            from tests.ui.native_accessory_timing import observe_scene
                            observe_scene(window)
                            for distance in (25, 55, 90):
                                if use_touch:
                                    QTest.touchEvent(window, touch).move(
                                    0, point - QPoint(0, distance), window).commit()
                                else:
                                    QTest.mouseMove(window, point - QPoint(0, distance))
                                observe_scene(window)
                            if use_touch:
                                QTest.touchEvent(window, touch).release(0, point - QPoint(0, 90), window).commit()
                            else:
                                QTest.mouseRelease(window, Qt.LeftButton, pos=point - QPoint(0, 90))
                        observe_admin_drag(pane, workspace, controller, flick, perform_drag)
                        assert flick.property("contentY") > 20, (
                            target,
                            use_touch,
                            start_on_button,
                            flick.property("interactive"),
                            flick.height(),
                            flick.property("contentHeight"),
                        )
                        run.assert_not_called()
                        command_jobs.assert_not_called()
                        if start_on_button:
                            assert button.property("deferForHold") and button.property("holdThreshold") == 1000
                            assert not button.property("pressed") and not button.property("holdTriggered")
                    flick.setProperty("interactive", False)
                    flick.setProperty("interactive", True)
                    flick.setProperty("contentY", 0)
                    other = deck.right if target == "left" else deck.left
                    other_before = (
                        other.workspace.findChild(QObject, "managePyTrainScroll")
                        .property("contentItem")
                        .property("contentY")
                    )
                    deck._router.clear()
                    deck._router.handle(DeckAction("throttle", target, -1.0, "changed"))
                    deck._router.tick(100.0)
                    deck._router.tick(100.25)
                    assert flick.property("contentY") > 0, "The pane's vertical stick must scroll Admin"
                    assert (
                        other.workspace.findChild(QObject, "managePyTrainScroll")
                        .property("contentItem")
                        .property("contentY")
                        == other_before
                    )
                    deck._router.handle(DeckAction("throttle", target, 0.0, "changed"))
                    stopped = flick.property("contentY")
                    deck._router.tick(100.5)
                    assert flick.property("contentY") == stopped
                    deck._router.handle(DeckAction("throttle", target, 1.0, "changed"))
                    deck._router.tick(100.75)
                    assert flick.property("contentY") < stopped, "Reverse stick travel must scroll back up"
                    deck._router.handle(DeckAction("throttle", target, 0.0, "changed"))
                    flick.setProperty("contentY", 0)
                    deck._router.handle(DeckAction("quilling_horn", target, .2, "changed"))
                    deck._router.handle(DeckAction("quilling_horn", target, .5, "changed"))
                    assert flick.property("contentY") > 0, "The pane's trackpad must also scroll Admin"
                    stopped = flick.property("contentY")
                    deck._router.handle(DeckAction("quilling_horn", target, 0.0, "changed"))
                    assert flick.property("contentY") == stopped
                    run.assert_not_called()
                    command_jobs.assert_not_called()
                closed = []
                panel = pane.workspace.findChild(QObject, "managePyTrainPanel")
                panel.closeRequested.connect(lambda: closed.append(True))
                deck._router.handle(DeckAction("reset", target, 1.0, "pressed", 2))
                deck._router.handle(DeckAction("reset", target, 0.0, "released", 2))
                assert closed == [True], "Physical X must use the on-screen Close action"
                assert not pane.workspace.property("manageVisible")
                deck._router.clear()
        except BaseException:
            traceback.print_exc()
            failures.append(True)
        finally:
            release_admin_updates()
            app.quit()
    when_native_ready(app, checks,
                      window_query=lambda: native_window(app, 'deck'),
                      on_failure=failures.append)
    return app

"""
    + r"""
with patch.object(admin_module, "check_gui_update", return_value=ADMIN_UPDATE), \
     patch.object(admin_module, "installed_flatpak_tag", return_value=None), \
     patch.object(admin_module.AdminController, "_read_status", return_value=ADMIN_READING), \
     patch.object(admin_module, "AdminController", ObservedAdminController), \
     patch.object(network_module, "read_network", return_value=ADMIN_NETWORK), \
     patch.object(network_module, "NetworkMonitor", ObservedNetworkMonitor):
    try:
"""
    + "\n".join("        " + line for line in DECK_RUN.splitlines())
    + r"""
    finally:
        release_admin_updates()
"""
)


# Compare real TMCC and Legacy ranges through the Qt display and router timing.
# noinspection SpellCheckingInspection
THROTTLE_CHILD = (
    DECK_SETUP
    + r"""
from tests.ui.native_cab_readiness import observe_selected_cab
from tests.ui.native_accessory_timing import observe_scene
from pytrain.db.comp_data import encode_tmcc_speed
from pytrain.protocol.constants import LEGACY_CONTROL_TYPE
for address, legacy in ((1, False), (2, True)):
    state = store.get_state(CommandScope.ENGINE, address)
    state.comp_data.control_type = LEGACY_CONTROL_TYPE if legacy else 1
    state.comp_data.speed = encode_tmcc_speed(3, legacy)
    state.comp_data.target_speed = encode_tmcc_speed(180 if legacy else 25, legacy)
    state.comp_data.max_speed = 255
    state.comp_data.speed_limit = 255

def factory(argv):
    app = QGuiApplication(argv)
    def checks():
        try:
            from types import SimpleNamespace
            from unittest.mock import PropertyMock
            from PySide6.QtQml import QQmlEngine
            from pytrain_ui.controls.steam_deck_input import ThrottleCommit
            window = native_window(app, 'deck')
            deck = QQmlEngine.contextForObject(window).contextProperty("deckController")
            deck._timer.stop()
            assert deck._profile.throttle_commit is ThrottleCommit.DWELL
            fractions = []
            for target, pane, address, maximum in (("left", deck.left, 1, 31), ("right", deck.right, 2, 199)):
                assert pane.cab.selectAddress("ENGINE", address)
                pane.evaluate('window.changeScope("ENGINE", false); window.engineCatalogVisible = false')
                observe_selected_cab(window, pane, "ENGINE", address,
                                     lambda: [pane.workspace.findChild(QObject, "targetSpeedThrottle")])
                assert pane.cab.speedMax == maximum
                pane.release()
                assert pane.workspace.findChild(QObject, "targetSpeedThrottle").property("value") == 3, (
                    "The Deck thumb follows current speed, not a stale target"
                )
                from pytrain.protocol.command_req import CommandReq
                from pytrain.protocol.multibyte.multibyte_constants import TMCC2EffectsControl
                from pytrain.protocol.tmcc1.tmcc1_constants import TMCC1EngineCommandEnum
                if maximum == 199:
                    levels = (TMCC2EffectsControl.SMOKE_OFF, TMCC2EffectsControl.SMOKE_LOW,
                              TMCC2EffectsControl.SMOKE_MEDIUM, TMCC2EffectsControl.SMOKE_HIGH)
                    for index, level in enumerate(levels):
                        with patch.object(
                            type(store.get_state(CommandScope.ENGINE,address)), "smoke_level",
                            new_callable=PropertyMock, return_value=level
                        ):
                            from pytrain.db.state_changes import StateChange
                            pane.cab.applyStateChanges(frozenset({StateChange(CommandScope.ENGINE,address)}))
                            wait_until(lambda: pane.throttle_state.smoke_level == level)
                            for direction, expected_level in (
                                ("dpad_right", levels[index + 1] if index < 3 else levels[1]),
                                ("dpad_left", levels[max(0, index - 1)]),
                            ):
                                with patch.object(CommandReq, "build") as build:
                                    deck._router.handle(DeckAction(direction, target, 1.0, "pressed"))
                                    deck._router.handle(DeckAction(direction, target, 0.0, "released"))
                                    wait_until(lambda: build.return_value.send.called)
                                    assert build.call_count == 1
                                    assert build.call_args.args[:2] == (expected_level, address)
                                    build.return_value.send.assert_called_once()
                else:
                    for direction, expected_command in (("dpad_right", TMCC1EngineCommandEnum.SMOKE_ON),
                                                         ("dpad_left", TMCC1EngineCommandEnum.SMOKE_OFF)):
                        with patch.object(CommandReq, "build") as build:
                            deck._router.handle(DeckAction(direction, target, 1.0, "pressed"))
                            deck._router.handle(DeckAction(direction, target, 0.0, "released"))
                            wait_until(lambda: build.return_value.send.called)
                            assert build.call_count == 1
                            assert build.call_args.args[:2] == (expected_command, address)
                            build.return_value.send.assert_called_once()

                deck._router.clear()
                throttle = pane.workspace.findChild(QObject, "targetSpeedThrottle")
                with patch.object(pane.cab, "setControllerTargetSpeed") as send:
                    deck._router.tick(0.0)
                    deck._router.handle(DeckAction("throttle", target, 1.0, "changed"))
                    positions = []
                    for index in range(1, 51):
                        deck._router.tick(index / 50)
                        positions.append(throttle.property("value"))
                    assert send.call_count >= 2, "Held joystick must retarget the ramp before release"
                    expected = min(maximum, 3 + 36)
                    assert abs(pane._pending_speed - expected) < .01
                    assert positions == sorted(positions) and len(set(positions)) > 3
                    assert all(0 <= after - before <= 1 for before, after in zip([3] + positions, positions)), (
                        "Joystick display must never skip speed units"
                    )
                    assert throttle.property("value") == round(expected)
                    fractions.append(pane._pending_speed)
                    deck._router.handle(DeckAction("throttle", target, 0.0, "changed"))
                    deck._router.tick(1.1)
                    assert send.call_args.args == (round(expected),)
                    assert throttle.property("value") == round(expected), (
                        "Release must not snap to stale database target"
                    )
                    # A second gesture uses the pending commit, not an old database target.
                    pane.nudge_throttle(3.6)
                    assert abs(pane._pending_speed - min(maximum, round(expected) + 1)) < .01
                    pane.release()
                    # A short tap on a TMCC target requests at most one extra unit.
                    if maximum == 31:
                        send.reset_mock()
                        deck._router.clear()
                        deck._router.tick(10.0)
                        deck._router.handle(DeckAction("throttle", target, 1.0, "changed"))
                        deck._router.tick(10.1)
                        deck._router.handle(DeckAction("throttle", target, 0.0, "changed"))
                        deck._router.tick(10.2)
                        send.assert_called_once_with(4)
                        assert throttle.property("value") == 4
                    pane.release()
                    # An in-progress local ramp supplies the next seed when present.
                    state = pane.throttle_state
                    with patch.object(state, "ramp", SimpleNamespace(is_active=True, requested_speed=12)):
                        position = pane.nudge_throttle(3.6)
                        assert abs(position - 13) < .01
                    pane.release()
                deck._router.clear()
            assert [round(value) for value in fractions] == [31, 39], (
                "Preserve the legacy 36-step-per-second profile rate"
            )
        except BaseException:
            traceback.print_exc()
            failures.append(True)
        finally:
            app.quit()
    when_native_ready(app, checks,
                      window_query=lambda: native_window(app, 'deck'),
                      on_failure=failures.append)
    return app

"""
    + DECK_RUN
)


# Verify actual release packets, immediate reversal, ordinary All Stop routing, and compact labels.
# noinspection SpellCheckingInspection
RELEASE_STOP_CHILD = (
    DECK_SETUP
    + r"""
from threading import Event
from tests.ui.worker_return_receipts import CallReturnReceipt, observe_call_return
from tests.ui.native_accessory_timing import observe_scene
from pytrain.protocol.sequence.ramp_speed_req import RampSpeedReq
real_ramp_send = RampSpeedReq.send
from pytrain.protocol.constants import LEGACY_CONTROL_TYPE
state = store.get_state(CommandScope.ENGINE, 3233)
state.initialize(CommandScope.ENGINE, 3233)
state.comp_data.road_name = "Release target regression"
# A real four-digit Base record has a database index for refresh after Halt.
vars(state)["_d4_rec_no"] = 0
state.comp_data.control_type = LEGACY_CONTROL_TYPE
state.comp_data.engine_type = 0
state.comp_data.speed = 3
state.comp_data.target_speed = 3
state.comp_data.max_speed = 255
state.comp_data.speed_limit = 255

def factory(argv):
    app = QGuiApplication(argv)
    def checks():
        try:
            from types import SimpleNamespace
            from unittest.mock import PropertyMock
            from PySide6.QtQml import QQmlEngine
            from pytrain.protocol.command_req import CommandReq
            from pytrain.protocol.tmcc1.tmcc1_constants import TMCC1HaltCommandEnum
            from pytrain.protocol.tmcc2.tmcc2_constants import TMCC2EngineCommandEnum
            window = native_window(app, 'deck')
            deck = QQmlEngine.contextForObject(window).contextProperty("deckController")
            deck._timer.stop()
            pane = deck.right
            assert pane.cab.selectAddress("ENGINE", 3233)
            pane.evaluate('window.engineCatalogVisible = false')
            observe_scene(window)
            sent = []
            def capture(request, *args, **kwargs):
                sent.append(request)
            from pytrain.protocol.sequence.speed_ramp import RampRegistry
            from pytrain.protocol.sequence.ramp_peer import RampPeer
            from contextlib import ExitStack
            peer = RampPeer("127.0.0.1", publisher=lambda request: None)
            registry = RampRegistry.build()
            original_ramp_to = registry.ramp_to
            targets, ramps = [], []
            admissions = {speed: CallReturnReceipt() for speed in (17, 16, 2)}
            accelerating, decelerating = Event(), Event()
            motion = ["accelerating"]
            def ramp_sender(command, address, data, scope):
                request = CommandReq.build(command, address, data, scope)
                sent.append(request)
                if command == TMCC2EngineCommandEnum.ABSOLUTE_SPEED:
                    state.update(request)
                    if motion[0] == "accelerating" and data > 3:
                        accelerating.set()
                    elif motion[0] == "decelerating" and data < 16:
                        decelerating.set()
            def ramp_to(component, speed, **kwargs):
                targets.append(speed)
                def admit():
                    ramp = original_ramp_to(component, speed, sender=ramp_sender, peer=peer, delay_scale=.3)
                    ramps.append(ramp)
                    return ramp
                return observe_call_return(admissions, speed, admit)
            with ExitStack() as stack:
                stack.callback(peer.close)
                stack.enter_context(patch.object(CommandReq, "send", capture))
                stack.enter_context(patch.object(registry, "ramp_to", side_effect=ramp_to))
                stack.enter_context(patch("pytrain.protocol.sequence.ramp_speed_req.RampSpeedReq.send", real_ramp_send))
                stack.enter_context(patch("pytrain.pdi.base_req.BaseReq.do_update_field"))
                stack.enter_context(patch("pytrain.protocol.sequence.speed_ramp.Base3DbRefreshManager.flush"))
                stack.enter_context(patch("pytrain.protocol.sequence.speed_ramp.Base3DbRefreshManager.request_refresh"))
                stack.callback(lambda: registry.abort_all(reason="Deck regression cleanup"))
                deck._router.clear()
                deck._router.tick(0)
                deck._router.handle(DeckAction("throttle", "right", 1., "changed"))
                for index in range(1, 21): deck._router.tick(index / 50)
                assert pane.cab.controllerThrottleSpeed == 17
                accelerating_ramp = admissions[17].result(timeout=3)
                assert targets == [17], "Dwell must start a real ramp while the stick is held"
                assert accelerating.wait(3), "The selected acceleration step must return from state.update"
                assert state.speed > 3, "The locomotive must begin accelerating before release"
                deck._router.handle(DeckAction("throttle", "right", 0., "changed"))
                deck._router.tick(.42)
                assert targets[-1] == 17
                assert accelerating_ramp in ramps, "The original ramp must be admitted"
                accelerating_ramp.join(1)
                assert not accelerating_ramp.is_alive(), "The selected whole ramp must return"
                assert state.speed == 17, "Release must settle at 17, not an intermediate ramp step"
                assert any(request.command == TMCC2EngineCommandEnum.ABSOLUTE_SPEED
                           and request.address == 3233 and CommandReq.from_bytes(request.as_bytes).data == 17
                           for request in sent)
                # An immediate downward gesture starts at the last selection.
                deck._router.handle(DeckAction("throttle", "right", -1., "changed"))
                deck._router.tick(.44)
                assert pane.cab.controllerThrottleSpeed == 16
                deck._router.handle(DeckAction("throttle", "right", 0., "changed"))
                deck._router.tick(.46)
                reversal_ramp = admissions[16].result(timeout=3)
                assert targets[-1] == 16
                assert reversal_ramp in ramps, "The original ramp must be admitted"
                reversal_ramp.join(1)
                assert not reversal_ramp.is_alive(), "The selected whole ramp must return"
                assert state.speed == 16
                # Deceleration also begins while held and settles on the selected value.
                motion[0] = "decelerating"
                deck._router.tick(2.)
                deck._router.handle(DeckAction("throttle", "right", -1., "changed"))
                for index in range(1, 21): deck._router.tick(2. + index / 50)
                decelerating_ramp = admissions[2].result(timeout=3)
                assert targets[-1] == 2
                assert decelerating.wait(3), "The selected deceleration step must return from state.update"
                assert state.speed < 16
                deck._router.handle(DeckAction("throttle", "right", 0., "changed"))
                deck._router.tick(2.42)
                assert decelerating_ramp in ramps, "The original ramp must be admitted"
                decelerating_ramp.join(1)
                assert not decelerating_ramp.is_alive(), "The selected whole ramp must return"
                assert state.speed == 2
                # Direction changes must discard a held target before release.
                for command in ("FORWARD_DIRECTION", "REVERSE_DIRECTION"):
                    deck._router.handle(DeckAction("throttle", "right", 1., "changed"))
                    deck._router.tick(.48)
                    pane.cab.previewControllerThrottle(None)  # Feedback may have caught the displayed target.
                    subscription_generation = pane.cab._target_generation
                    pane.on_engine_command(command)
                    assert pane.cab._target_generation == subscription_generation, (
                        "Canceling a gesture must preserve the live state subscription"
                    )
                    before = len(targets)
                    deck._router.handle(DeckAction("throttle", "right", 0., "changed"))
                    deck._router.tick(.50)
                    assert len(targets) == before, "A cleared joystick must not submit its old target"
                # Caption and value must both stay inside the shortened thumb's inset.
                thumb = pane.workspace.findChild(QObject, "throttleThumb")
                inset = thumb.findChild(QObject, "throttleValueInset")
                caption = thumb.findChild(QObject, "throttleTargetCaption")
                value = thumb.findChild(QObject, "throttleTargetValue")
                observe_scene(window)
                caption_top = caption.mapToItem(inset, QPointF(0, 0)).y()
                value_top = value.mapToItem(inset, QPointF(0, 0)).y()
                assert 0 <= caption_top and caption_top + caption.height() <= value_top + .01
                assert value_top + value.height() <= inset.height()
                assert caption.property("contentHeight") <= caption.height() + .5
                assert value.property("contentHeight") <= value.height() + .5
                # ALL STOP uses the ordinary QML handler and sends the system HALT packet.
                stop = next(item for item in pane.workspace.findChildren(QObject, "allStopButton") if item.isVisible())
                point = stop.mapToScene(stop.boundingRect().center()).toPoint()
                before = sum(request.command == TMCC1HaltCommandEnum.HALT for request in sent)
                QTest.mousePress(window, Qt.LeftButton, Qt.NoModifier, point)
                assert stop.property("visualPressed")
                QTest.mouseRelease(window, Qt.LeftButton, Qt.NoModifier, point)
                assert not stop.property("visualPressed")
                wait_until(lambda: sum(request.command == TMCC1HaltCommandEnum.HALT for request in sent) == before + 1)
        except BaseException:
            traceback.print_exc()
            failures.append(True)
        finally:
            app.quit()
    when_native_ready(app, checks,
                      window_query=lambda: native_window(app, 'deck'),
                      on_failure=failures.append)
    return app

"""
    + DECK_RUN
)


# Exercise modal controller navigation through real QML controls, isolated from layout I/O.
# noinspection SpellCheckingInspection
PANEL_CHILD = (
    DECK_SETUP
    + r"""
def factory(argv):
    app = QGuiApplication(argv)
    def checks():
        try:
            from PySide6.QtQml import QQmlEngine, QQmlExpression, QJSValue
            from contextlib import ExitStack
            import json
            from tests.ui.native_deck_support import wait_for_native_layout as observe_panel_layout
            from pytrain.protocol.constants import CommandScope
            from pytrain_ui.qt.cab_commands import QueuedCabCommands
            window = native_window(app, 'deck')
            deck = QQmlEngine.contextForObject(window).contextProperty("deckController")
            deck._timer.stop()
            # Borrowed child wrappers require their current parent wrappers through observation.
            # This retains no C++ ownership and is replaced only after reacquiring the live graph.
            panel_graph, entry_graph = [], []
            from shiboken6 import isValid as valid_panel_item
            def popup_scope(pane, popup, owner):
                return next((scope for scope in pane.evaluate("window.controllerPopupScopes") or ()
                             if scope.property("popup") is popup and scope.property("owner") is owner), None)

            def current_info(pane, workspace):
                controller = pane.controllers["stateInfoController"]
                if (pane.workspace is not workspace or not workspace.property("stateInfoVisible")
                        or controller._scope != CommandScope.ENGINE or controller._id != 1
                        or controller._record_state is not store.get_state(CommandScope.ENGINE, 1)):
                    return None
                info = pane.evaluate("window.controllerInfo")
                if (info is None or info.property("controller") is not controller or not info.isVisible()
                        or pane.evaluate("window.controllerInfo.record") != controller.model
                        or not controller.model.get("identity")):
                    return None
                return info

            def current_panel_items(pane, workspace):
                if pane.workspace is not workspace:
                    return None
                if workspace.property("stateInfoVisible"):
                    info = current_info(pane, workspace)
                    if info is None:
                        panel_graph.clear()
                        return None
                    panel_graph[:] = [workspace, info]
                    editor = info.findChild(QObject, "stateInfoFieldEditor")
                    if editor is None:
                        return None
                    panel_graph.append(editor)
                    if editor.property("visible"):
                        scope = popup_scope(pane, editor, info)
                        field = editor.property("field")
                        field = field.toVariant() if isinstance(field, QJSValue) else field
                        if (not editor.property("opened") or scope is None or not scope.property("geometryActive")
                                or not isinstance(field, dict) or field.get("key") != "type"
                                or not pane.input_state.get("chooser")):
                            return None
                        return [workspace, info, editor.property("contentItem")]
                    return [workspace, info]
                popup = pane.evaluate("window.controllerLcs")
                if popup is not None and popup.property("visible"):
                    panel_graph[:] = [workspace, popup]
                    scope = popup_scope(pane, popup, workspace)
                    if (not popup.property("opened") or scope is None or not scope.property("geometryActive")
                            or popup.property("controller") is not pane.controllers["lcsConfigController"]
                            or not pane.input_state.get("lcs")):
                        return None
                    page = popup.property("page")
                    page_names = {0: "lcsDeviceSelection", 1: "lcsDeviceDetailsScroll",
                                  2: "lcsDeviceOptionsScroll", 3: "lcsDeviceReviewScroll"}
                    view = popup.findChild(QObject, page_names.get(page, ""))
                    if page not in page_names or view is None or not view.isVisible():
                        return None
                    panel_graph.append(view)
                    choices = pane.evaluate("window.controllerLcs.controllerChoices()") or []
                    if not choices and page != 3:
                        return None
                    if not choices and popup.property("controllerHighlight") is not None:
                        return None
                    items = [workspace, popup.property("contentItem"), view, *choices]
                    if popup.property("controllerActive") and choices:
                        highlight = popup.property("controllerHighlight")
                        if highlight not in choices:
                            return None
                        items.append(highlight)
                        border = popup.findChild(QObject, "lcsControllerHighlight")
                        if border is None:
                            return None
                        items.append(border)
                    return items
                if workspace.property("activeScope") == "ROUTE":
                    owner = pane.evaluate("routeOpsView")
                    panel_graph[:] = [workspace, owner]
                    if owner is None or owner.property("controller") is not pane.controllers["routeOpsController"]:
                        return None
                    if not pane.controllers["routeOpsController"].routeBuilderOpen:
                        return None
                    picker = owner.findChild(QObject, "routePicker")
                    if picker is None:
                        return None
                    panel_graph.append(picker)
                    if picker.property("visible"):
                        scope = popup_scope(pane, picker, owner)
                        if not picker.property("opened") or scope is None or not scope.property("geometryActive"):
                            return None
                        roster = owner.findChild(QObject, "routeCandidateList")
                        search = owner.findChild(QObject, "routeCandidateSearch")
                        if roster is None or search is None or not pane.input_state.get("routePicker"):
                            return None
                        panel_graph.extend([roster, search])
                        expected = pane.evaluate("routeOpsView.routeCandidateRows()")
                        expression = QQmlExpression(
                            QQmlEngine.contextForObject(roster), roster, "JSON.stringify(model)")
                        result = expression.evaluate()
                        assert not expression.hasError(), expression.error().toString()
                        result = result[0] if isinstance(result, tuple) else result
                        if not isinstance(result, str) or json.loads(result) != expected:
                            return None
                        items = [workspace, owner, picker.property("contentItem"), search]
                        if expected:
                            rows = []
                            for index, data in enumerate(expected):
                                query = QQmlExpression(
                                    QQmlEngine.contextForObject(roster), roster, f"itemAtIndex({index})")
                                row = query.evaluate()
                                assert not query.hasError(), query.error().toString()
                                row = row[0] if isinstance(row, tuple) else row
                                if row is not None and row.isVisible():
                                    query = QQmlExpression(
                                        QQmlEngine.contextForObject(row), row, "JSON.stringify(modelData)")
                                    actual = query.evaluate()
                                    assert not query.hasError(), query.error().toString()
                                    actual = actual[0] if isinstance(actual, tuple) else actual
                                    if not isinstance(actual, str) or json.loads(actual) != data:
                                        return None
                                    rows.append(row)
                            if not rows:
                                return None
                            items.extend([roster, *rows])
                        return items
                    if not pane.input_state.get("routeBuilder"):
                        return None
                    return [workspace, owner]
                return [workspace]

            def observe_panel(pane):
                workspace = pane.workspace
                try:
                    items = observe_panel_layout(window, lambda: current_panel_items(pane, workspace))
                    assert all(valid_panel_item(item) for item in items)
                    assert tuple(current_panel_items(pane, workspace) or ()) == items, (
                        "The originating panel graph changed after paint")
                    return items
                except AssertionError as primary:
                    try:
                        popup = pane.evaluate("window.controllerLcs")
                        scopes = pane.evaluate("window.controllerPopupScopes") or []
                        primary.add_note(repr({"input_state": pane.input_state,
                            "info_visible": workspace.property("stateInfoVisible"),
                            "popup": None if popup is None else {key: popup.property(key) for key in (
                                "visible", "opened", "controllerActive", "page", "width", "height")},
                            "popup_parent": None if popup is None or popup.property("parent") is None else {
                                key: popup.property("parent").property(key) for key in ("width", "height", "visible")},
                            "controller_matches": popup is not None and popup.property("controller") is
                                pane.controllers["lcsConfigController"],
                            "scope_receipts": [{"popup_matches": scope.property("popup") is popup,
                                "owner_matches": scope.property("owner") is workspace,
                                "geometry": scope.property("geometryActive"), "engaged": scope.property("engaged"),
                                "geometry_ready": scope.property("geometryReady"), "active": scope.property("active"),
                                "deck_scope": scope.property("deckScope")} for scope in scopes],
                            "choice_count": len(pane.evaluate("window.controllerLcs.controllerChoices()") or [])}))
                    except Exception as diagnostic:
                        primary.add_note("Panel diagnostic failed: " + type(diagnostic).__name__)
                    raise

            def expected_panel_call(profile, state, name, button):
                if state.get("routeBuilder") and state.get("blocked") and not state.get("routePicker"):
                    assert state.get("scope") == "ROUTE"
                    role = profile.ui_action("route_builder", DeckAction(name, "left", 1., "pressed", button=button))
                    if role in {"element_previous", "element_next"}:
                        return ("editRoute", ("select", -1 if role == "element_previous" else 1))
                    if role in {"out", "thru", "toggle_out", "close"}:
                        return ("editRoute", (role, 0))
                    return None
                mode = "chooser" if state.get("chooser") else "lcs" if state.get("lcs") else (
                    "route_picker" if state.get("routePicker") else None)
                assert mode is not None, "The originating pane must publish its actual modal routing context"
                role = profile.ui_action(mode, DeckAction(name, "left", 1., "pressed", button=button))
                if role is None:
                    return None  # Unbound modal keys must not become retained-engine commands.
                if mode == "chooser":
                    if role in {"previous", "next"}:
                        return ("moveChooser", (-1 if role == "previous" else 1,))
                    return ({"select": "selectChooser", "cancel": "cancelChooser", "close": "cancelChooser",
                             "back": "cancelChooser"}[role], ())
                if mode == "lcs":
                    if role in {"previous", "next"}:
                        return ("moveLcs", (-1 if role == "previous" else 1,))
                    return ({"mark": "markLcs", "revert": "revertLcs", "advance": "advanceLcs",
                             "back": "backLcs"}[role], ())
                if role in {"previous", "next"}:
                    return ("moveRoutePicker", (-1 if role == "previous" else 1,))
                return ({"add": "addRoutePicker", "clear": "clearRoutePicker", "cancel": "cancelRoutePicker",
                         "close": "cancelRoutePicker", "back": "cancelRoutePicker"}[role], ())

            def command(name, target="right", button=None):
                origin = deck.left if target == "left" else deck.right
                expected = expected_panel_call(deck._router.profile, origin.input_state, name, button)
                original = origin._input.call
                completed = []
                def observed(method, *arguments):
                    result = original(method, *arguments)
                    completed.append((method, arguments))
                    return result
                with ExitStack() as watchers:
                    watchers.enter_context(patch.object(origin._input, "call", side_effect=observed))
                    admissions = Mock()
                    watchers.enter_context(patch.object(origin.cab, "request_sender", admissions))
                    port = origin.cab._command_port
                    assert isinstance(port, QueuedCabCommands)
                    watchers.enter_context(patch.object(port, "_sender", admissions))
                    deck._router.handle(DeckAction(name, target, 1., "pressed", button=button))
                    deck._router.handle(DeckAction(name, target, 0., "released", button=button))
                    if expected is None:
                        assert not completed, "An unbound modal key must not invent a display action"
                    else:
                        assert completed.count(expected) == 1, (
                            "The original input must complete its originating named action")
                    admissions.assert_not_called()
                observe_panel(origin)
            for target, pane in (("left", deck.left), ("right", deck.right)):
                pane.evaluate(
                    (
                        'window.changeScope("ENGINE", false); window.engineCatalogVisible = false; '
                        'window.openStateInfo("ENGINE", 1, false)'
                    )
                )
                workspace = pane.workspace
                observe_panel(pane)
                info = current_info(pane, workspace)
                assert info is not None
                editor = info.findChild(QObject, "stateInfoFieldEditor")
                assert editor is not None
                expression = QQmlExpression(QQmlEngine.contextForObject(editor), editor,
                    'openFor(root.record.identity.find(field => field.key === "type"))')
                expression.evaluate()
                assert not expression.hasError(), expression.error().toString()
                observe_panel(pane)
                assert pane.chooser_visible
                before = pane.evaluate('window.controllerInfo.controllerChoiceVisible')
                assert before
                with patch.object(pane.controllers["stateInfoController"], "edit", return_value=True) as edit:
                    command("dpad_down", target)
                    command("sequence_control", target, 0)
                    edit.assert_called_once()
                    assert edit.call_args.args[0] == "type"
                assert not pane.chooser_visible
                expression.evaluate()
                observe_panel(pane)
                with patch.object(pane.controllers["stateInfoController"], "edit", return_value=True) as canceled_edit:
                    command("dpad_left", target)
                    canceled_edit.assert_not_called()
                assert not pane.chooser_visible, "Left must cancel the choice without closing Info"
                assert pane.evaluate('window.stateInfoVisible')
                # The former Engine-scope internal open had a hidden 0x0 parent, so it did not test rendering.
                # Exercise the actual Accessory entry here; Engine+modal routing remains in mocked-display controls.
                retained_engine = (pane.cab._state_port, pane.cab._command_port, pane.cab._target_generation)
                pane.evaluate('window.closeStateInfo(); window.changeScope("ACCESSORY", false);'
                              'window.accessoryOperatingVisible=false')
                from tests.ui.native_deck_support import wait_for_native_target as ready_panel_target
                def current_lcs_entry():
                    if pane.workspace is not workspace or workspace.property("activeScope") != "ACCESSORY":
                        entry_graph.clear()
                        return None
                    if pane.input_state.get("scope") != "ACCESSORY":
                        entry_graph.clear()
                        return None
                    catalog = pane.evaluate("window.controllerRoster")
                    if (catalog is None or catalog.property("controller") is not
                            pane.controllers["accessoryCatalogController"]):
                        entry_graph.clear()
                        return None
                    roster = catalog.property("inputRoster")
                    entry_graph[:] = [workspace, catalog, roster]
                    if roster is None or roster is not pane.evaluate("accessoryCatalog.inputRoster"):
                        return None
                    expected_rows = pane.evaluate("accessoryCatalog.rosterRows")
                    model = pane.evaluate("JSON.stringify(accessoryCatalog.inputRoster.model)")
                    if not isinstance(model, str) or json.loads(model) != expected_rows:
                        return None
                    candidate = catalog.findChild(QObject, "accessoryLcsButton")
                    entry_graph.append(candidate)
                    return candidate
                entry, point = ready_panel_target(window, current_lcs_entry)
                assert current_lcs_entry() is entry and valid_panel_item(entry)
                QTest.mouseClick(window, Qt.LeftButton, pos=point)
                observe_panel(pane)
                assert (pane.cab._state_port, pane.cab._command_port, pane.cab._target_generation) == retained_engine
                assert pane.lcs_config_visible
                command("dpad_down", target)
                assert pane.evaluate('window.controllerLcs.controllerHighlight !== null')
                command("dpad_right", target)
                assert pane.evaluate('window.controllerLcs.page') == 1
                focus = next(
                    item for item in pane.workspace.findChildren(QObject, "lcsControllerHighlight") if item.isVisible()
                )
                assert focus.width() > 0 and focus.height() > 0
                device = pane.evaluate('window.controllerLcs.controller.deviceKey')
                assert device
                previous_mode = pane.evaluate('window.controllerLcs.controller.modeKey')
                command("dpad_down", target)
                command("dpad_right", target)
                command("dpad_left", target)
                assert pane.evaluate('window.controllerLcs.controller.deviceKey') == device
                assert pane.evaluate('window.controllerLcs.controller.modeKey') == previous_mode
                # Analog input scrolls the LCS panel, never the retained engine.
                with ExitStack() as spies:
                    speed = spies.enter_context(patch.object(pane.cab, "setControllerTargetSpeed"))
                    admission = Mock()
                    spies.enter_context(patch.object(pane.cab, "request_sender", admission))
                    port = pane.cab._command_port
                    assert isinstance(port, QueuedCabCommands)
                    spies.enter_context(patch.object(port, "_sender", admission))
                    original = pane._input.call
                    calls = []
                    def displayed(method, *arguments):
                        result = original(method, *arguments)
                        calls.append((method, arguments))
                        return result
                    spies.enter_context(patch.object(pane._input, "call", side_effect=displayed))
                    deck._router.handle(DeckAction("throttle", target, 1., "changed"))
                    deck._router.tick(1.)
                    deck._router.tick(1.2)
                    deck._router.handle(DeckAction("throttle", target, 0., "changed"))
                    deck._router.tick(1.3)
                    assert any(method == "scrollLcs" for method, _arguments in calls)
                    observe_panel(pane)
                    speed.assert_not_called()
                    admission.assert_not_called()
                command("sequence_control", target, 0)
                assert pane.evaluate('window.controllerLcs.page') in (2, 3)
                command("bell", target, 1)
                assert pane.evaluate('window.controllerLcs.page') in (0, 1, 2)
                pane.evaluate(
                    (
                        'window.controllerLcs.close(); window.changeScope("ROUTE", false); '
                        'routeOpsView.openAddRoute(); routeOpsView.openRoutePicker()'
                    )
                )
                observe_panel(pane)
                assert pane.route_picker is pane and pane.pad_ready
                command("dpad_down", target)
                assert pane.evaluate('routeOpsView.controllerPickerActive')
                candidates = next(
                    item for item in pane.workspace.findChildren(QObject, "routeCandidateList") if item.isVisible()
                )
                assert candidates.property("currentIndex") >= 0
                with patch.object(pane.controllers["routeOpsController"], "addRouteComponent", return_value="") as add:
                    command("sequence_control", target, 0)
                    add.assert_called_once()
                    assert add.call_args.args == ("SWITCH", 12)
                assert pane.route_picker is None, "Adding returns to the Route Builder"
                pane.evaluate('routeOpsView.openRoutePicker()')
                observe_panel(pane)
                search = next(
                    item for item in pane.workspace.findChildren(QObject, "routeCandidateSearch") if item.isVisible()
                )
                search.setProperty("text", "xyz")
                command("bell", target, 1)
                assert pane.evaluate('routeOpsView.routeCandidateSearch') == "xyz"
                assert not pane.evaluate('routeOpsView.controllerPickerActive')
                command("dpad_left", target)
                assert pane.route_picker is None
                assert pane.evaluate('routeOpsView.activePanelTitle') == "Route Builder"
                pane.evaluate('routeOpsView.discardRouteBuilder()')
                deck.release()
        except BaseException:
            traceback.print_exc()
            failures.append(True)
        finally:
            if "panel_graph" in locals():
                panel_graph.clear()
                entry_graph.clear()
            app.quit()
    when_native_ready(app, checks,
                      window_query=lambda: native_window(app, 'deck'),
                      on_failure=failures.append)
    return app
"""
    + DECK_RUN
)


# Exercise sustained real-time polling across completed ramps, delayed local releases,
# final settle, foreign takeover, and HALT. The publisher and sender never reach hardware.
# noinspection SpellCheckingInspection
SUSTAINED_CHILD = (
    DECK_SETUP
    + r"""
from tests.ui.native_input_timing import deck_clock
from PySide6.QtCore import QCoreApplication
from tests.ui.native_deck_timing import finish_throttle_delivery
from tests.ui.sender_queue_receipts import ExplicitReleaseGate
from contextlib import ExitStack
from threading import Event
import time
from pytrain.db.comp_data import encode_tmcc_speed
from pytrain.protocol.constants import LEGACY_CONTROL_TYPE
from pytrain.protocol.command_req import CommandReq
from pytrain.protocol.sequence.ramp_speed_req import RampSpeedReq
from tests.ui.ramp_observations import RampObservations
real_ramp_send = RampSpeedReq.send
for address, legacy in ((1, False), (2, True)):
    state = store.get_state(CommandScope.ENGINE, address)
    state.comp_data.control_type = LEGACY_CONTROL_TYPE if legacy else 1
    state.comp_data.speed = encode_tmcc_speed(3, legacy)
    state.comp_data.target_speed = encode_tmcc_speed(3, legacy)
    state.comp_data.max_speed = 255
    state.comp_data.speed_limit = 255

def factory(argv):
    app = QGuiApplication(argv)
    def checks():
        try:
            from PySide6.QtQml import QQmlEngine
            from pytrain.protocol.sequence.speed_ramp import RampRegistry
            from pytrain.protocol.sequence.ramp_peer import RampPeer, RampClaim
            from pytrain.protocol.tmcc1.tmcc1_constants import TMCC1EngineCommandEnum
            from pytrain.protocol.tmcc2.tmcc2_constants import TMCC2EngineCommandEnum
            window = native_window(app, 'deck')
            deck = QQmlEngine.contextForObject(window).contextProperty("deckController")
            deck._timer.stop()
            registry = RampRegistry.build()
            start_ramp = registry.ramp_to
            targets, packets = [], []
            startup_blocked, allow_startup = Event(), ExplicitReleaseGate()
            stall_startup = False
            peer = RampPeer("127.0.0.1", publisher=lambda request: None)
            release_claim = peer._release_claim
            allow_release = Event()
            observations = RampObservations()
            queue = []
            def delayed_release(session):
                if allow_release.is_set(): release_claim(session)
                else: observations.released(session.ramp)
            def sender(command, address, data, scope):
                request = CommandReq.build(command, address, data, scope)
                packets.append(request)
                if command in (TMCC1EngineCommandEnum.ABSOLUTE_SPEED, TMCC2EngineCommandEnum.ABSOLUTE_SPEED):
                    store.get_state(scope, address).update(request)
            def ramp_to(state, speed, **kwargs):
                if stall_startup:
                    startup_blocked.set()
                    assert allow_startup.wait(5), "The native probe must release stalled ramp startup"
                targets.append((state.tmcc_id, speed))
                ramp = start_ramp(state, speed, sender=sender, peer=peer, delay_scale=.01)
                observations.admitted(state.tmcc_id, ramp)
                return ramp
            def poll_for(milliseconds):
                for _ in range(milliseconds // 20):
                    logical.advance(.02)
                    deck.poll()
                    QCoreApplication.processEvents()
            def poll_until(predicate):
                end = time.monotonic() + 3
                while not predicate() and time.monotonic() < end:
                    deck.poll()
                    QCoreApplication.processEvents()
                if not predicate():
                    print("RAMP_WAIT_STATE", {"speed": state.speed, "claim": str(state.ramp_claim),
                          "targets": list(targets), "preview": pane.cab.controllerThrottleSpeed,
                          "pending": pane._pending_speed, "selected": locals().get("selected")}, flush=True)
                assert predicate(), "The production ramp and claim release must complete"

            def stick(target, value):
                # Keep TMCC1 below its 31-step ceiling while testing further movement.
                # Legacy retains full input to cross the reported 19/50 freeze points.
                if target == "left":
                    value *= .3
                logical.advance(.001)
                queue.append(DeckAction("throttle", target, value, "changed"))
                deck.poll()
            with ExitStack() as stack:
                logical = stack.enter_context(deck_clock())
                stack.callback(peer.close)
                stack.callback(allow_release.set)
                stack.callback(allow_startup.set)
                stack.enter_context(patch.object(peer, "_release_claim", side_effect=delayed_release))
                stack.enter_context(patch.object(registry, "ramp_to", side_effect=ramp_to))
                stack.enter_context(patch("pytrain.protocol.sequence.ramp_speed_req.RampSpeedReq.send", real_ramp_send))
                stack.enter_context(patch("pytrain.pdi.base_req.BaseReq.do_update_field"))
                stack.enter_context(patch("pytrain.protocol.sequence.speed_ramp.Base3DbRefreshManager.request_refresh"))
                stack.enter_context(patch("pytrain.protocol.sequence.speed_ramp.Base3DbRefreshManager.flush"))
                stack.callback(lambda: registry.abort_all(reason="Sustained Deck regression cleanup"))
                stack.enter_context(
                    patch.object(deck._provider, "poll", side_effect=lambda: [queue.pop(0)] if queue else [])
                )
                for target, pane, address in (("left", deck.left, 1), ("right", deck.right, 2)):
                    assert pane.cab.selectAddress("ENGINE", address)
                    pane.evaluate('window.changeScope("ENGINE", false); window.engineCatalogVisible = false')
                    deck.release()
                    state = store.get_state(CommandScope.ENGINE,address)
                    allow_release.clear()
                    checkpoint = observations.checkpoint(address)
                    stall_startup = True
                    startup_blocked.clear()
                    allow_startup.clear()
                    stick(target, 1.)
                    poll_for(500)
                    # Ramp startup is dispatched through Qt before its worker can signal.
                    # Continue delivering events instead of blocking that delivery thread.
                    poll_until(startup_blocked.is_set)
                    assert startup_blocked.is_set()
                    first_selection = pane.cab.controllerThrottleSpeed
                    poll_for(650)
                    assert pane.cab.controllerThrottleSpeed > first_selection, (
                        "TARGET must move during blocked production ramp startup"
                    )
                    stick(target, 0.)
                    held_selection = pane.cab.controllerThrottleSpeed
                    poll_for(1700)
                    assert pane.cab.controllerThrottleSpeed == held_selection, (
                        "Final intent must remain visible beyond the old preview timeout during blocked startup"
                    )
                    assert pane.cab.controller_throttle_pending()
                    preview = pane.cab._controller_throttle_preview_timer
                    assert preview.interval() == 1500 and preview.isSingleShot() and preview.isActive()
                    preview.stop()
                    preview.timeout.emit()
                    assert pane.cab.controllerThrottleSpeed == held_selection
                    assert preview.isActive(), "The actual pending-intent expiry callback must rearm"
                    stick(target, -1.)
                    poll_for(200)
                    assert pane.cab.controllerThrottleSpeed < held_selection, (
                        "Reversal must remain responsive during startup"
                    )
                    stick(target, 0.)
                    stick(target, 1.)
                    poll_for(200)
                    stall_startup = False
                    allow_startup.set()
                    poll_until(lambda: observations.completed_after(address, checkpoint) is not None)
                    assert observations.completed_after(address, checkpoint) is not None, (
                        "Observe this admitted local ramp completing with its release still pending")
                    assert not allow_startup.expired, "A startup watchdog is not an intended release"
                    assert state.is_remote_ramping, "The unchanged core guard must remain locked until release"
                    assert not pane.throttle_remote_owner
                    assert pane._pending_speed is not None and target not in deck._router._blocked_throttles
                    # Exercise a fresh logical input interval after actual ramp completion;
                    # worker scheduling must not supply implicit joystick elapsed time.
                    poll_for(200)
                    if address == 2:
                        poll_for(1800)  # Cross both reported Legacy freeze points during one hold.
                    selected = pane.cab.controllerThrottleSpeed
                    assert selected > targets[-1][1], "Intent must advance beyond the completed ramp"
                    if address == 2:
                        assert selected > 50, "A sustained Legacy hold must continue beyond both 19 and 50"
                    before = len(targets)
                    stick(target, 0.)
                    assert len(targets) == before, "Do not send a new ramp through a pending claim"
                    assert pane.cab.controllerThrottleSpeed == selected
                    allow_release.set()
                    peer._work.set()
                    poll_until(lambda: state.speed == selected and state.ramp_claim is None)
                    assert state.speed == selected
                    assert any(request.address == address and request.data == selected
                               for request in packets if request.command in
                               (TMCC1EngineCommandEnum.ABSOLUTE_SPEED, TMCC2EngineCommandEnum.ABSOLUTE_SPEED))
                    # Repeated fast completions during deceleration must not latch out input.
                    stick(target, -1.)
                    poll_for(550)
                    assert pane._pending_speed is not None and target not in deck._router._blocked_throttles
                    lower = pane.cab.controllerThrottleSpeed
                    assert lower < selected
                    stick(target, 0.)
                    poll_until(lambda: state.speed == lower and state.ramp_claim is None)
                    assert state.speed == lower
                    # A genuinely foreign owner still cancels input until neutral/release.
                    foreign = RampClaim(state.scope, address, "127.0.0.2", 5110, 42)
                    state.update(foreign.request())
                    poll_until(lambda: pane.throttle_remote_owner)
                    assert pane.throttle_remote_owner
                    before = len(targets)
                    stick(target, 1.)
                    poll_for(100)
                    assert target in deck._router._blocked_throttles and len(targets) == before
                    # Hold the selected cab's actual foreign snapshot while Core and
                    # its cache observe release. A neutral/new gesture must remain
                    # blocked until the presentation has admitted that release too.
                    cache = pane.cab.presentation_cache
                    cache.changed.disconnect(pane.cab._apply_cab_cache)
                    try:
                        state.update(foreign.request(release=True))
                        stick(target, .9)
                        poll_until(lambda: cache.get(state.scope, address).state.ramp_claim is None)
                        assert not state.is_remote_ramping and pane.throttle_remote_owner
                        assert len(targets) == before
                        stick(target, 0.)
                        stick(target, 1.)
                        assert target in deck._router._blocked_throttles
                        assert len(targets) == before, "A stale foreign snapshot must not admit a new ramp"
                    finally:
                        cache.changed.connect(pane.cab._apply_cab_cache)
                        pane.cab._apply_cab_cache()
                    poll_until(lambda: not pane.throttle_remote_owner)
                    stick(target, 0.)
                    # Explicit context exit still drops pending throttle delivery.
                    allow_release.clear()
                    checkpoint = observations.checkpoint(address)
                    stick(target, 1.)
                    poll_for(500)  # Explicit logical dwell, independent of the worker wait.
                    poll_until(lambda: observations.completed_after(address, checkpoint) is not None)
                    assert observations.completed_after(address, checkpoint) is not None, (
                        "A prior ramp's repeated release must not acknowledge this new admission")
                    stick(target, 0.)
                    pane.release()
                    before = len(targets)
                    allow_release.set()
                    peer._work.set()
                    finish_throttle_delivery(pane.cab.request_sender.__self__, CommandScope.ENGINE, address)
                    poll_until(lambda: state.ramp_claim is None)
                    assert len(targets) == before
                    deck.release()
        except BaseException:
            traceback.print_exc()
            failures.append(True)
        finally:
            app.quit()
    when_native_ready(app, checks,
                      window_query=lambda: native_window(app, 'deck'),
                      on_failure=failures.append)
    return app
"""
    + DECK_RUN
)


# Passenger cars have no drive throttle. Verify disabled appearance and actual touch
# rejection across all display profiles, then confirm engines still accept thumb drags.
# noinspection SpellCheckingInspection
DISABLED_THROTTLE_CHILD = (
    DECK_SETUP
    + r"""
from pytrain.protocol.constants import CAB1_CONTROL_TYPE, EngineType, LEGACY_CONTROL_TYPE
from tests.ui.native_cab_readiness import observe_selected_cab
from tests.ui.native_accessory_timing import observe_scene
for address, control in ((8, LEGACY_CONTROL_TYPE), (9, CAB1_CONTROL_TYPE)):
    car = store.get_state(CommandScope.ENGINE, address)
    car.initialize(CommandScope.ENGINE, address)
    car.comp_data.engine_type = EngineType.PASSENGER_CAR
    car.comp_data.control_type = control

def factory(argv):
    app = QGuiApplication(argv)
    def checks():
        try:
            from PySide6.QtQml import QQmlEngine
            from PySide6.QtCore import QPoint
            window = native_window(app, 'deck')
            deck = QQmlEngine.contextForObject(window).contextProperty("deckController")
            deck._timer.stop()
            pane = deck.left
            pane.workspace.setProperty("deckPane", False)
            touch = QTest.createTouchDevice()
            for profile, address in ((profile, address) for profile in ("pi", "pycab", "deck") for address in (8, 9)):
                pane.workspace.setProperty("previewProfile", profile)
                assert pane.cab.selectAddress("ENGINE", address)
                pane.evaluate('window.changeScope("ENGINE", false); window.engineCatalogVisible = false')
                def throttle_items():
                    throttle = pane.workspace.findChild(QObject, "targetSpeedThrottle")
                    return (throttle, throttle.findChild(QObject, "throttleThumb") if throttle else None)
                observe_selected_cab(window, pane, "ENGINE", address, throttle_items)
                throttle, thumb = throttle_items()
                assert pane.cab.isStandalonePassenger
                assert not throttle.isEnabled() and throttle.property("muted")
                assert thumb.property("muted") and throttle.opacity() < .5
                assert not pane.workspace.findChild(QObject, "speedStepUp").isEnabled()
                assert not pane.workspace.findChild(QObject, "speedStepDown").isEnabled()
                point = thumb.mapToScene(thumb.boundingRect().center()).toPoint()
                moved = point - QPoint(0, 80)
                with patch.object(pane.cab, "setSpeed") as speed:
                    QTest.touchEvent(window, touch).press(0, point, window).commit()
                    QTest.touchEvent(window, touch).move(0, moved, window).commit()
                    QTest.touchEvent(window, touch).release(0, moved, window).commit()
                    observe_scene(window)
                    assert not throttle.property("dragging")
                    speed.assert_not_called()
                assert pane.cab.selectAddress("ENGINE", 1)
                observe_selected_cab(window, pane, "ENGINE", 1, throttle_items)
                assert throttle.isEnabled() and not thumb.property("muted") and throttle.opacity() == 1
                point = thumb.mapToScene(thumb.boundingRect().center()).toPoint()
                moved = point - QPoint(0, 80)
                with patch.object(pane.cab, "setSpeed") as speed:
                    QTest.touchEvent(window, touch).press(0, point, window).commit()
                    observe_scene(window)
                    QTest.touchEvent(window, touch).move(0, moved, window).commit()
                    observe_scene(window)
                    assert throttle.property("dragging")
                    QTest.touchEvent(window, touch).release(0, moved, window).commit()
                    speed.assert_called_once()
                    assert speed.call_args.args[0] > 0
        except BaseException:
            traceback.print_exc()
            failures.append(True)
        finally:
            app.quit()
    when_native_ready(app, checks,
                      window_query=lambda: native_window(app, 'deck'),
                      on_failure=failures.append)
    return app
"""
    + DECK_RUN
)


# Deliberately hold a server acknowledgment while exercising real touchscreen controls.
# noinspection SpellCheckingInspection
RESPONSIVE_SETUP = (
    DECK_SETUP
    + r"""
from threading import Event
from unittest.mock import PropertyMock
from time import monotonic, thread_time
import json
from tests.ui.native_deck_support import wait_for_native_target, when_native_ready
from pytrain_ui.qt.command_sender import QueuedCommandSender
from tests.ui.sender_queue_receipts import ExplicitReleaseGate, finish_normal_queue
from pytrain.protocol.command_req import CommandReq
from pytrain.protocol.tmcc1.tmcc1_constants import TMCC1EngineCommandEnum, TMCC1HaltCommandEnum
from pytrain.protocol.tmcc2.tmcc2_constants import TMCC2EngineCommandEnum

def factory(argv):
    app = QGuiApplication(argv)
    def checks():
        sender = None
        reset_started, halted, bell = (Event() for _ in range(3))
        unblock = ExplicitReleaseGate()
        delivered = []
        try:
            from PySide6.QtQml import QQmlEngine
            window = native_window(app, 'deck')
            deck = QQmlEngine.contextForObject(window).contextProperty("deckController")
            deck._timer.stop()
            pane = deck.right
            sender = pane.cab.request_sender.__self__
            assert isinstance(sender, QueuedCommandSender), (
                "Production Deck startup must always install queued delivery"
            )
            pane.evaluate('window.changeScope("ENGINE", false); window.engineCatalogVisible = false')
            reset, reset_point = wait_for_native_target(
                window, lambda: pane.workspace.findChild(QObject, "cabResetButton"))
            assert reset.findChild(QObject, "cabButtonLabel") is None, "Reset must be a direct FunctionButton"
            assert reset.findChild(QObject, "functionButtonLabel") is not None
            stop = next(item for item in pane.workspace.findChildren(QObject, "allStopButton") if item.isVisible())
            reset_point = reset.mapToScene(reset.boundingRect().center()).toPoint()
            stop_point = stop.mapToScene(stop.boundingRect().center()).toPoint()
            touch = QTest.createTouchDevice()

"""
)

RESPONSIVE_BLOCKING_CHECKS = r"""
            def slow_transport(request, *args, **kwargs):
                delivered.append(request.command)
                if request.command == TMCC1EngineCommandEnum.RESET:
                    reset_started.set()
                    assert unblock.wait(2)
                elif request.command == TMCC1HaltCommandEnum.HALT:
                    halted.set()
                elif request.command == TMCC1EngineCommandEnum.RING_BELL:
                    bell.set()
            with patch.object(CommandReq, "send", slow_transport):
                QTest.touchEvent(window, touch).press(0, reset_point, window).commit()
                assert reset_started.wait(1)
                assert reset.property("visualPressed")
                QTest.touchEvent(window, touch).release(0, reset_point, window).commit()
                assert not reset.property("visualPressed"), "Reset must release while its server reply is blocked"
                pane.cab.bell()
                pane.cab.smokeUp()
                QTest.touchEvent(window, touch).press(0, stop_point, window).commit()
                assert stop.property("visualPressed"), "ALL STOP must visibly depress through its ordinary handler"
                assert stop.findChild(QObject, "buttonBevel").property("depressed")
                assert halted.wait(1), "ALL STOP must bypass blocked ordinary transport"
                assert not bell.is_set(), "Ordinary commands must retain FIFO order behind Reset"
                assert not unblock.is_set()
                QTest.touchEvent(window, touch).release(0, stop_point, window).commit()
                assert not stop.property("visualPressed"), "ALL STOP must release without a flash delay"
                assert not stop.findChild(QObject, "buttonBevel").property("depressed")
                scope = visual_named(pane.workspace, "scopeButton-ROUTE")
                point = scope.mapToScene(scope.boundingRect().center()).toPoint()
                QTest.touchEvent(window, touch).press(0, point, window).commit()
                QTest.touchEvent(window, touch).release(0, point, window).commit()
                assert pane.evaluate("window.activeScope") == "ROUTE", (
                    "Scope navigation must finish on release, even during a blocked send"
                )
                unblock.set()
                finish_normal_queue(sender)
                assert not unblock.expired, 'A deadline is a fixture failure, never an intentional Reset release'
                assert halted.wait(1) and not bell.is_set()
                assert delivered == [TMCC1EngineCommandEnum.RESET, TMCC1HaltCommandEnum.HALT], (
                    "Halt discards all pending ordinary work, including sound and lights"
                )
                pane.cab.bell()
                wait_until(bell.is_set, "A deliberate new command must work after Halt")
                finish_normal_queue(sender)
                assert delivered == [TMCC1EngineCommandEnum.RESET, TMCC1HaltCommandEnum.HALT,
                                     TMCC1EngineCommandEnum.RING_BELL]
"""

# The application profile token in this embedded scenario is intentionally lowercase.
# noinspection SpellCheckingInspection
RESET_CADENCE_CHECKS = r"""
            pane.evaluate('window.changeScope("ENGINE", false); window.engineCatalogVisible = false')
            QTest.qWait(30)
            click_times, admission_clock, admission_cpu, delivery_clock = [], [], [], []
            # Observe the actual queue boundary separately from GUI activation and transport.
            # noinspection PyProtectedMember
            queue = sender._normal
            original_put = queue.put
            def record_admission(item, *args, **kwargs):
                if item is not None:
                    admission_clock.append(monotonic())
                    admission_cpu.append(thread_time())
                return original_put(item, *args, **kwargs)
            reset.clicked.connect(lambda: click_times.append(monotonic()))
            assert reset.property("repeatWhileHeld") and reset.property("repeatInterval") == 100
            decorator = reset.findChild(QObject, "functionButtonGestureDecorator")
            assert decorator is not None and decorator.isVisible(), "Reset must display the shared repeat decoration"
            assert any(child.property("text") == "↻" and child.isVisible()
                       for child in decorator.children() if hasattr(child, "isVisible"))
            sent = []
            def capture_reset(request, **_kwargs):
                delivery_clock.append(monotonic())
                sent.append(request.command)
            with (patch.object(CommandReq, "send", capture_reset),
                  patch.object(queue, "put", side_effect=record_admission)):
                for engine_commands in (TMCC1EngineCommandEnum, TMCC2EngineCommandEnum):
                    with patch("pytrain_ui.adapters.commands.PyTrainCabCommandAdapter._enum_type",
                               new_callable=PropertyMock, return_value=engine_commands):
                        for profile in ("pi", "pycab", "deck"):
                            pane.workspace.setProperty("previewProfile", profile)
                            pane.evaluate('window.changeScope("ENGINE", false); window.engineCatalogVisible = false')
                            reset, reset_point = wait_for_native_target(
                                window, lambda: pane.workspace.findChild(QObject, "cabResetButton"))
                            for use_touch in (False, True):
                                click_times.clear()
                                admission_clock.clear()
                                admission_cpu.clear()
                                delivery_clock.clear()
                                sent.clear()
                                if use_touch:
                                    QTest.touchEvent(window, touch).press(0, reset_point, window).commit()
                                else:
                                    QTest.mousePress(window, Qt.LeftButton, pos=reset_point)
                                assert len(click_times) == 1, "Reset must invoke its first command immediately"
                                QTest.qWait(350)
                                if use_touch:
                                    QTest.touchEvent(window, touch).release(0, reset_point, window).commit()
                                else:
                                    QTest.mouseRelease(window, Qt.LeftButton, pos=reset_point)
                                assert 3 <= len(click_times) <= 4, (profile, use_touch, click_times)
                                intervals = [later - earlier for earlier, later in zip(click_times, click_times[1:])]
                                released_count = len(click_times)
                                assert not reset.property("visualPressed")
                                QTest.qWait(150)
                                assert len(click_times) == released_count, (
                                    "Reset must stop repeating immediately after release"
                                )
                                wait_until(lambda: len(sent) == released_count)
                                assert sent == [engine_commands.RESET] + [engine_commands.RESET_ONLY] * (
                                    released_count - 1
                                ), sent
                                assert len(admission_clock) == released_count
                                milliseconds = lambda values: [(later-earlier)*1000
                                    for earlier,later in zip(values,values[1:])]
                                diagnostic = {
                                    "profile":profile, "touch":use_touch, "commands":engine_commands.__name__,
                                    "activation_ms":milliseconds(click_times),
                                    "admission_ms":milliseconds(admission_clock),
                                    "transport_ms":milliseconds(delivery_clock),
                                    "gui_cpu_ms":milliseconds(admission_cpu),
                                }
                                print("RESET_CADENCE " + json.dumps(diagnostic), flush=True)
                                assert all(0.07 <= interval <= 0.16 for interval in intervals), diagnostic
"""

RESPONSIVE_FINISH = (
    r"""
        except BaseException:
            traceback.print_exc()
            failures.append(True)
        finally:
            unblock.set()
            if sender is not None:
                sender.close()
            app.quit()
    when_native_ready(app, checks,
                      window_query=lambda: next((w for w in app.allWindows()
                                                 if w.property("leftPane") is not None), None),
                      on_failure=failures.append)
    return app
"""
    + DECK_RUN
)

RESPONSIVE_CHILD = RESPONSIVE_SETUP + RESPONSIVE_BLOCKING_CHECKS + RESPONSIVE_FINISH
REPEAT_CADENCE_CHILD = RESPONSIVE_SETUP + RESET_CADENCE_CHECKS + RESPONSIVE_FINISH

# Exercise actual provider button edges through routing and the real three-second guard.
# noinspection SpellCheckingInspection
ADMIN_CHORD_CHILD = (
    DECK_SETUP
    + r"""
from tests.ui.native_accessory_timing import observe_scene, timer_at
from tests.ui.native_deck_timing import fire_single_shot
from types import SimpleNamespace
from pytrain_ui.controls.steam_deck_input import SteamDeckInputProvider

def factory(argv):
    app = QGuiApplication(argv)
    def checks():
        try:
            from PySide6.QtQml import QQmlEngine
            window = native_window(app, 'deck')
            deck = QQmlEngine.contextForObject(window).contextProperty("deckController")
            deck._timer.stop()
            events = []
            def drain():
                batch = events[:]
                events.clear()
                return batch
            pygame = SimpleNamespace(JOYAXISMOTION=1, JOYBUTTONDOWN=2, JOYBUTTONUP=3,
                                     JOYHATMOTION=6, JOYDEVICEADDED=4, JOYDEVICEREMOVED=5,
                                     event=SimpleNamespace(get=drain))
            provider = SteamDeckInputProvider(deck._router.profile, pygame_module=pygame)
            def edge(button, pressed):
                events.append(SimpleNamespace(type=2 if pressed else 3, button=button))
                deck.poll()
            def press(button):
                edge(4, True)
                edge(button, True)
            def release(button):
                edge(button, False)
                edge(4, False)
            with patch.object(deck, "_provider", provider):
                for target, pane in (("left", deck.left), ("right", deck.right)):
                    deck.focusPane(target)
                    pane.evaluate('window.manageVisible = true')
                    deck.poll()
                    admin = pane.controllers["managePyTrainController"]
                    with patch.object(admin, "canRun", return_value=True), patch.object(admin, "run") as run, \
                         patch.object(pane.cab, "sendControllerCommand") as engine_command:
                        admin.changed.emit()
                        observe_scene(window)
                        for button, command in ((2, "QUIT"), (0, "SHUTDOWN"), (1, "REBOOT"), (3, "UPDATE")):
                            press(button)
                            assert pane._admin_press is not None
                            held = pane.workspace.findChild(QObject, "adminCommand-" + command)
                            pending_hold = timer_at(held, 3000)
                            assert pending_hold.property("running")
                            release(button)
                            run.assert_not_called()
                            press(button)
                            fire_single_shot(timer_at(held, 3000))
                            run.assert_called_once_with(command, False)
                            release(button)
                            run.reset_mock()
                        # Disconnect and panel exit must cancel a partially held chord.
                        press(0)
                        with patch.object(
                            provider, "poll", return_value=[DeckAction("disconnect", "global", 0.0, "disconnected")]
                        ):
                            deck.poll()
                        release(0)
                        press(1)
                        pane.evaluate('window.manageVisible = false')
                        deck.poll()
                        release(1)
                        assert pane._admin_press is None
                        canceled_hold = timer_at(pane.workspace.findChild(QObject, "adminCommand-REBOOT"), 3000)
                        assert not canceled_hold.property("running")
                        observe_scene(window)
                        run.assert_not_called()
                        assert pane._admin_press is None
                        engine_command.assert_not_called()
        except BaseException:
            traceback.print_exc()
            failures.append(True)
        finally:
            app.quit()
    when_native_ready(app, checks,
                      window_query=lambda: native_window(app, 'deck'),
                      on_failure=failures.append)
    return app
"""
    + DECK_RUN
)


# Keep All Stop accessible on every profile and outside Deck popup bounds.
# noinspection SpellCheckingInspection
ALL_STOP_POPUP_CHILD = (
    DECK_SETUP
    + r"""
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import pytrain_ui.qt.app as qt_app
from tests.ui.paint_receipts import PaintReceipts
from tests.ui.test_qt_state_info import InfoPublication, admit_info_view
from tests.ui.native_deck_support import wait_for_native_layout as observe_info_halt_layout
from types import SimpleNamespace
from pytrain.protocol.command_req import CommandReq
from pytrain.protocol.tmcc1.tmcc1_constants import TMCC1HaltCommandEnum

# Only the controlled child copies QML and delays the existing capture callback.
# The ordinary scenario loads production QML and remains fully automatic.
delayed_capture = len(sys.argv) > 1 and sys.argv[1] == "delayed-help-capture"
delayed_menu_capture = len(sys.argv) > 1 and sys.argv[1] == "delayed-menu-capture"
withheld_info = len(sys.argv) > 1 and sys.argv[1] == "withheld-info-publication"
if delayed_capture or delayed_menu_capture:
    qml_directory = TemporaryDirectory(prefix="pycab-help-capture-")
    diagnostic_qml = Path(qml_directory.name) / "qml"
    shutil.copytree(Path(qt_app.__file__).parent / "qml", diagnostic_qml)
    scope_path = diagnostic_qml / "PanePopupScope.qml"
    qml = scope_path.read_text().replace("    property bool engaged: false",
        "    property bool engaged: false\n    property bool diagnosticHoldHelpCapture: false\n"
        "    property bool diagnosticHoldMenuCapture: false")
    qml = qml.replace("    function captureGeometry() {",
        "    function captureGeometry() {\n"
        "        if (diagnosticHoldHelpCapture && popup && popup.objectName === 'deckControlsHelp') return\n"
        "        if (diagnosticHoldMenuCapture && popup && (popup.objectName === 'cabNavigationMenu' "
        "|| popup.objectName === 'discardChangesConfirmation')) return")
    scope_path.write_text(qml)

def factory(argv):
    app = QGuiApplication(argv)
    def checks():
        paints = None
        observations, info_graph, stop_graph = [], [], []
        try:
            from PySide6.QtQml import QQmlEngine
            window = native_window(app, 'deck')
            deck = QQmlEngine.contextForObject(window).contextProperty("deckController")
            deck._timer.stop()
            info_by_pane = {}
            for origin in (deck.left, deck.right):
                observation = InfoPublication(origin.controllers["stateInfoController"])
                observations.append(observation)
                info_by_pane[origin] = observation

            def current_halt_items(pane, workspace, scope, profile):
                if (pane.workspace is not workspace or workspace.property("activeScope") != scope
                        or pane.input_state.get("scope") != scope or
                        workspace.property("previewProfile") != profile):
                    return None
                stops = [item for item in workspace.findChildren(QObject, "allStopButton") if item.isVisible()]
                if not stops:
                    return None
                # Do not require exactly one, wanted size or gap here: the
                # original independent emergency-stop assertions own those.
                slots = [item.parentItem() for item in stops]
                stop_graph[:] = [workspace, *slots, *stops]
                return stop_graph if all(item is not None for item in slots) else None

            def observe_halt(pane, scope, profile):
                workspace = pane.workspace
                items = observe_info_halt_layout(window,
                    lambda: current_halt_items(pane, workspace, scope, profile))
                assert tuple(current_halt_items(pane, workspace, scope, profile) or ()) == items, (
                    "The measured All Stop graph must still belong to its originating current pane")
                return items

            def current_roster_info_items(pane, workspace, scope, address):
                if (pane.workspace is not workspace or not workspace.property("stateInfoVisible") or
                        not workspace.property("stateInfoFromRoster") or workspace.property("stateInfoFromTab") or
                        workspace.property("stateInfoScope") != scope or workspace.property("stateInfoId") != address):
                    return None
                controller = pane.controllers["stateInfoController"]
                info = pane.evaluate("window.controllerInfo")
                if info is None or info.property("controller") is not controller:
                    return None
                body = workspace.findChild(QObject,
                    "accessoryInformationPanel" if scope == "ACC" else "operatingCabView")
                stops = [item for item in workspace.findChildren(QObject, "allStopButton") if item.isVisible()]
                if body is None or not stops:
                    return None
                info_graph[:] = [workspace, info, body, *stops]
                return [info, body, *stops]

            def admit_roster_info(pane, observation, scope, address, record, checkpoint):
                workspace = pane.workspace
                items = admit_info_view(observation, window, workspace,
                    lambda: current_roster_info_items(pane, workspace, scope, address),
                    scope, address, record, after=checkpoint)
                current = current_roster_info_items(pane, workspace, scope, address)
                assert current is not None and tuple(current) == items, (
                    "A replaced Info graph cannot borrow the previous graph's layout receipt")
                return items

            def info_admission_observer(observation):
                if not withheld_info:
                    return observation
                original_current, reported = observation.current, []
                def current(*args, **kwargs):
                    valid = original_current(*args, **kwargs)
                    if valid and not reported:
                        reported.append(True)
                        print("CURRENT_INFO_PUBLICATION_WITHHELD", observation.token(), flush=True)
                    return False
                return SimpleNamespace(controller=observation.controller, current=current,
                    token=observation.token, publications=observation.publications, applied=observation.applied)

            paints = PaintReceipts()
            # Direct render callbacks perform primitive locked bookkeeping only.
            window.afterSynchronizing.connect(paints.synchronized, Qt.ConnectionType.DirectConnection)
            window.frameSwapped.connect(paints.swapped, Qt.ConnectionType.DirectConnection)
            def committed_paint():
                generation = paints.commit()
                window.update()
                wait_until(lambda: paints.complete(generation), "Committed popup geometry must synchronize and paint")
            touch = QTest.createTouchDevice()
            sent = []
            with patch.object(CommandReq, "send", lambda request, **_kwargs: sent.append(request)):
                for target, pane in (("left", deck.left), ("right", deck.right)):
                    deck.focusPane(target)
                    pane.workspace.setProperty("deckPane", False)
                    # Display previews are Mac-only; Linux must exercise its real Pi and Deck modes.
                    profiles = ("pi", "pycab", "deck") if sys.platform == "darwin" else ("pi", "deck")
                    if delayed_menu_capture:
                        profiles = ("deck",)
                    for profile in profiles:
                        pane.workspace.setProperty("deckPane", sys.platform != "darwin" and profile == "deck")
                        pane.workspace.setProperty("previewProfile", profile)
                        scopes = ("ENGINE",) if delayed_menu_capture else (
                            "ENGINE", "TRAIN", "SWITCH", "ACCESSORY", "ROUTE")
                        for scope in scopes:
                            pane.evaluate('window.changeScope("' + scope + '", false)')
                            if scope in ("ENGINE", "TRAIN"):
                                pane.cab.selectAddress(scope, 1 if scope == "ENGINE" else 41)
                                pane.evaluate('window.engineCatalogVisible = false')
                            observe_halt(pane, scope, profile)
                            assert pane.workspace.property("steamDeckLayout") is (profile == "deck")
                            assert pane.workspace.property("piLayout") is (profile == "pi")
                            visible_stops = [
                                item
                                for item in pane.workspace.findChildren(QObject, "allStopButton")
                                if item.isVisible()
                            ]
                            assert len(visible_stops) == 1, (
                                target,
                                profile,
                                scope,
                                "Hidden pages must not leave active stop keys",
                            )
                            stop = visible_stops[0]
                            assert stop.isEnabled()
                            slot = stop.parent()
                            for corner in (QPointF(0, 0), QPointF(slot.width(), slot.height())):
                                expected = slot.mapToScene(corner)
                                actual = stop.mapToScene(corner)
                                assert abs(actual.x() - expected.x()) < 1 and abs(actual.y() - expected.y()) < 1, (
                                    profile,
                                    scope,
                                    expected,
                                    actual,
                                )
                            assert slot.width() == (106 if slot.property("compact") else 132)
                            assert slot.height() == (72 if slot.property("compact") else 88)
                            point = stop.mapToScene(stop.boundingRect().center()).toPoint()
                            for popup in ("cabMenu", "discardChanges"):
                                name = "cabNavigationMenu" if popup == "cabMenu" else "discardChangesConfirmation"
                                panel = pane.workspace.findChild(QObject, name)
                                popup_scope = next(item for item in panel.findChildren(QObject)
                                    if item.metaObject().className().startswith("PanePopupScope"))
                                if delayed_menu_capture:
                                    popup_scope.setProperty("diagnosticHoldMenuCapture", True)
                                pane.evaluate(popup + '.open()')
                                def popup_ready():
                                    return panel.property("opened") and (
                                        profile != "deck" or popup_scope.property("geometryActive"))
                                if delayed_menu_capture:
                                    wait_until(lambda: panel.property("opened") and popup_scope.property("engaged"))
                                    committed_paint()
                                    assert not popup_ready(), (
                                        "Opened and painted must not acknowledge pending scope capture")
                                    content = panel.property("contentItem")
                                    initial_top = content.mapToScene(QPointF(0, -panel.property("topPadding"))).y()
                                    initial_bottom = stop.mapToScene(QPointF(0, stop.height())).y()
                                    print("MENU_OPENED_BEFORE_CAPTURE", target, popup, initial_top, initial_bottom,
                                          "initial_gap_satisfied", initial_top >= initial_bottom + 8, flush=True)
                                    popup_scope.setProperty("diagnosticHoldMenuCapture", False)
                                wait_until(
                                    popup_ready, "Popup opening and its existing Deck scope capture must complete")
                                committed_paint()
                                assert [item for item in pane.workspace.findChildren(QObject, "allStopButton")
                                        if item.isVisible()] == [stop], "Popups must not add another All Stop key"
                                if profile == "deck":
                                    content = panel.property("contentItem")
                                    top = content.mapToScene(QPointF(0, -panel.property("topPadding"))).y()
                                    bottom = stop.mapToScene(QPointF(0, stop.height())).y()
                                    assert top >= bottom + 8, "Keep popup panels below the existing All Stop"
                                for use_touch in (False, True):
                                    before = len(sent)
                                    if use_touch:
                                        QTest.touchEvent(window, touch).press(0, point, window).commit()
                                    else:
                                        QTest.mousePress(window, Qt.LeftButton, pos=point)
                                    assert stop.property("visualPressed"), (profile, scope, popup, use_touch)
                                    if use_touch:
                                        QTest.touchEvent(window, touch).release(0, point, window).commit()
                                    else:
                                        QTest.mouseRelease(window, Qt.LeftButton, pos=point)
                                    assert not stop.property("visualPressed")
                                    wait_until(lambda: len(sent) == before + 1)
                                    assert sent[-1].command == TMCC1HaltCommandEnum.HALT
                                    assert pane.evaluate(popup + ".visible"), (
                                        "All Stop must preserve an open editor or menu"
                                    )
                                closed = []
                                def popup_closed():
                                    closed.append(True)
                                panel.closed.connect(popup_closed)
                                pane.evaluate(popup + '.close()')
                                wait_until(lambda: closed and not panel.property("visible")
                                           and not popup_scope.property("engaged")
                                           and not popup_scope.property("geometryActive"),
                                           "Popup close and scope retirement must finish before the next popup")
                                panel.closed.disconnect(popup_closed)
                                assert closed == [True]
                                if delayed_menu_capture:
                                    print("MENU_SCOPE_CAPTURE_AND_CLOSE_COMPLETED", target, popup, flush=True)
                            if profile == "deck" and scope in ("ENGINE", "TRAIN", "ACCESSORY"):
                                if scope in ("ENGINE", "TRAIN"):
                                    pane.workspace.setProperty("engineCatalogVisible", True)
                                observe_halt(pane, scope, profile)
                                original = next(item for item in pane.workspace.findChildren(QObject, "allStopButton")
                                                if item.isVisible())
                                info_scope = "ACC" if scope == "ACCESSORY" else scope
                                address = 12 if scope == "ACCESSORY" else 41 if scope == "TRAIN" else 1
                                observation = info_by_pane[pane]
                                expected_record = store.get_state(CommandScope[info_scope], address, create=False)
                                assert expected_record is not None
                                checkpoint = observation.checkpoint()
                                pane.evaluate('window.openStateInfo("'+info_scope+'",'+str(address)+',true)')
                                admit_roster_info(pane, info_admission_observer(observation), info_scope, address,
                                                  expected_record, checkpoint)
                                shown = [item for item in pane.workspace.findChildren(QObject, "allStopButton")
                                         if item.isVisible()]
                                assert shown == [original], "Roster Info must reuse its originating All Stop"
                                assert original.isEnabled(), "Disabling a roster must never disable emergency halt"
                                body = pane.workspace.findChild(QObject,
                                    "accessoryInformationPanel" if scope == "ACCESSORY" else "operatingCabView")
                                assert body.mapToScene(QPointF(0,0)).y() >= original.mapToScene(
                                    QPointF(0,original.height())).y()
                                before = len(sent)
                                QTest.mouseClick(window, Qt.LeftButton,
                                    pos=original.mapToScene(original.boundingRect().center()).toPoint())
                                wait_until(lambda: len(sent) == before + 1)
                                assert sent[-1].command == TMCC1HaltCommandEnum.HALT
                                assert pane.workspace.property("stateInfoVisible")
                                before_close = observation.token()[0]
                                pane.evaluate('window.closeStateInfo()')
                                assert observation.token()[0] > before_close, (
                                    "Close must invalidate this Info generation")
                                assert not pane.workspace.property("stateInfoVisible")
                                if scope in ("ENGINE", "TRAIN"):
                                    pane.workspace.setProperty("engineCatalogVisible", False)
                                observe_halt(pane, scope, profile)
                    pane.evaluate('window.changeScope("ENGINE", false); window.engineCatalogVisible = false')
                    pane.workspace.setProperty("deckPane", True)
                    pane.workspace.setProperty("previewProfile", "")
                    observe_halt(pane, "ENGINE", "")
                    stop = next(
                        item for item in pane.workspace.findChildren(QObject, "allStopButton") if item.isVisible()
                    )
                    point = stop.mapToScene(stop.boundingRect().center()).toPoint()
                    help_panel = window.findChild(QObject, "deckControlsHelp")
                    help_scope = next(item for item in help_panel.findChildren(QObject)
                                      if item.metaObject().className().startswith("PanePopupScope"))
                    if delayed_capture:
                        help_scope.setProperty("diagnosticHoldHelpCapture", True)
                    deck.showControls()
                    def help_ready():
                        return help_panel.property("opened") and help_scope.property("geometryActive")
                    if delayed_capture:
                        wait_until(lambda: help_panel.property("opened") and help_scope.property("engaged"))
                        committed_paint()
                        assert not help_ready(), "Opened alone must not acknowledge deferred scope capture"
                        content = help_panel.property("contentItem")
                        initial_top = content.mapToScene(QPointF(0, -help_panel.property("topPadding"))).y()
                        control_stops = [next(item for item in other.workspace.findChildren(QObject, "allStopButton")
                                              if item.isVisible()) for other in (deck.left, deck.right)]
                        bottoms = [existing.mapToScene(QPointF(0, existing.height())).y()
                                   for existing in control_stops]
                        assert any(initial_top < bottom + 8 for bottom in bottoms), (
                            "The control must expose the unscoped overlap before capture")
                        print("HELP_OPENED_BEFORE_CAPTURE", target, flush=True)
                        help_scope.setProperty("diagnosticHoldHelpCapture", False)
                    wait_until(help_ready, "Help must finish its existing deferred geometry capture")
                    committed_paint()
                    content = help_panel.property("contentItem")
                    top = content.mapToScene(QPointF(0, -help_panel.property("topPadding"))).y()
                    for other in (deck.left, deck.right):
                        existing = next(item for item in other.workspace.findChildren(QObject, "allStopButton")
                                        if item.isVisible())
                        assert top >= existing.mapToScene(QPointF(0, existing.height())).y() + 8
                    print("HELP_SCOPE_READY", target, flush=True)
                    before = len(sent)
                    QTest.mouseClick(window, Qt.LeftButton, pos=point)
                    wait_until(lambda: len(sent) == before + 1)
                    assert sent[-1].command == TMCC1HaltCommandEnum.HALT
                    assert deck.controlsVisible
                    deck.closeControls()
        except BaseException:
            traceback.print_exc()
            failures.append(True)
        finally:
            # Attempt every owned cleanup even when one observer fails.
            cleanup_actions = [observation.close for observation in observations]
            if paints is not None:
                cleanup_actions.extend((lambda: window.afterSynchronizing.disconnect(paints.synchronized),
                                        lambda: window.frameSwapped.disconnect(paints.swapped)))
            for cleanup in cleanup_actions:
                try:
                    assert cleanup() is not False, "The scoped Info/Halt observer must disconnect"
                except BaseException:
                    traceback.print_exc()
                    failures.append(True)
            observations.clear()
            info_graph.clear()
            stop_graph.clear()
            app.quit()
    when_native_ready(app, checks,
                      window_query=lambda: native_window(app, 'deck'),
                      on_failure=failures.append)
    return app
"""
    + DECK_RUN.replace(
        'with patch("PySide6.QtGui.QGuiApplication", side_effect=factory),',
        'with (patch("pytrain_ui.qt.app.files", return_value=diagnostic_qml) '
        "if delayed_capture or delayed_menu_capture else nullcontext()), "
        'patch("PySide6.QtGui.QGuiApplication", side_effect=factory),',
    )
)


@pytest.mark.qt_gui
def test_roster_info_halt_checks_require_the_current_publication_receipt():
    result = run_native_program(ALL_STOP_POPUP_CHILD, arguments=("withheld-info-publication",), timeout=60)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "CURRENT_INFO_PUBLICATION_WITHHELD" in result.stdout
    assert "The intended Info publication and owning view did not bind" in result.stderr


@pytest.mark.qt_gui
def test_help_popup_observes_deferred_scope_capture_before_asserting_all_stop_gap():
    result = run_native_program(ALL_STOP_POPUP_CHILD, arguments=("delayed-help-capture",), timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
    for target in ("left", "right"):
        assert f"HELP_OPENED_BEFORE_CAPTURE {target}" in result.stdout
        assert f"HELP_SCOPE_READY {target}" in result.stdout


@pytest.mark.qt_gui
def test_menu_popups_observe_scope_capture_and_closed_before_next_open():
    result = run_native_program(ALL_STOP_POPUP_CHILD, arguments=("delayed-menu-capture",), timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
    for target in ("left", "right"):
        for popup in ("cabMenu", "discardChanges"):
            assert f"MENU_OPENED_BEFORE_CAPTURE {target} {popup}" in result.stdout
            assert f"MENU_SCOPE_CAPTURE_AND_CLOSE_COMPLETED {target} {popup}" in result.stdout


# Scope keys navigate on the first release on every profile, retaining keypad gestures.
# noinspection SpellCheckingInspection
SCOPE_NAVIGATION_CHILD = (
    DECK_SETUP
    + r"""
from tests.ui.native_deck_timing import fire_single_shot, fire_scope_hold
from tests.ui.native_accessory_timing import classifier
from tests.ui.native_deck_support import wait_for_native_layout
from tests.ui.native_pointer_timing import pointer_event, unprocessed_turn

def scope_profile_items(pane, workspace, bar, profile):
    if (pane.workspace is workspace and workspace.property('previewProfile') == profile
            and workspace.findChild(QObject, 'cabScopeBar') is bar):
        return (bar,)
    return None


def scope_keypad_sequence(window, pane, bar, activate, expected_intents):
    # A component intent is not a claim that full-app rendering classifies a
    # physical double tap. The cheap ScopeBar fixture owns that input boundary.
    assert expected_intents in ((('ENGINE', False), ('ENGINE', True)), (('ENGINE', True),))
    owner = pane.evaluate('window.controllerRoster')
    keypad = pane.workspace.findChild(QObject, 'engineTmccKeypad')
    assert owner is not None and keypad is not None
    assert pane.workspace.property('activeScope') == 'ENGINE'
    assert keypad.property('popupOwner') is owner
    assert not keypad.property('visible') and not keypad.property('opened'), (
        'A previous acknowledged keypad opening must close before a new intent')
    body = keypad.property('contentItem')
    scopes = [item for item in keypad.children()
              if item.property('popup') is keypad and item.property('owner') is owner]
    assert body is not None and len(scopes) == 1
    popup_scope = scopes[0]
    previous = keypad.property('powerGeneration')
    assert type(previous) is int
    opened, intents = [], []
    issued = False
    primary = None

    def current():
        return (pane.workspace.property('activeScope') == 'ENGINE'
                and pane.evaluate('window.controllerRoster') is owner
                and pane.workspace.findChild(QObject, 'cabScopeBar') is bar
                and pane.workspace.findChild(QObject, 'engineTmccKeypad') is keypad
                and owner.property('scope') == 'ENGINE'
                and owner.property('cab') is pane.workspace.property('cabController')
                and owner.property('catalog') is pane.workspace.property('engineCatalogController')
                and owner.property('selection') is pane.workspace.property('selectedEngineController')
                and keypad.property('popupOwner') is owner
                and keypad.property('contentItem') is body
                and popup_scope.property('popup') is keypad
                and popup_scope.property('owner') is owner)

    def intended(scope, show_keypad):
        if issued:
            intents.append((scope, show_keypad))

    def acknowledged():
        if (issued and current() and keypad.property('opened')
                and keypad.property('powerGeneration') == previous + 1):
            opened.append(True)

    def displayed():
        if (current() and opened == [True] and tuple(intents) == expected_intents
                and keypad.property('opened') and keypad.property('powerGeneration') == previous + 1
                and (not pane.workspace.property('steamDeckLayout')
                     or popup_scope.property('geometryActive'))):
            return (bar, body)
        return None

    connections = ((bar.scopePressed, intended), (keypad.opened, acknowledged))
    attached = []
    try:
        for connection, callback in connections:
            connection.connect(callback)
            attached.append((connection, callback))
        issued = True
        activate()
        wait_until(lambda: opened == [True] and tuple(intents) == expected_intents,
                   'The new originating keypad intent must publish its own opening')
        measured = wait_for_native_layout(window, displayed)
        assert measured == (bar, body) and displayed() == (bar, body), (
            'The newly opened keypad must still belong to the current originating pane after paint')
        assert keypad.property('errorText') == ''
        return keypad
    except BaseException as error:
        primary = error
        raise
    finally:
        issued = False
        cleanup_errors = []
        for connection, callback in reversed(attached):
            try:
                if connection.disconnect(callback) is False:
                    raise AssertionError('A keypad sequence receipt failed to disconnect')
            except BaseException as cleanup_error:
                cleanup_errors.append(cleanup_error)
        if cleanup_errors:
            if primary is None:
                raise next((failure for failure in cleanup_errors if not isinstance(failure, Exception)),
                           cleanup_errors[0])
            for cleanup_error in cleanup_errors:
                primary.add_note('Keypad receipt cleanup failed: ' + type(cleanup_error).__name__)


def close_scope_keypad(pane, keypad):
    owner = pane.evaluate('window.controllerRoster')
    scopes = [item for item in keypad.children()
              if item.property('popup') is keypad and item.property('owner') is owner]
    assert len(scopes) == 1 and keypad.property('popupOwner') is owner
    assert keypad.property('opened'), 'The current opening must be acknowledged before close'
    popup_scope = scopes[0]
    closed = []
    primary = None

    def acknowledged():
        closed.append(True)

    connection = keypad.closed
    connection.connect(acknowledged)
    try:
        pane.evaluate('engineCatalog.cancelTransientPanels()')
        wait_until(lambda: closed == [True] and not keypad.property('visible')
                   and not keypad.property('opened') and not popup_scope.property('geometryActive'),
                   'The acknowledged keypad must close and release its pane before another input')
        assert pane.evaluate('window.controllerRoster') is owner
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            if connection.disconnect(acknowledged) is False:
                raise AssertionError('The keypad close receipt failed to disconnect')
        except BaseException as cleanup_error:
            if primary is None:
                raise
            primary.add_note('Keypad close receipt cleanup failed: ' + type(cleanup_error).__name__)

def factory(argv):
    app = QGuiApplication(argv)
    def checks():
        try:
            from PySide6.QtQml import QQmlEngine
            window = native_window(app, 'deck')
            deck = QQmlEngine.contextForObject(window).contextProperty("deckController")
            deck._timer.stop()
            pane = deck.left
            workspace = pane.workspace
            pane.workspace.setProperty("deckPane", False)
            bar = pane.workspace.findChild(QObject, "cabScopeBar")
            events = []
            bar.scopePressed.connect(lambda scope, keypad: events.append((scope, keypad)))
            touch = QTest.createTouchDevice()
            # Display previews are Mac-only; Linux must exercise its real Pi and Deck modes.
            profiles = ("pi", "pycab", "deck") if sys.platform == "darwin" else ("pi", "deck")
            for profile in profiles:
                pane.workspace.setProperty("deckPane", sys.platform != "darwin" and profile == "deck")
                pane.workspace.setProperty("previewProfile", profile)
                wait_for_native_layout(window, lambda: scope_profile_items(pane, workspace, bar, profile))
                assert pane.workspace.property("steamDeckLayout") is (profile == "deck")
                assert pane.workspace.property("piLayout") is (profile == "pi")
                assert bar.height() == (64 if profile == "deck" else 84)
                for use_touch in (False, True):
                    pane.evaluate(
                        (
                            'engineCatalog.cancelTransientPanels(); window.changeScope("ENGINE", false); '
                            'window.engineCatalogVisible = false'
                        )
                    )
                    events.clear()
                    def press(point):
                        turn = unprocessed_turn()
                        pointer_event(window, QPointF(point), "press", device=touch if use_touch else None)
                        assert turn(), "Scope press must not process a queued event turn"
                    def release(point):
                        turn = unprocessed_turn()
                        pointer_event(window, QPointF(point), "release", device=touch if use_touch else None)
                        assert turn(), "Scope release must not process a queued event turn"
                    for scope in ("SWITCH", "ROUTE"):
                        key = visual_named(pane.workspace, "scopeButton-" + scope)
                        point = key.mapToScene(key.boundingRect().center()).toPoint()
                        previous = pane.evaluate('window.activeScope')
                        press(point)
                        assert key.property("visualPressed"), "Scope keys must use the shared press feedback"
                        assert pane.evaluate('window.activeScope') == previous
                        release(point)
                        assert not key.property("visualPressed"), "Scope keys must release immediately"
                        assert pane.evaluate('window.activeScope') == scope, (profile, use_touch, scope)
                        assert events[-1] == (scope, False)
                    pending_classifier = classifier(key)
                    assert pending_classifier.property("immediateSingleTap")
                    fire_single_shot(pending_classifier)
                    assert len(events) == 2, "The double-tap timer must not repeat a completed scope switch"
                    # Prepare the existing roster. Classifier/native double-tap wiring is
                    # tested separately from this full application's deferred consumer.
                    pane.evaluate('window.changeScope("ENGINE", false); window.changeScope("ENGINE", false)')
                    from tests.ui.native_deck_support import wait_for_native_target
                    key, _ = wait_for_native_target(
                        window, lambda: visual_named(pane.workspace, "scopeButton-ENGINE"))
                    first = key.mapToScene(QPointF(10, key.height() / 2)).toPoint()
                    second = key.mapToScene(QPointF(key.width() - 10, key.height() / 2)).toPoint()
                    # Classifier/wiring is exercised by the small actual ScopeBar fixture.
                    # Here deliver its exact false/true component intents to the real app.
                    def keypad_intents():
                        bar.scopePressed.emit("ENGINE", False)
                        bar.scopePressed.emit("ENGINE", True)
                    keypad = scope_keypad_sequence(
                        window, pane, bar, keypad_intents, (("ENGINE", False), ("ENGINE", True)))
                    assert events[-2:] == [("ENGINE", False), ("ENGINE", True)]
                    close_scope_keypad(pane, keypad)
                    def hold_scope():
                        press(first)
                        fire_scope_hold(key)
                        release(first)
                    keypad = scope_keypad_sequence(window, pane, bar, hold_scope, (("ENGINE", True),))
                    assert events[-1] == ("ENGINE", True)
                    assert len(events) == 5, "Hold must open one keypad without a trailing single tap"
                    close_scope_keypad(pane, keypad)
                    events.clear()
                    for scope in ("SWITCH", "ROUTE", "SWITCH"):
                        key = visual_named(pane.workspace, "scopeButton-" + scope)
                        point = key.mapToScene(key.boundingRect().center()).toPoint()
                        press(point)
                        release(point)
                    assert events == [("SWITCH", False), ("ROUTE", False), ("SWITCH", False)], (
                        "Changing keys must cancel the previous key's double-tap window"
                    )
                    pending_classifier = classifier(key)
                    assert pending_classifier.property("immediateSingleTap")
                    fire_single_shot(pending_classifier)
                    assert len(events) == 3, "Canceled scope windows must not deliver stale taps"
        except BaseException:
            traceback.print_exc()
            failures.append(True)
        finally:
            app.quit()
    when_native_ready(app, checks,
                      window_query=lambda: native_window(app, 'deck'),
                      on_failure=failures.append)
    return app
"""
    + DECK_RUN
)


# Keep native Qt application ownership and child-process diagnostics isolated for this scenario.
# noinspection DuplicatedCode
@pytest.mark.qt_gui
@pytest.mark.parametrize(
    "scenario",
    [
        DECK_CHILD,
        BUTTON_CHILD,
        ADMIN_SCROLL_CHILD,
        THROTTLE_CHILD,
        RELEASE_STOP_CHILD,
        PANEL_CHILD,
        SUSTAINED_CHILD,
        DISABLED_THROTTLE_CHILD,
        RESPONSIVE_CHILD,
        ADMIN_CHORD_CHILD,
        ALL_STOP_POPUP_CHILD,
        SCOPE_NAVIGATION_CHILD,
    ],
    ids=[
        "workspaces",
        "buttons",
        "admin-scroll",
        "throttle",
        "release-stop",
        "panel-navigation",
        "sustained-throttle",
        "disabled-throttle",
        "responsive-keys",
        "admin-chords",
        "all-stop-popups",
        "scope-navigation",
    ],
)
def test_deck_workspaces_and_profile_targets_are_independent(scenario: str) -> None:
    pytest.importorskip("PySide6")
    result = run_native_program(scenario, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "TypeError:" not in result.stderr, result.stderr
    assert "ReferenceError:" not in result.stderr, result.stderr
    assert "Binding loop detected" not in result.stderr, result.stderr


@pytest.mark.qt_gui
def test_native_workspace_sort_cannot_pass_without_current_name_activation_receipt():
    anchor = "from tests.ui.native_sort_activation import click_native_sort_and_wait"
    assert DECK_CHILD.count(anchor) == 1
    # The real click, production 400 ms timer, selected signal, and model update
    # still execute. Only this control withholds the new activation observation.
    source = DECK_CHILD.replace(
        anchor,
        anchor
        + "\n"
        + r"""
from tests.ui.native_sort_activation import SortActivationReceipt
_original_observe = SortActivationReceipt.observe
def withhold_activation(self, event, *args, **kwargs):
    if event == "activated":
        print("WITHHELD_CURRENT_NAME_ACTIVATION", flush=True)
        return
    return _original_observe(self, event, *args, **kwargs)
SortActivationReceipt.observe = withhold_activation
""",
    )
    result = run_native_program(source, timeout=60)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "WITHHELD_CURRENT_NAME_ACTIVATION" in result.stdout
    assert "The current native Name sort activation did not complete" in result.stderr


@pytest.mark.qt_gui
def test_accessory_workspace_name_sort_requires_its_own_activation_receipt():
    anchor = "from tests.ui.native_sort_activation import click_native_sort_and_wait"
    assert DECK_CHILD.count(anchor) == 1
    source = DECK_CHILD.replace(
        anchor,
        anchor
        + "\n"
        + r"""
from tests.ui.native_sort_activation import SortActivationReceipt
_original_scope_observe = SortActivationReceipt.observe
def withhold_accessory_activation(self, event, *args, **kwargs):
    if event == "activated" and self._expected_key == "NAME":
        print("WITHHELD_CURRENT_ACCESSORY_NAME_ACTIVATION", flush=True)
        return
    return _original_scope_observe(self, event, *args, **kwargs)
SortActivationReceipt.observe = withhold_accessory_activation
""",
    )
    result = run_native_program(source, timeout=60)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "WITHHELD_CURRENT_ACCESSORY_NAME_ACTIVATION" in result.stdout
    assert "The current native Name sort activation did not complete" in result.stderr


# Exercise real TCP waits, command dependencies, and state feedback; only the
# hardware-facing application setup is borrowed from the native Deck fixture.
# noinspection SpellCheckingInspection
TCP_FEEDBACK_CHILD = (
    DECK_SETUP
    + r"""
import socketserver
from threading import Event, Thread
from PySide6.QtCore import QRect, Qt
from tests.ui.paint_receipts import PaintReceipts
from tests.ui.native_deck_support import wait_for_native_target
from pytrain_ui.qt.state_change_bridge import QtStateChangeBridge
from pytrain.comm.comm_buffer import CommBuffer, CommBufferProxy
from pytrain.protocol.command_req import CommandReq
from pytrain.protocol.tmcc1.tmcc1_constants import TMCC1EngineCommandEnum as Engine
from pytrain_ui.qt.app import _run
from pytrain_ui.qt.command_sender import QueuedCommandSender
from pytrain_ui.qt.deck import QtDeckPane

real_send = CommandReq.send
mode = sys.argv[1]
hold_publication = len(sys.argv) > 2 and sys.argv[2] == "hold-publication"
duplicate_publication = len(sys.argv) > 2 and sys.argv[2] == "duplicate-publication"
started, unblock, timed_out, bell_received = (Event() for _ in range(4))
packets = []
# Seed a known direction so Reset changes speed, while its direction echo is redundant.
store(CommandReq.build(Engine.FORWARD_DIRECTION, 1))
store(CommandReq.build(Engine.ABSOLUTE_SPEED, 1, 7))

class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        command = CommandReq.from_bytes(self.request.recv(1024))
        packets.append(command)
        store(command)
        if len(packets) == 1:
            started.set()
            if not unblock.wait(3):
                timed_out.set()
        if command.command == Engine.RING_BELL:
            bell_received.set()
        self.request.sendall(bytes((2, 16, 7)) + b"127.0.0.1")

server = socketserver.TCPServer(("127.0.0.1", 0), Handler)
Thread(target=server.serve_forever, daemon=True).start()

def factory(argv):
    app = QGuiApplication(argv)
    def checks():
        sender = None
        paints = None
        try:
            from PySide6.QtQml import QQmlEngine
            window = native_window(app, ("deck" if mode == "deck" else "cab"))
            context = QQmlEngine.contextForObject(window)
            if mode == "deck":
                deck = context.contextProperty("deckController")
                deck._timer.stop()
                pane = deck.right
            else:
                pane = QtDeckPane({"cabController": context.contextProperty("cabController")})
                pane.workspace = window.property("workspace")
            sender = pane.cab.request_sender.__self__
            assert isinstance(sender, QueuedCommandSender), "Every Qt profile must keep transport off the GUI thread"
            pane.evaluate('window.changeScope("ENGINE", false); window.engineCatalogVisible = false')
            cache = pane.cab.presentation_cache
            bridge, = app.findChildren(QtStateChangeBridge)
            def drained():
                # Observe actual pipeline ownership, never desired model values.
                loader = cache._loader
                return (bridge._subscription.pending_count == 0 and not loader._pending
                        and not loader._dirty and not loader._timer.isActive()
                        and not pane.cab._state_update_timer.isActive())
            wait_until(drained)
            reset, point = wait_for_native_target(window, lambda: visual_named(pane.workspace, "cabResetButton"))
            bell, bell_point = wait_for_native_target(
                window, lambda: visual_named(pane.workspace, "actionControl_bell"))
            assert pane.cab.speed == 7
            initial_frame = pane.cab._state_port.frame
            selected_generation = pane.cab._target_generation
            live_state = store.get_state(CommandScope.ENGINE, 1)
            publications = []
            def capture_published(snapshot):
                frame = snapshot.frames.get((CommandScope.ENGINE, 1))
                if frame is not None:
                    publications.append(frame)
            cache._loader.ready.connect(capture_published)
            if hold_publication:
                # Negative control: transport/cache may complete without selected model delivery.
                cache.changed.disconnect(pane.cab._apply_cab_cache)
            paints = PaintReceipts()
            # Render-thread callbacks perform locked primitive bookkeeping only.
            window.afterSynchronizing.connect(paints.synchronized, Qt.ConnectionType.DirectConnection)
            window.frameSwapped.connect(paints.swapped, Qt.ConnectionType.DirectConnection)
            def paint_committed(generation):
                window.update()
                wait_until(lambda: paints.complete(generation), "The committed input must synchronize and paint")
            updates, configurations = [], []
            pane.cab.stateChanged.connect(lambda: updates.append(pane.cab.speed))
            pane.cab.configurationChanged.connect(lambda: configurations.append(True))
            proxy = CommBufferProxy("127.0.0.1", server.server_address[1])
            touch = QTest.createTouchDevice()
            corner = reset.mapToScene(QPointF(0, 0)).toPoint()
            rectangle = QRect(corner.x(), corner.y(), round(reset.width()), round(reset.height()))
            with patch.object(CommandReq, "send", real_send), patch.object(CommBuffer, "build", return_value=proxy):
                QTest.touchEvent(window, touch).press(0, point, window).commit()
                generation = paints.commit()
                assert reset.property("visualPressed"), "Reset must react when native input returns"
                assert started.wait(1)
                assert not timed_out.is_set(), "Reset's socket wait must not block the press handler"
                paint_committed(generation)
                down = window.grabWindow().copy(rectangle)
                assert reset.property("visualPressed")
                QTest.touchEvent(window, touch).release(0, point, window).commit()
                generation = paints.commit()
                assert not reset.property("visualPressed"), "Reset must release when native input returns"
                paint_committed(generation)
                up = window.grabWindow().copy(rectangle)
                assert not reset.property("visualPressed")
                assert not reset.findChild(QObject, "buttonBevel").property("depressed")
                assert not down.isNull() and not up.isNull() and down != up, "Reset must repaint before acknowledgment"
                assert not unblock.is_set() and not timed_out.is_set()
                assert visual_named(pane.workspace, "actionControl_bell") is bell, (
                    "Numeric feedback must retain action delegates"
                )
                QTest.touchEvent(window, touch).press(0, bell_point, window).commit()
                QTest.touchEvent(window, touch).release(0, bell_point, window).commit()
                assert not bell_received.is_set(), "Bell must preserve normal command order behind Reset"
                unblock.set()
                # Preserve the original one-second transport receipt watchdog.
                def transport_receipt(event, message):
                    assert event.wait(1), message
                    assert event.is_set(), message
                transport_receipt(bell_received, "Bell must reach TCP after Reset")
                transport_done, transport_errors = Event(), []
                class DeliveryFence:
                    def send(self):
                        pass
                def transport_complete(error):
                    transport_errors.append(error)
                    transport_done.set()
                sender.submit(DeliveryFence(), on_complete=transport_complete)
                transport_receipt(transport_done, "All preceding TCP acknowledgments must complete")
                assert transport_errors == [None]
                def feedback_published():
                    frame = cache.get(CommandScope.ENGINE, 1)
                    return (frame is not initial_frame and frame.live is live_state
                            and frame.state.speed == 0 and any(receipt is frame for receipt in publications)
                            and drained())
                wait_until(feedback_published, "Automatic Reset snapshot publication must finish")
                if duplicate_publication:
                    # This control recaptures only after genuine automatic feedback.
                    # Ordinary profiles never force feedback refresh/application.
                    selected_before = pane.cab._state_port.frame
                    cache_before = cache.get(CommandScope.ENGINE, 1)
                    cache.refresh()
                    wait_until(lambda: cache.get(CommandScope.ENGINE, 1) is not cache_before and drained())
                    latest = cache.get(CommandScope.ENGINE, 1)
                    assert selected_before is pane.cab._state_port.frame
                    assert selected_before is not latest and selected_before == latest
                    print("TCP_EQUAL_RECAPTURE retained earlier equal published frame", flush=True)
                print("TCP_RESET_PUBLICATION", mode, "pane_speed", pane.cab.speed, flush=True)
                assert pane.cab._target_generation == selected_generation
                assert pane.cab.scope == "ENGINE" and pane.cab.tmccId == 1
                selected_frame = pane.cab._state_port.frame
                assert any(receipt is selected_frame and receipt is not initial_frame
                           and receipt.live is live_state and receipt.state.speed == 0
                           for receipt in publications), (
                    "Published Reset feedback must reach the selected cab")
                assert len(packets) >= 6, "The real Reset dependencies and Bell must all reach TCP"
                assert pane.cab.speed == 0 and "FORWARD" in pane.cab.direction
                assert updates == [0], (
                    "Reset's feedback burst must notify only its actual visible state change",
                    updates,
                )
                assert configurations == [], "Reset must not rebuild the engine's configuration and action models"
                print("TCP_RESET_PRESENTATION_OK", mode, flush=True)
        except BaseException:
            traceback.print_exc()
            failures.append(True)
        finally:
            unblock.set()
            if paints is not None:
                window.afterSynchronizing.disconnect(paints.synchronized)
                window.frameSwapped.disconnect(paints.swapped)
            if sender is not None:
                sender.close()
            app.quit()
    when_native_ready(app, checks,
                      window_query=lambda: native_window(app, ("deck" if mode == "deck" else "cab")),
                      on_failure=failures.append)
    return app
"""
    + DECK_RUN.replace(
        "result = run_deck(CommandScope.ENGINE, 1, [], full_screen=False)",
        'result = _run(CommandScope.ENGINE, 1, [], deck=(mode == "deck"), full_screen=False)',
    ).replace("    stop.assert_called_once_with()", '    if mode == "deck":\n        stop.assert_called_once_with()')
)


# Keep the positive full-application TCP/rendering scenarios above unchanged.
# The held-publication counterexample owns only the selected cab pipeline: it
# must not spend its 20-second transport/presentation watchdog constructing two
# unrelated complete workspace graphs.
# noinspection SpellCheckingInspection
FOCUSED_TCP_RUN = r'''
from importlib.resources import files
from types import SimpleNamespace
from pytrain_ui.qt.qml_runtime import configure_qml_memory
configure_qml_memory()
from PySide6.QtCore import QUrl
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow
from PySide6.QtQuickControls2 import QQuickStyle
from shiboken6 import delete
from pytrain_ui.qt.cab_controller import CabController
from pytrain_ui.qt.selection_controller import SelectedEngineController
from pytrain_ui.qt.state_info_controller import StateInfoController
from tests.ui.test_qt_deck import close_tcp_fixture

with patch("pytrain.comm.command_listener.CommandDispatcher.get", return_value=Mock()), \
     patch("pytrain.protocol.command_req.CommandReq.send"), \
     patch("pytrain.protocol.sequence.ramp_speed_req.RampSpeedReq.send"), \
     patch("pytrain.pdi.pdi_req.PdiReq.send"), \
     patch("pytrain_ui.qt.session.save_engine"):
    QQuickStyle.setStyle("Basic")
    app = factory([])
    owned = {"server shutdown": server.shutdown, "server close": server.server_close}
    try:
        sender = QueuedCommandSender(coalesce_throttles=True)
        owned["sender"] = sender.close
        cab = CabController(CommandScope.ENGINE, 1, remember_initial=False,
                            request_sender=sender.submit, background_refresh=True,
                            throttle_canceler=sender.cancel_throttle,
                            throttle_pending=sender.throttle_pending)
        owned["cab"] = cab.close
        bridge = QtStateChangeBridge({CommandScope.ENGINE, CommandScope.TRAIN, CommandScope.SYNC}, app)
        owned["bridge"] = bridge.close
        bridge.changesReady.connect(cab.applyStateChanges)
        selection = SelectedEngineController(cab, background_refresh=True)
        owned["selection"] = selection.close
        bridge.changesReady.connect(selection.applyTrainStateChanges)
        info = StateInfoController(background_refresh=True)
        owned["info"] = info.shutdown
        engine = QQmlApplicationEngine()
        owned["engine"] = lambda: delete(engine)
        context = engine.rootContext()
        context.setContextProperty("startFullscreen", False)
        context.setContextProperty("focusedCab", cab)
        context.setContextProperty("focusedSelection", selection)
        context.setContextProperty("focusedInfo", info)
        directory = QUrl.fromLocalFile(str(files("pytrain_ui.qt.qml"))).toString()
        qml = """import QtQuick
    import """ + '"' + directory + '"' + """ as Production
    Production.CabWindow {
        objectName: "standalonePanelWindow"
        width: 640; height: 800
        property Item operatingCab: view
        Production.CabView {
            id: view
            anchors.fill: parent
            cab: focusedCab
            selection: focusedSelection
            infoController: focusedInfo
            deckLayout: true
        }
    }
    """
        engine.loadData(qml.encode(), QUrl("file:///focused-tcp-publication.qml"))
        assert len(engine.rootObjects()) == 1
        window = engine.rootObjects()[0]
        pane = SimpleNamespace(cab=cab, workspace=window.property("operatingCab"))
        result = app.exec()
        assert result == 0
    finally:
        close_tcp_fixture(tuple(owned[name] for name in (
            "bridge", "engine", "info", "selection", "cab", "sender", "server shutdown", "server close")
            if name in owned))
print("TCP_FOCUSED_CLEANUP_COMPLETE", flush=True)
sys.exit(1 if failures else 0)
'''


def close_tcp_fixture(actions):
    """Attempt every owned close without replacing an active failure/cancel."""
    import sys

    primary = sys.exception()
    errors = []
    for action in actions:
        try:
            action()
        except BaseException as error:
            errors.append(error)
    if errors:
        if primary is None:
            primary = next((error for error in errors if not isinstance(error, Exception)), errors[0])
        for error in errors:
            if error is not primary:
                # Reporting must never replace the original body/cleanup failure.
                # noinspection PyBroadException
                try:
                    primary.add_note(f"TCP fixture cleanup: {error!r}")
                except BaseException:
                    pass
        if sys.exception() is None:
            raise primary


def focused_tcp_source():
    """Reuse the exact TCP/input/assertion body with a selected-cab host."""
    acquisition = """            window = native_window(app, ("deck" if mode == "deck" else "cab"))
            context = QQmlEngine.contextForObject(window)
            if mode == "deck":
                deck = context.contextProperty("deckController")
                deck._timer.stop()
                pane = deck.right
            else:
                pane = QtDeckPane({"cabController": context.contextProperty("cabController")})
                pane.workspace = window.property("workspace")"""
    scope = """            pane.evaluate('window.changeScope("ENGINE", false); window.engineCatalogVisible = false')"""
    query = 'window_query=lambda: native_window(app, ("deck" if mode == "deck" else "cab"))'
    for seam in (acquisition, scope, query):
        assert TCP_FEEDBACK_CHILD.count(seam) == 1, "The original TCP fixture seam changed"
    body, tail = TCP_FEEDBACK_CHILD.rsplit("\nwith patch(", 1)
    assert "result = _run(" in tail
    body = body.replace(acquisition, '            window = native_window(app, "standalone")')
    body = body.replace(scope, "")
    body = body.replace(query, 'window_query=lambda: native_window(app, "standalone")')
    return body + FOCUSED_TCP_RUN


@pytest.mark.qt_gui
@pytest.mark.parametrize("mode", ["single", "deck"])
def test_reset_feedback_and_tcp_wait_do_not_block_release_or_rebuild_controls(mode: str) -> None:
    result = run_native_program(TCP_FEEDBACK_CHILD, arguments=(mode,), timeout=20)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Binding loop detected" not in result.stderr, result.stderr
    assert "TCP_RESET_PRESENTATION_OK" in result.stdout


@pytest.mark.qt_gui
def test_tcp_receipt_cannot_acknowledge_a_held_selected_presentation():
    result = run_native_program(focused_tcp_source(), arguments=("deck", "hold-publication"), timeout=20)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "TCP_RESET_PUBLICATION deck pane_speed 7" in result.stdout
    assert "Published Reset feedback must reach the selected cab" in result.stderr
    assert "TCP_RESET_PRESENTATION_OK" not in result.stdout
    assert "TCP_FOCUSED_CLEANUP_COMPLETE" in result.stdout


@pytest.mark.qt_gui
def test_equal_snapshot_recapture_accepts_the_earlier_selected_publication():
    result = run_native_program(TCP_FEEDBACK_CHILD, arguments=("single", "duplicate-publication"), timeout=20)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "TCP_EQUAL_RECAPTURE retained earlier equal published frame" in result.stdout
    assert "TCP_RESET_PRESENTATION_OK single" in result.stdout


@pytest.mark.qt_gui
@pytest.mark.qt_performance
def test_reset_repeat_cadence_preserves_the_declared_interval():
    result = run_native_program(REPEAT_CADENCE_CHILD, timeout=30)
    print(result.stdout, end="")
    assert result.returncode == 0, result.stdout + result.stderr
    for error in ("TypeError:", "ReferenceError:", "Binding loop detected"):
        assert error not in result.stderr, result.stderr
