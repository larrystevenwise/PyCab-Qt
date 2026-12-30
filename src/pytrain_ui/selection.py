#
#  PyCab-Qt: Qt cab and layout controls for Lionel TMCC and Legacy trains.
#
#  Copyright (c) 2024-2026 Dave Swindell <pytraininfo.gmail.com>
#
#  SPDX-FileCopyrightText: 2024-2026 Dave Swindell <pytraininfo.gmail.com>
#  SPDX-License-Identifier: LGPL-3.0-only
#
"""Thread-safe polling and subscriptions for the active PyCab operating target."""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import Future
from dataclasses import dataclass
import logging
from threading import Condition

from pytrain.db.component_state import ComponentState
from pytrain.db.component_state_store import ComponentStateStore
from pytrain.protocol.constants import CommandScope

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class CabSelection:
    """Immutable scope/address pair; revision advances only when the target changes."""

    scope: CommandScope | None = None
    tmcc_id: int | None = None
    revision: int = 0

    @property
    def state(self) -> ComponentState | None:
        """Return this target's live state without creating a provisional record.

        The scope/address snapshot is immutable; the referenced state remains
        live. Missing and deleted records return None, including records loaded
        or removed after this snapshot was published.
        """
        if self.scope is None or self.tmcc_id is None:
            return None
        state = ComponentStateStore.get_state(self.scope, self.tmcc_id, create=False)
        return state if state is not None and not state.is_deleted else None


