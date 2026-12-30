//
//  PyCab-Qt: Qt cab and layout controls for Lionel TMCC and Legacy trains.
//
//  Copyright (c) 2024-2026 Dave Swindell <pytraininfo.gmail.com>
//
//  SPDX-FileCopyrightText: 2024-2026 Dave Swindell <pytraininfo.gmail.com>
//  SPDX-License-Identifier: LGPL-3.0-only
//
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls

ScaledCabWindow {
    id: host
    width: deckWindowWidth
    height: deckWindowHeight
    onActiveChanged: if (!active) deckController.release()
    minimumWidth: 960
    minimumHeight: host.voice && host.voice.enabled ? 668 : 640
    title: "PyTrain — " + (deckController.focusedPane === "left" ? leftWorkspace.activePanelTitle : rightWorkspace.activePanelTitle)
    function searchApplicationRoster(scope, query) {
        return (deckController.focusedPane === "left" ? leftWorkspace : rightWorkspace).searchApplicationRoster(scope, query)
    }
    function showApplicationRosterActivity(scope, activity) {
        return (deckController.focusedPane === "left" ? leftWorkspace : rightWorkspace).showApplicationRosterActivity(scope, activity)
    }
    function selectApplicationTarget(scope, tmccId) {
        const focused = deckController.focusedPane
        const panes = focused === "left" ? [leftWorkspace, rightWorkspace] : [rightWorkspace, leftWorkspace]
        let chosen = panes.find(pane => pane.activeTarget.scope === scope && pane.activeTarget.tmccId === tmccId)
        // A Train Link car can be active while its parent train is still displayed.
        if (!chosen && (scope === "ENGINE" || scope === "TRAIN")) {
            chosen = panes.find(pane => pane.activeScope === scope
                && pane.cabController.scope === scope && pane.cabController.tmccId === tmccId)
        }
        if (!chosen && (scope === "SWITCH" || scope === "ROUTE" || scope === "ACC")) {
            const workspaceScope = scope === "ACC" ? "ACCESSORY" : scope
            chosen = panes.find(pane => pane.activeScope === workspaceScope)
        }
        chosen = chosen || panes[0]
        if (!chosen.selectApplicationTarget(scope, tmccId))
            return false
        deckController.focusPane(chosen === leftWorkspace ? "left" : "right")
        return true
    }
    readonly property var activeTarget: deckController.focusedPane === "left" ? leftWorkspace.activeTarget : rightWorkspace.activeTarget
    readonly property var voice: typeof localVoiceController !== "undefined" ? localVoiceController : null
    property Item leftPane: leftWorkspace
    property Item rightPane: rightWorkspace
    RowLayout {
        anchors.fill: parent
        anchors.bottomMargin: voiceBar.visible ? voiceBar.height + 2 : 0
        spacing: 2
        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: deckController.focusedPane === "left" ? "#6bc9f1" : "#243d57"
            CabWorkspace {
                id: leftWorkspace
                objectName: "leftWorkspace"
                anchors.fill: parent
                anchors.margins: 3
                deckPane: true
                inputActive: deckController.focusedPane === "left"
                cabController: leftCabController
                managePyTrainController: leftManagePyTrainController
                stateInfoController: leftStateInfoController
                accessoryCatalogController: leftAccessoryCatalogController
                engineCatalogController: leftEngineCatalogController
                trainLinkController: leftTrainLinkController
                selectedEngineController: leftSelectedEngineController
                switchOpsController: leftSwitchOpsController
                routeOpsController: leftRouteOpsController
                lcsConfigController: leftLcsConfigController
                showCatalogAtStartup: leftShowCatalogAtStartup
            }
            TapHandler {
                gesturePolicy: TapHandler.DragThreshold
                onPressedChanged: if (pressed) deckController.focusPane("left")
            }
        }
        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: deckController.focusedPane === "right" ? "#6bc9f1" : "#243d57"
            CabWorkspace {
                id: rightWorkspace
                objectName: "rightWorkspace"
                anchors.fill: parent
                anchors.margins: 3
                deckPane: true
                inputActive: deckController.focusedPane === "right"
                cabController: rightCabController
                managePyTrainController: rightManagePyTrainController
                stateInfoController: rightStateInfoController
                accessoryCatalogController: rightAccessoryCatalogController
                engineCatalogController: rightEngineCatalogController
                trainLinkController: rightTrainLinkController
                selectedEngineController: rightSelectedEngineController
                switchOpsController: rightSwitchOpsController
                routeOpsController: rightRouteOpsController
                lcsConfigController: rightLcsConfigController
                showCatalogAtStartup: rightShowCatalogAtStartup
            }
            TapHandler {
                gesturePolicy: TapHandler.DragThreshold
                onPressedChanged: if (pressed) deckController.focusPane("right")
            }
        }
    }
    DeckControlsHelp {
        controller: deckController
        workspace: deckController.focusedPane === "left" ? leftWorkspace : rightWorkspace
    }
    LocalVoiceBar {
        id: voiceBar
        compact: true
        voice: host.voice
        talkPrompt: "Hold L4 / R4 to talk"
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
    }
}
