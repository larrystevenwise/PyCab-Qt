#
#  PyCab-Qt: Qt cab and layout controls for Lionel TMCC and Legacy trains.
#
#  Copyright (c) 2024-2026 Dave Swindell <pytraininfo.gmail.com>
#
#  SPDX-FileCopyrightText: 2024-2026 Dave Swindell <pytraininfo.gmail.com>
#  SPDX-License-Identifier: LGPL-3.0-only
#
"""Bridge committed workspace selections to the buttons-file cab handle."""

from PySide6.QtCore import QObject, Qt, Signal, Slot

from ..selection import cab_selection


class StartupSelectionObserver(QObject):
    selectionRequested = Signal(object)

    def __init__(self, window, interface=None, parent=None) -> None:
        super().__init__(parent)
        cab_selection._begin_session()
        self._window = window
        self._interface = interface
        self._selecting = False
        window.activeTargetChanged.connect(self.publish)
        self.selectionRequested.connect(self._apply_request, Qt.ConnectionType.QueuedConnection)
        cab_selection.bind_controller(
            self._select,
            self.selectionRequested.emit,
            roster_search=self._search_roster,
            roster_activity=self._filter_roster,
        )
        if interface is not None and interface is not cab_selection:
            interface.bind_controller(
                self._select,
                self.selectionRequested.emit,
                roster_search=self._search_roster,
                roster_activity=self._filter_roster,
            )

    @property
    def selecting(self) -> bool:
        """Whether the host is committing one application selection on Qt's thread."""
        return self._selecting

    @Slot(object)
    def _apply_request(self, action) -> None:
        action()

    def _select(self, scope, tmcc_id) -> None:
        select = getattr(self._window, "selectApplicationTarget", None)
        self._selecting = True
        try:
            if select is None or not select(scope.name, tmcc_id):
                raise RuntimeError("The target is unavailable or the current panel has unsaved changes")
        finally:
            self._selecting = False
            self.publish()
        if (cab_selection.scope, cab_selection.tmcc_id) != (scope, tmcc_id):
            raise RuntimeError("The cab could not select the requested target")

    def _search_roster(self, scope, query) -> None:
        search = getattr(self._window, "searchApplicationRoster", None)
        if search is None or not search(scope.name, query):
            raise RuntimeError("The roster is unavailable or the current panel has unsaved changes")

    def _filter_roster(self, scope, activity) -> None:
        show = getattr(self._window, "showApplicationRosterActivity", None)
        if show is None or not show(scope.name, activity):
            raise RuntimeError("The roster is unavailable or the current panel has unsaved changes")

    @Slot()
    def publish(self) -> None:
        if self._selecting:
            return
        target = self._window.property("activeTarget")
        if hasattr(target, "toVariant"):
            target = target.toVariant()
        cab_selection.report_selection(target["scope"], target["tmccId"])
        if self._interface is not None and self._interface is not cab_selection:
            self._interface.report_selection(target["scope"], target["tmccId"])

    def close(self) -> None:
        try:
            self._window.activeTargetChanged.disconnect(self.publish)
        finally:
            cab_selection._finish_session()
            if self._interface is not None and self._interface is not cab_selection:
                self._interface._finish_session()
