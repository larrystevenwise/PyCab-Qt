#!/usr/bin/env python3
"""StevoHelp 2.0: data-driven hardware control reference."""

import signal
import sys

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)


CONTROLS = [
    {
        "name": "THROTTLE (Center Knob)",
        "actions": [
            ("Rotate", "Set speed"),
            ("Press", "Change direction"),
        ],
    },
    {
        "name": "LEFT THUMBSTICK",
        "actions": [
            ("Up", "Boost (momentary)"),
            ("Down", "Brake (momentary)"),
            ("Left", "Toggle Help on/off"),
            ("Right", "Toggle Status on/off"),
        ],
    },
    {
        "name": "RIGHT THUMBSTICK",
        "actions": [
            ("Up", "Bell ding, on/off (hold 1 sec)"),
            ("Down", "Whistle (momentary)"),
            ("Left", "Rear coupler"),
            ("Right", "Front coupler"),
        ],
    },
    {
        "name": "GREEN BUTTON (PWR)",
        "actions": [
            ("Press", "Power on (boot Linux)"),
        ],
    },
    {
        "name": "RED BUTTON (HALT)",
        "actions": [
            ("Hold 3 seconds", "Recover (restart PyCab)"),
        ],
    },
    {
        "name": "THUMBSTICK BUTTONS",
        "actions": [
            ("Both (hold)", "Linux shutdown"),
        ],
    },
]


class HelpContent(QWidget):
    """Reusable widget containing the generated help text."""

    def __init__(self):
        super().__init__()

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        for control in CONTROLS:
            heading = QLabel(control["name"])
            heading.setStyleSheet(
                "color: #FFE600; font-size: 19px; font-weight: bold;"
            )
            layout.addWidget(heading)

            for action, description in control["actions"]:
                label = QLabel(f"• {action} – {description}")
                label.setWordWrap(True)
                label.setStyleSheet(
                    "color: white; font-size: 17px;"
                )
                layout.addWidget(label)

            separator = QFrame()
            separator.setFrameShape(QFrame.Shape.HLine)
            separator.setStyleSheet("color: #00CCFF;")
            layout.addWidget(separator)

        layout.addStretch()


class StevoHelp2(QWidget):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("StevoHelp 2.0")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setStyleSheet("background-color: #0d1f58;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)

        title = QLabel("CONTROL REFERENCE")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(
            "color: #80EFFF; font-size: 23px; font-weight: bold;"
        )
        layout.addWidget(title)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(HelpContent())
        layout.addWidget(scroll)


def main():
    app = QApplication(sys.argv)
    window = StevoHelp2()
    window.showFullScreen()

    signal.signal(signal.SIGINT, signal.SIG_DFL)

    timer = QTimer()
    timer.timeout.connect(lambda: None)
    timer.start(200)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
