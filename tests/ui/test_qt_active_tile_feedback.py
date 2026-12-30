#
#  PyCab-Qt: Qt cab and layout controls for Lionel TMCC and Legacy trains.
#
#  Copyright (c) 2024-2026 Dave Swindell <pytraininfo.gmail.com>
#
#  SPDX-FileCopyrightText: 2024-2026 Dave Swindell <pytraininfo.gmail.com>
#  SPDX-License-Identifier: LGPL-3.0-only
#
"""Deck tiles preserve selection and require deliberate holds before dismissal."""

import pytest

from tests.ui.native_deck_support import run_native_program


# Embedded Qt/QML identifiers retain their framework spelling.
# noinspection SpellCheckingInspection
ACTIVE_TILE_CHILD = r'''
from pathlib import Path
import json
from shiboken6 import isValid
from PySide6.QtCore import QCoreApplication, QEvent, QObject, QPoint, QPointF, Qt, QTimer, QUrl, Slot
from PySide6.QtGui import QGuiApplication, QMouseEvent
from PySide6.QtQml import QQmlComponent, QQmlEngine, QQmlExpression
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest
from tests.ui.native_deck_support import wait_for_native_layout, wait_for_native_target

QQuickStyle.setStyle("Basic")
app=QGuiApplication([])
class Feedback(QObject):
    def __init__(self):
        super().__init__()
        self.calls=0
        self.before_actions=[]
    @Slot()
    def press(self):
        self.before_actions.append((window.property("selections"),window.property("dismissals")))
        self.calls+=1
feedback=Feedback()
engine=QQmlEngine()
engine.rootContext().setContextProperty("hapticFeedback",feedback)
component=QQmlComponent(engine)
component.setData(b"""
import QtQuick
import QtQuick.Controls
import "."
ApplicationWindow {
    id: window
    width: 639; height: 800; visible: true
    property int selections: 0
    property int dismissals: 0
    property bool train: false
    property bool bars: false
    property var rememberedTrains: []
    function chooseTrain(address) {
        rememberedTrains=[address].concat(rememberedTrains.filter(item=>item!==address))
        selection.activeTrains=rememberedTrains.filter(item=>item!==address).map(item=>({
            scope:"TRAIN",tmccId:item,roadName:"Train "+item,roadNumber:"0020",direction:"F",speed:0}))
        cars.rows=[{tmccId:address+100,roadName:"Car for train "+address,roadNumber:"0020",engineType:"Passenger"}]
    }
    QtObject {
        id: selection
        property var selectedEngines: []
        property var activeTrains: []
        function dismissEngine(address) { window.dismissals++; selectedEngines=[] }
        function dismissTrain(address) { window.dismissals++; selectedEngines=[]; activeTrains=[] }
    }
    QtObject {
        id: cars
        property var rows: []
        property int selectedId: 0
    }
    function reset(scope) {
        window.train=scope==="TRAIN"
        selection.selectedEngines=Array.from({length:10},(_,index)=>({scope:scope,tmccId:index+1,
            roadName:"Active target "+index,roadNumber:"0001",direction:"F",speed:0,current:false,
            smoke:"-",momentum:"-",brake:"-"}))
        selection.activeTrains=scope==="TRAIN"?selection.selectedEngines:[]
    }
    DeckTargetSidebar {
        id: sidebar
        objectName: "testedActiveTiles"
        visible: !window.bars
        x: 420; y: 10; width: 108; height: 700
        selection: selection
        links: window.train ? cars : null
        onEngineRequested: { window.selections++; selection.selectedEngines=[] }
        onTrainRequested: { window.selections++; selection.selectedEngines=[];selection.activeTrains=[] }
        onCarRequested: { window.selections++; cars.rows=[] }
    }
    TrainLinkedCarBar {
        id: trainBar
        visible: window.bars
        x: 10; y: 20; width: window.width-20; height: 120
        links: cars; selection: selection
        onTrainRequested: address => { window.selections++; window.chooseTrain(address) }
    }
    SelectedEngineBar {
        id: engineBar
        visible: window.bars
        x: 10; y: 170; width: window.width-20; height: 120
        selection: selection
    }
}
""",QUrl.fromLocalFile(str(Path("src/pytrain_ui/qt/qml/ActiveTilesProbe.qml").resolve())))
assert component.isReady(),component.errors()
window=component.create()
assert window is not None
device=QTest.createTouchDevice()
def value(source, target=None):
    target = window if target is None else target
    query=QQmlExpression(QQmlEngine.contextForObject(target),target,source)
    result=query.evaluate()
    assert not query.hasError(),query.error().toString()
    return result[0] if isinstance(result,tuple) else result
def named(name):
    pending=[window.contentItem()]
    while pending:
        item=pending.pop()
        if item.isVisible() and item.objectName()==name: return item
        pending.extend(item.childItems())
    raise AssertionError(name)
def models_current():
    if not value("sidebar.selection === selection && sidebar.links === (window.train ? cars : null)"
                 " && trainBar.selection === selection && trainBar.links === cars"
                 " && engineBar.selection === selection"):
        return False
    for source, view_name in (("sidebar.targets", "deckTargetList"),
                              ("trainBar.targetRows", "trainLinkedCarList"),
                              ("engineBar.engineRows", "activeEngineTrainList")):
        view = window.findChild(QObject, view_name)
        if (view is None or json.loads(value("JSON.stringify(" + source + ")"))
                != json.loads(value("JSON.stringify(model || [])", view))):
            return False
    return True
input_name = None
def current_scene():
    if not models_current():
        return None
    items = [window.contentItem()]
    if input_name is not None:
        try:
            items.append(named(input_name))
        except AssertionError:
            return None
    return items
def observe_scene():
    wait_for_native_layout(window, current_scene)
def admit(name):
    global input_name, input_target
    input_name = name
    observe_scene()
    input_target, _point = wait_for_native_target(window, lambda: named(name) if models_current() else None)
    return input_target
asynchronous_gesture = False
input_pointer = None
queued = []
def event(action,position,touch):
    global input_name, input_pointer, queued
    if action == "press":
        handlers = [child for child in input_target.children()
                    if child.metaObject().indexOfProperty("pressed") >= 0
                    and child.metaObject().indexOfProperty("gesturePolicy") >= 0]
        input_pointer = input_target if input_target.metaObject().indexOfProperty("pressed") >= 0 else handlers[0]
        if input_pointer is not input_target:
            assert len(handlers) == 1
        queued = []
        if not asynchronous_gesture:
            QTimer.singleShot(0, lambda selected=queued: selected.append(True))
    if asynchronous_gesture:
        if touch:
            getattr(QTest.touchEvent(window,device),action)(0,position,window).commit()
        elif action == "move":
            QTest.mouseMove(window,position)
        else:
            getattr(QTest,"mouse"+action.title())(window,Qt.LeftButton,pos=position)
    elif touch:
        sequence = QTest.touchEvent(window,device,False)
        getattr(sequence,action)(0,position,window)
        sequence.commit(False)
    else:
        kind = QEvent.Type.MouseButtonPress if action == "press" else QEvent.Type.MouseButtonRelease
        buttons = Qt.MouseButton.LeftButton if action == "press" else Qt.MouseButton.NoButton
        pointer_event = QMouseEvent(kind,QPointF(position),QPointF(window.mapToGlobal(position)),
                                   Qt.MouseButton.LeftButton,buttons,Qt.KeyboardModifier.NoModifier)
        QCoreApplication.sendEvent(window,pointer_event)
    if not asynchronous_gesture:
        assert queued == [], "A single tap must not process unrelated queued work between its edges"
    if action == "press":
        assert input_pointer.property("pressed"), "The selected current tile must receive the physical press"
    elif action == "release":
        if isValid(input_pointer):
            assert not input_pointer.property("pressed")
        input_name = None
        observe_scene()
observe_scene()
for sidebar_width in (96,108):
    value("sidebar.width="+str(sidebar_width)+";window.reset('ENGINE')")
    observe_scene()
    row=admit("deckTarget-ENGINE-1")
    item=admit("deckDismiss-ENGINE-1")
    assert 44 <= item.width() <= 45 and 44 <= item.height() <= 45
    corner=item.mapToItem(row,QPointF(0,0))
    assert corner.x() >= 0 and corner.x()+item.width() <= row.width()
    assert corner.y() >= 0 and corner.y()+item.height() <= row.height()
for touch in (False,True):
    for scope in ("ENGINE","TRAIN"):
        for dismiss in (False,True):
            value("window.reset('"+scope+"')")
            observe_scene()
            row=admit("deckTarget-"+scope+"-1")
            item=admit("deckDismiss-"+scope+"-1") if dismiss else row
            position=item.mapToScene(item.boundingRect().center()).toPoint()
            if not dismiss: position+=QPoint(0,25)
            before,selected,removed=feedback.calls,window.property("selections"),window.property("dismissals")
            event("press",position,touch)
            assert feedback.calls==before
            event("release",position,touch)
            assert feedback.calls==before+1, (scope,touch,dismiss,"one pulse for each accepted short tap")
            assert feedback.before_actions[-1] == (selected, removed), "Feedback must precede target replacement"
            assert window.property("selections")==selected+(not dismiss)
            assert window.property("dismissals")==removed, "A short tap must never dismiss an active tile"
            if dismiss:
                item=admit("deckDismiss-"+scope+"-1")
                assert 44 <= item.width() <= 45 and 44 <= item.height() <= 45
                assert 14 <= value("font.pixelSize",item) <= 16, "The X must not dominate the narrow tile"
                before=feedback.calls
                asynchronous_gesture=True
                event("press",position,touch)
                QTest.qWait(300)
                assert window.property("selections")==selected and window.property("dismissals")==removed
                progress=item.findChild(QObject,"functionHoldProgressBar")
                assert progress is not None and progress.isVisible()
                assert 0 < progress.width() < item.width(), "A pending hold must show its progress"
                QTest.qWait(550)
                assert window.property("dismissals")==removed+1, "A completed hold must dismiss exactly once"
                assert window.property("selections")==selected, "Dismissal must not select the engine or train"
                assert feedback.calls==before+1
                assert feedback.before_actions[-1] == (selected,removed)
                event("release",position,touch)
                asynchronous_gesture=False
                assert window.property("dismissals")==removed+1, "Releasing a completed hold must not repeat it"
    for scope in ("ENGINE","TRAIN"):
        for cancellation in ("edge","scroll","hidden"):
            value("window.reset('"+scope+"')")
            observe_scene()
            item=admit("deckDismiss-"+scope+"-1")
            position=item.mapToScene(item.boundingRect().center()).toPoint()
            if cancellation=="edge":
                position=item.mapToScene(QPointF(2,item.height()/2)).toPoint()
            selected,removed=window.property("selections"),window.property("dismissals")
            asynchronous_gesture=True
            event("press",position,touch)
            QTest.qWait(100)
            end=position
            if cancellation=="edge":
                # Cross the button boundary without reaching the drag threshold.
                end=position-QPoint(4,0)
                event("move",end,touch)
            elif cancellation=="scroll":
                end=position-QPoint(0,65)
                event("move",end,touch)
            else:
                value("window.bars=true")
            QTest.qWait(800)
            if cancellation=="hidden":
                value("window.bars=false")
            event("release",end,touch)
            asynchronous_gesture=False
            assert window.property("dismissals")==removed, (scope,touch,cancellation,"canceled dismissal")
            assert window.property("selections")==selected, (scope,touch,cancellation,"no fall-through selection")
            view=window.findChild(QObject,"deckTargetList")
            view.setProperty("contentY",0)
            observe_scene()
            row=admit("deckTarget-"+scope+"-1")
            position=row.mapToScene(row.boundingRect().center()).toPoint()+QPoint(0,25)
            event("press",position,touch)
            event("release",position,touch)
            assert window.property("selections")==selected+1, "A canceled hold must not block the next tile tap"
    value("window.reset('ENGINE')")
    observe_scene()
    row=admit("deckTarget-ENGINE-1")
    position=row.mapToScene(row.boundingRect().center()).toPoint()+QPoint(0,25)
    before,selected=feedback.calls,window.property("selections")
    asynchronous_gesture = True
    event("press",position,touch)
    end=position-QPoint(0,100)
    event("move",end,touch)
    event("release",end,touch)
    asynchronous_gesture = False
    assert feedback.calls==before and window.property("selections")==selected, (
        "Scrolling must not acknowledge a selection")
    value("window.reset('ENGINE');cars.rows=[{tmccId:12,roadName:'Diner',engineType:'Passenger'}];window.train=true")
    observe_scene()
    assert value("sidebar.targets.length")==1 and value("sidebar.targets[0].linkedCar")
    row=admit("deckTarget-CAR-12")
    before,selected=feedback.calls,window.property("selections")
    position=row.mapToScene(row.boundingRect().center()).toPoint()+QPoint(0,20)
    event("press",position,touch)
    event("release",position,touch)
    assert feedback.calls==before+1 and window.property("selections")==selected+1
    assert value("sidebar.targets.length")==0, "An empty train must not fall back to unrelated active engines"
# Pi and Mac share the horizontal list, with cars first and purple trains afterward.
for width in (720,800):
    window.setWidth(width)
    value("window.bars=true;window.rememberedTrains=[];window.chooseTrain(20)")
    observe_scene()
    assert value("trainBar.targetRows.length")==1
    value("window.chooseTrain(53)")
    observe_scene()
    assert value("trainBar.targetRows[0].tmccId")==153
    assert value("trainBar.targetRows[1].scope")=="TRAIN"
    train=admit("activeTile-TRAIN-20")
    assert train.property("color").name()=="#37334e"
    before=feedback.calls
    position=train.mapToScene(train.boundingRect().center()).toPoint()
    event("press",position,False)
    event("release",position,False)
    assert feedback.calls==before+1
    assert value("trainBar.targetRows[0].tmccId")==120
    assert value("trainBar.targetRows[1].tmccId")==53
    assert value("trainBar.targetRows.length")==2
    value("selection.selectedEngines=[{scope:'TRAIN',tmccId:20},"
          "{scope:'ENGINE',tmccId:99,roadName:'Engine',roadNumber:'0099',direction:'F',speed:0,"
          "smoke:'-',momentum:'-',brake:'-',current:false}]")
    observe_scene()
    assert value("engineBar.engineRows.length")==1
    assert value("engineBar.engineRows[0].scope")=="ENGINE"
window.close()
print("ACTIVE_TILES_OK")
'''


@pytest.mark.qt_gui
def test_active_tile_selection_and_guarded_dismissal_preserve_feedback_and_scope():
    result = run_native_program(ACTIVE_TILE_CHILD, timeout=45)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "ACTIVE_TILES_OK" in result.stdout
    for diagnostic in ("TypeError:", "ReferenceError:", "Binding loop detected"):
        assert diagnostic not in result.stderr, result.stderr
