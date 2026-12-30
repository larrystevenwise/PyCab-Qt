//
//  PyCab-Qt: Qt cab and layout controls for Lionel TMCC and Legacy trains.
//
//  Copyright (c) 2024-2026 Dave Swindell <pytraininfo.gmail.com>
//
//  SPDX-FileCopyrightText: 2024-2026 Dave Swindell <pytraininfo.gmail.com>
//  SPDX-License-Identifier: LGPL-3.0-only
//
import QtQuick

ScaledCabWindow {
    id: host
    width: 720
    height: 1280
    minimumWidth: 480
    minimumHeight: workspaceItem.devicePreviewActive ? 400 : 720
    title: "PyTrain — " + workspaceItem.activePanelTitle
    function searchApplicationRoster(scope, query) {
        return workspaceItem.searchApplicationRoster(scope, query)
    }
    function showApplicationRosterActivity(scope, activity) {
        return workspaceItem.showApplicationRosterActivity(scope, activity)
    }
    function selectApplicationTarget(scope, tmccId) {
        return workspaceItem.selectApplicationTarget(scope, tmccId)
    }
    readonly property var activeTarget: workspaceItem.activeTarget
    property alias activeScope: workspaceItem.activeScope
    readonly property var voice: typeof localVoiceController !== "undefined" ? localVoiceController : null
    property Item workspace: workspaceItem
    property var context_cabController: cabController
    property var context_managePyTrainController: managePyTrainController
    property var context_stateInfoController: stateInfoController
    property var context_accessoryCatalogController: accessoryCatalogController
    property var context_engineCatalogController: engineCatalogController
    property var context_trainLinkController: trainLinkController
    property var context_selectedEngineController: selectedEngineController
    property var context_switchOpsController: switchOpsController
    property var context_routeOpsController: routeOpsController
    property var context_lcsConfigController: lcsConfigController
    property var context_showCatalogAtStartup: showCatalogAtStartup
    LocalVoiceBar {
        id: voiceBar
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        voice: host.voice
    }
    CabWorkspace {
        id: workspaceItem
        anchors.fill: parent
        anchors.bottomMargin: voiceBar.visible ? voiceBar.height + 2 : 0
        cabController: host.context_cabController
        managePyTrainController: host.context_managePyTrainController
        stateInfoController: host.context_stateInfoController
        accessoryCatalogController: host.context_accessoryCatalogController
        engineCatalogController: host.context_engineCatalogController
        trainLinkController: host.context_trainLinkController
        selectedEngineController: host.context_selectedEngineController
        switchOpsController: host.context_switchOpsController
        routeOpsController: host.context_routeOpsController
        lcsConfigController: host.context_lcsConfigController
        showCatalogAtStartup: host.context_showCatalogAtStartup
        onWindowSizeRequested: (displayWidth, displayHeight) => {
            host.width = Math.ceil(displayWidth * host.interfaceScale)
            host.height = Math.ceil(displayHeight * host.interfaceScale)
        }
    }
}
