#!/usr/bin/env python3
"""StevoStatus Phase 1: standalone, read-only StevoCab health display."""
import signal
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget


def read_text(path):
    try:
        return Path(path).read_text()
    except (OSError, ValueError):
        return ""


def cpu_times():
    line = read_text('/proc/stat').splitlines()[0].split()
    values = [int(x) for x in line[1:9]]
    return sum(values), values[3] + values[4]


def core_times():
    cores = {}

    for line in read_text("/proc/stat").splitlines():
        fields = line.split()
        name = fields[0]

        if name.startswith("cpu") and name[3:].isdigit():
            values = [int(x) for x in fields[1:9]]
            cores[name] = (sum(values), values[3] + values[4])

    return cores


def memory_usage():
    entries = {}
    for line in read_text('/proc/meminfo').splitlines():
        key, _, value = line.partition(':')
        try:
            entries[key] = int(value.strip().split()[0])
        except (ValueError, IndexError):
            pass
    total = entries.get('MemTotal', 0)
    available = entries.get('MemAvailable', 0)
    return f'{100 * (total - available) / total:.0f}%' if total else 'N/A'


def temperature():
    raw = read_text('/sys/class/thermal/thermal_zone0/temp').strip()
    try:
        celsius = int(raw) / 1000
        fahrenheit = celsius * 9 / 5 + 32
        return f'{celsius:.1f} C / {fahrenheit:.1f} F'
    except ValueError:
        return 'N/A'


def uptime():
    try:
        seconds = int(float(read_text('/proc/uptime').split()[0]))
        days, rem = divmod(seconds, 86400)
        hours, rem = divmod(rem, 3600)
        minutes = rem // 60
        return f'{days}d {hours}h {minutes}m' if days else f'{hours}h {minutes}m'
    except (ValueError, IndexError):
        return 'N/A'


def defib_status():
    try:
        result = subprocess.run(
            ['systemctl', 'is-active', 'stevodefib.service'],
            capture_output=True, text=True, timeout=1, check=False,
        )
        return result.stdout.strip() or 'unknown'
    except (OSError, subprocess.TimeoutExpired):
        return 'unknown'


class StevoStatus(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('StevoStatus')
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setStyleSheet('''
            QWidget { background-color: #0d1f58; color: #f4f6f8; }
            QLabel#title { color: #78bff0; font-size: 27px; font-weight: bold; }
            QLabel#subtitle { color: #aeb5bf; font-size: 13px; }
            QLabel#reading { background-color: #102858; border: 1px solid #6385af;
                             border-radius: 9px; padding: 11px; font-size: 19px; }
        ''')
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 24, 14, 24)
        layout.setSpacing(12)
        title = QLabel('STEVOSTATUS')
        title.setObjectName('title')
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        subtitle = QLabel('StevoCab 1.0  |  System Health')
        subtitle.setObjectName('subtitle')
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(subtitle)
        self.readings = {}

        for key in ('CPU', 'Temperature', 'Memory', 'Uptime', 'StevoDefib'):
            label = QLabel(f'{key}: ...')
            label.setObjectName('reading')
            layout.addWidget(label)
            self.readings[key] = label

            if key == 'CPU':
                self.cores_label = QLabel("CPU cores: initializing...")
                self.cores_label.setObjectName("reading")
                layout.addWidget(self.cores_label)

        layout.addStretch()
        footer = QLabel('Read-only diagnostics  |  Phase 1')
        footer.setObjectName('subtitle')
        footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(footer)
        try:
            self.previous_cpu = cpu_times()
            self.previous_cores = core_times()
        except (IndexError, ValueError):
            self.previous_cpu = None
            self.previous_cores = {}
        self.tick = QTimer(self)
        self.tick.timeout.connect(self.refresh)
        self.tick.start(2000)
        self.refresh()

    def refresh(self):
        try:
            current = cpu_times()
            if self.previous_cpu:
                delta_total = current[0] - self.previous_cpu[0]
                delta_idle = current[1] - self.previous_cpu[1]
                usage = f'{100 * (1 - delta_idle / delta_total):.0f}%' if delta_total > 0 else 'N/A'
            else:
                usage = 'N/A'
            self.previous_cpu = current
        except (IndexError, ValueError, ZeroDivisionError):
            usage = 'N/A'
        current_cores = core_times()
        core_usage = []

        for name, (total, idle) in sorted(current_cores.items()):
            previous = self.previous_cores.get(name)

            if previous:
                delta_total = total - previous[0]
                delta_idle = idle - previous[1]

                core_percent = (
                    100 * (1 - delta_idle / delta_total)
                    if delta_total > 0 else 0
                )
                core_usage.append(f"{name}: {core_percent:.0f}%")
            else:
                core_usage.append(f"{name}: N/A")

        self.previous_cores = current_cores

        self.cores_label.setText(
            "    ".join(core_usage[:2])
            + "\n"
            + "    ".join(core_usage[2:])
        )
        values = {
            'CPU': usage,
            'Temperature': temperature(),
            'Memory': memory_usage(),
            'Uptime': uptime(),
            'StevoDefib': defib_status(),
        }
        for key, value in values.items():
            self.readings[key].setText(f'{key}:  {value}')


def main():
    app = QApplication(sys.argv)
    window = StevoStatus()
    window.showFullScreen()
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    timer = QTimer()
    timer.timeout.connect(lambda: None)
    timer.start(200)
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
