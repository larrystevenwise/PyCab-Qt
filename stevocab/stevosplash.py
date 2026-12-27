#!/usr/bin/env python3
"""StevoSplash: fullscreen startup image for StevoCab."""

import sys
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QSocketNotifier
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication, QLabel, QWidget
import signal


class StevoSplash(QWidget):
    def read_status(self, *_args):
        """Read one status message from stdin."""

        message = sys.stdin.readline()

        if not message:
            self.stdin_notifier.setEnabled(False)
            return

        self.status.setText(message.strip())


    def __init__(self):
        super().__init__()
        self.setStyleSheet("background-color: black;")

        self.setWindowTitle("StevoSplash")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)

        image_path = Path(__file__).with_name("splash.png")
        self.image = QPixmap(str(image_path))

        if self.image.isNull():
            raise FileNotFoundError(f"Cannot load {image_path}")

        self.label = QLabel(self)
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Startup progress message
        self.status = QLabel("Initializing PyCab...", self)
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status.setStyleSheet("""
            color: #23D145;
            background-color: rgba(0, 0, 0, 190);
            font-size: 20px;
            font-weight: bold;
            padding: 8px;
        """)

        # Watch stdin for progress messages
        self.stdin_notifier = QSocketNotifier(
            sys.stdin.fileno(),
            QSocketNotifier.Type.Read,
            self,
        )
        self.stdin_notifier.activated.connect(self.read_status)


    def resizeEvent(self, event):
        self.label.setGeometry(self.rect())
        self.status.setGeometry(
            10,
            self.height() - 115,
            self.width() - 20,
            55,
        )
        self.status.raise_()
        self.label.setPixmap(
            self.image.scaled(
                self.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        super().resizeEvent(event)


def main():
    app = QApplication(sys.argv)
    splash = StevoSplash()
    splash.showFullScreen()
    signal.signal(signal.SIGINT, signal.SIG_DFL)

    timer = QTimer()
    timer.timeout.connect(lambda: None)
    timer.start(200)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
