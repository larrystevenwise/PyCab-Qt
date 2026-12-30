#!/usr/bin/env python3
"""StevoHUD Phase 1: temporary throttle-target display via stdin."""

import os
import sys

from PySide6.QtCore import Qt, QTimer, QSocketNotifier
from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget


class StevoHUD(QWidget):
    def __init__(self, initial_target):
        super().__init__()
        self.setWindowTitle("StevoHUD")
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

        screen = QApplication.primaryScreen().geometry()
        self.setFixedSize(screen.width(), 65)
        self.setStyleSheet("""
            QWidget { background-color: #0d1f58; border: 2px solid #78bff0; }
            QLabel { color: #f4f6f8; border: none;
                     font-size: 20px; font-weight: bold; }
        """)
        layout = QVBoxLayout(self)
        self.label = QLabel()
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.label)
        self.move(screen.x(), screen.y() + screen.height() - self.height())

        self.idle_timer = QTimer(self)
        self.idle_timer.setSingleShot(True)
        self.idle_timer.timeout.connect(self.hide)

        self.pending = b""
        self.fd = sys.stdin.fileno()
        os.set_blocking(self.fd, False)
        self.notifier = QSocketNotifier(self.fd, QSocketNotifier.Type.Read, self)
        self.notifier.activated.connect(self.read_input)

        if initial_target is not None:
            self.show_target(initial_target)

    def show_target(self, value):
        try:
            target = int(value)
        except ValueError:
            return
        if not 0 <= target <= 199:
            return
        self.label.setText(f"STEVOCAB | TARGET SPEED: {target}")
        self.show()
        self.idle_timer.start(5000)

    def show_message(self, message):
        self.label.setText(message)
        self.show()
        self.idle_timer.start(2000)

    def read_input(self, *_):
        try:
            chunk = os.read(self.fd, 4096)
        except BlockingIOError:
            return
        except OSError:
            self.notifier.setEnabled(False)
            return
        if not chunk:
            self.notifier.setEnabled(False)  # EOF: let idle timer finish
            return
        self.pending += chunk
        while b"\n" in self.pending:
            line, self.pending = self.pending.split(b"\n", 1)
            command = line.decode("utf-8", errors="replace").strip()

            if command.startswith("MSG:"):
                self.show_message(command[4:])
            elif command == "HIDE":
                self.idle_timer.stop()
                self.hide()
            else:
                self.show_target(command)

        if len(self.pending) > 4096:
            self.pending = b""  # discard malformed/oversized input


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    initial = sys.argv[1] if len(sys.argv) > 1 else None
    hud = StevoHUD(initial)
    app.hud = hud
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
