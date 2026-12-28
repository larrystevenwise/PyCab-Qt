#!/usr/bin/env python3
"""StevoHelp: fullscreen hardware control reference."""

import signal
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication, QLabel, QWidget


class StevoHelp(QWidget):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("StevoHelp")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setStyleSheet("background-color: black;")

        image_path = Path(__file__).with_name("help.png")
        self.image = QPixmap(str(image_path))

        if self.image.isNull():
            raise FileNotFoundError(f"Cannot load {image_path}")

        self.label = QLabel(self)
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)

    def resizeEvent(self, event):
        self.label.setGeometry(self.rect())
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
    help_window = StevoHelp()
    help_window.showFullScreen()

    signal.signal(signal.SIGINT, signal.SIG_DFL)

    timer = QTimer()
    timer.timeout.connect(lambda: None)
    timer.start(200)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