class CabSelectionMonitor:
    """Observe committed selections without constructing a GUI or a PyTrain runtime.

    Callbacks run on the publishing GUI thread, outside the monitor lock. They
    must return promptly. Subscribe more than once to register independent
    callbacks, including independent registrations of the same callable.
    """

    def __init__(self) -> None:
        self._condition = Condition()
        self._selection = CabSelection()
        self._subscribers: dict[object, Callable[[CabSelection], None]] = {}
        self._closed = False
        self._controller: tuple[Callable[[CommandScope, int], None], Callable[[Callable[[], None]], None]] | None = None
        self._requests: set[Future[CabSelection]] = set()
        self._roster_requests: set[Future[None]] = set()
        self._roster_search: Callable[[CommandScope, str], None] | None = None
        self._roster_activity: Callable[[CommandScope, str], None] | None = None

    @property
    def current(self) -> CabSelection:
        """Return the atomic polling snapshot; no GUI interaction or waiting."""
        return self.selection

    @property
    def selection(self) -> CabSelection:
        with self._condition:
            return self._selection

    @property
    def scope(self) -> CommandScope | None:
        return self.selection.scope

    @property
    def tmcc_id(self) -> int | None:
        return self.selection.tmcc_id

    @property
    def active_state(self) -> ComponentState | None:
        """Return the selected record without creating a provisional state."""
        return self._state_for(self.selection)

    @staticmethod
    def _state_for(target: CabSelection) -> ComponentState | None:
        return target.state

    @property
    def active_engine_state(self) -> ComponentState | None:
        """Return the selected engine, car, or train, matching EngineGui semantics."""
        target = self.selection
        if target.scope in {CommandScope.ENGINE, CommandScope.TRAIN}:
            return self._state_for(target)
        return None

    def bind_controller(
        self,
        select: Callable[[CommandScope, int], None],
        dispatch: Callable[[Callable[[], None]], None],
        *,
        roster_search: Callable[[CommandScope, str], None] | None = None,
        roster_activity: Callable[[CommandScope, str], None] | None = None,
    ) -> None:
        """Attach the GUI owner and its thread-safe dispatcher after construction."""
        with self._condition:
            if self._closed:
                raise RuntimeError("The cab has closed")
            if self._controller is not None:
                raise RuntimeError("The cab already has a selection controller")
            self._controller = (select, dispatch)
            self._roster_search = roster_search
            self._roster_activity = roster_activity

    def request_selection(self, scope: CommandScope | str, tmcc_id: int) -> Future[CabSelection]:
        """Queue an operating component selection from any thread and return its completion.

        Validation and unavailable-controller errors are raised immediately. The
        future completes on the GUI thread after the committed notification, or
        contains the GUI error. Closing the cab cancels requests still queued.
        Never wait for the result on the GUI thread, including in subscribers.
        """
        if isinstance(scope, str):
            try:
                scope = CommandScope[scope.strip().upper()]
            except KeyError:
                raise ValueError(f"Invalid command scope: {scope!r}") from None
        if scope not in (
            CommandScope.ENGINE,
            CommandScope.TRAIN,
            CommandScope.SWITCH,
            CommandScope.ROUTE,
            CommandScope.ACC,
        ):
            raise ValueError(f"Selection requests require ENGINE, TRAIN, SWITCH, ROUTE or ACC scope: {scope!r}")
        if type(tmcc_id) is not int or not 1 <= tmcc_id <= (
            99 if scope in (CommandScope.SWITCH, CommandScope.ROUTE, CommandScope.ACC) else 9999
        ):
            raise ValueError(f"Invalid TMCC ID: {tmcc_id!r}")
        future: Future[CabSelection] = Future()
        with self._condition:
            if self._closed:
                raise RuntimeError("The cab has closed")
            controller = self._controller
            if controller is None:
                raise RuntimeError("The cab is not ready for selection requests")
            select, dispatch = controller
            self._requests.add(future)

            def apply() -> None:
                with self._condition:
                    self._requests.discard(future)
                    if self._closed or self._controller is not controller:
                        future.cancel()
                        return
                    if not future.set_running_or_notify_cancel():
                        return
                try:
                    select(scope, tmcc_id)
                    future.set_result(self.current)
                except BaseException as exc:
                    future.set_exception(exc)
                    if not isinstance(exc, Exception):
                        raise

            try:
                dispatch(apply)
            except Exception:
                self._requests.discard(future)
                raise
        return future

    def request_roster_search(self, scope: CommandScope | str, query: str) -> Future[None]:
        """Open an engine/train roster with its search box seeded, without selecting.

        Queue from any worker thread. Completion means the GUI has displayed the
        filter, not that a component was chosen. User selection is reported by
        the existing subscription. Never wait on this future from the GUI thread.
        """
        if not isinstance(query, str) or not query.strip() or len(query) > 2000:
            raise ValueError("Roster search requires 1-2000 characters")
        if any(ord(character) < 32 for character in query):
            raise ValueError("Roster search must be a single line of plain text")
        return self._queue_roster_request(scope, query.strip(), activity=False)

    def request_roster_activity(self, scope: CommandScope | str, activity: str) -> Future[None]:
        """Open a live active/moving roster without selecting an operating target."""
        if not isinstance(activity, str) or activity not in {"active", "moving"}:
            raise ValueError("Roster activity must be active or moving")
        return self._queue_roster_request(scope, activity, activity=True)

    def _queue_roster_request(self, scope: CommandScope | str, value: str, *, activity: bool) -> Future[None]:
        if isinstance(scope, str):
            try:
                scope = CommandScope[scope.strip().upper()]
            except KeyError:
                raise ValueError(f"Invalid command scope: {scope!r}") from None
        if scope not in (CommandScope.ENGINE, CommandScope.TRAIN):
            raise ValueError("Roster search requests require ENGINE or TRAIN scope")
        future: Future[None] = Future()
        with self._condition:
            if self._closed:
                raise RuntimeError("The cab has closed")
            controller = self._controller
            search = self._roster_activity if activity else self._roster_search
            if controller is None or search is None:
                raise RuntimeError("The cab is not ready for roster search requests")
            self._roster_requests.add(future)

            def apply() -> None:
                with self._condition:
                    self._roster_requests.discard(future)
                    if self._closed or self._controller is not controller:
                        future.cancel()
                        return
                    if not future.set_running_or_notify_cancel():
                        return
                try:
                    search(scope, value)
                    future.set_result(None)
                except BaseException as exc:
                    future.set_exception(exc)
                    if not isinstance(exc, Exception):
                        raise

            try:
                controller[1](apply)
            except Exception:
                self._roster_requests.discard(future)
                raise
        return future

    def subscribe(self, callback: Callable[[CabSelection], None]) -> Callable[[], None]:
        """Observe future target changes; return an idempotent unsubscribe function."""
        if not callable(callback):
            raise TypeError("A selection subscriber must be callable")
        token = object()
        with self._condition:
            if self._closed:
                raise RuntimeError("The cab has closed")
            self._subscribers[token] = callback

        def unsubscribe() -> None:
            with self._condition:
                self._subscribers.pop(token, None)

        return unsubscribe

    def wait_for_selection_change(self, revision: int, timeout: float | None = None) -> CabSelection | None:
        """Wait for a newer snapshot; return None on timeout or after shutdown.

        A revision avoids lost wakeups if selection changes before the wait starts.
        Multiple waiters are notified together; rapid changes may be coalesced.
        """
        with self._condition:
            self._condition.wait_for(lambda: self._selection.revision > revision or self._closed, timeout)
            return self._selection if not self._closed and self._selection.revision > revision else None

    def report_selection(self, scope: str, tmcc_id: int) -> None:
        """Receive an already committed QML selection on the Qt thread."""
        selected_scope = CommandScope[scope] if scope else None
        selected_id = tmcc_id if tmcc_id > 0 else None
        with self._condition:
            if self._closed or (selected_scope, selected_id) == (self._selection.scope, self._selection.tmcc_id):
                return
            target = self._selection = CabSelection(selected_scope, selected_id, self._selection.revision + 1)
            callbacks = tuple(self._subscribers.values())
            self._condition.notify_all()
        for callback in callbacks:
            try:
                callback(target)
            except Exception:
                log.exception("Qt cab selection subscriber failed")

    def _begin_session(self) -> None:
        """Allow subscriptions for a new GUI session after the previous one closed."""
        with self._condition:
            self._closed = False

    def _finish_session(self) -> None:
        """Release callbacks and wake waiters; polling then reports no active target."""
        with self._condition:
            self._closed = True
            self._controller = None
            requests = (*self._requests, *self._roster_requests)
            self._requests.clear()
            self._roster_requests.clear()
            self._roster_search = None
            self._roster_activity = None
            self._selection = CabSelection(revision=self._selection.revision)
            self._subscribers.clear()
            self._condition.notify_all()
        for future in requests:
            future.cancel()


cab_selection = CabSelectionMonitor()
