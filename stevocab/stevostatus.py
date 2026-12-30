#!/usr/bin/env python3
"""StevoStatus Phase 1: standalone, read-only StevoCab health display."""
import signal
import subprocess
import sys
from pathlib import Path
import psutil
import re

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QTabWidget, QVBoxLayout, \
    QWidget, QHeaderView, QTableWidget, QTableWidgetItem, QPlainTextEdit, \
    QLabel, QRadioButton, QButtonGroup

from stevocab_config import read_throttle_mode, write_throttle_mode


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
            QTabWidget::pane {
                border: 1px solid #6385af;
            }
            QTabBar::tab {
                background: #102858;
                color: #f4f6f8;
                border: 2px solid #6385af;
                border-bottom: none;
                border-top-left-radius: 7px;
                border-top-right-radius: 7px;
                padding: 12px 5px;
                font-size: 16px;
                font-weight: bold;
            }

            QTabBar::tab:selected {
                background: #78bff0;
                color: #0d1f58;
                border-color: #78bff0;
            }

            QTabBar::tab:!selected {
                margin-top: 4px;
            }
            QTableWidget {
                font-size: 19px;
                color: #f4f6f8;
                background-color: #102858;
            }

            QHeaderView::section {
                font-size: 19px;
                font-weight: bold;
                color: #78bff0;
                background-color: #0d1f58;
                padding: 4px;
            }
        ''')
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)

        system_page = QWidget()
        system_layout = QVBoxLayout(system_page)
        system_layout.setContentsMargins(6, 8, 6, 8)
        system_layout.setSpacing(10)

        self.tabs.addTab(system_page, "System")

        # Processes tab
        process_page = QWidget()
        process_layout = QVBoxLayout(process_page)

        self.process_table = QTableWidget(0, 5)
        self.process_table.setHorizontalHeaderLabels(
            ["Process", "PID", "CPU%", "MB", "TH"]
        )
        self.process_table.verticalHeader().setVisible(False)
        self.process_table.verticalHeader().setDefaultSectionSize(38)
        self.process_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self.process_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )

        header = self.process_table.horizontalHeader()
        header.setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )

        for column in range(1, 5):
            header.setSectionResizeMode(
                column, QHeaderView.ResizeMode.ResizeToContents
            )

        process_layout.addWidget(self.process_table)
        self.tabs.addTab(process_page, "Processes")

        # Threads tab
        thread_page = QWidget()
        self.thread_page = thread_page
        thread_layout = QVBoxLayout(thread_page)

        self.thread_table = QTableWidget(0, 3)
        self.thread_table.setHorizontalHeaderLabels(
            ["Process", "TID", "CPU%"]
        )

        self.thread_table.verticalHeader().setVisible(False)
        self.thread_table.verticalHeader().setDefaultSectionSize(38)

        self.thread_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )

        header = self.thread_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)

        self.thread_table.setColumnWidth(0, 145)
        self.thread_table.setColumnWidth(1, 105)
        self.thread_table.setColumnWidth(2, 90)

        thread_layout.addWidget(self.thread_table)
        self.tabs.addTab(thread_page, "Threads")

        # Logs tab
        self.logs_page = QWidget()
        logs_layout = QVBoxLayout(self.logs_page)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setLineWrapMode(
            #QPlainTextEdit.LineWrapMode.WidgetWidth
            QPlainTextEdit.LineWrapMode.NoWrap
        )
        self.log_view.setStyleSheet("""
            QPlainTextEdit {
                background-color: #102858;
                color: #f4f6f8;
                font-family: monospace;
                font-size: 14px;
                border: 1px solid #6385af;
            }
        """)

        logs_layout.addWidget(self.log_view)
        self.tabs.addTab(self.logs_page, "Logs")

        # Settings tab: save mode now; PyCab reads it on its next start.
        settings_page = QWidget()
        settings_layout = QVBoxLayout(settings_page)
        settings_layout.setSpacing(16)
        heading = QLabel("Throttle Mode")
        heading.setStyleSheet("font-size: 23px; font-weight: bold; color: #78bff0;")
        settings_layout.addWidget(heading)

        self.ramp_radio = QRadioButton("RAMP")
        self.absolute_radio = QRadioButton("ABSOLUTE")
        self.mode_group = QButtonGroup(self)
        self.mode_group.addButton(self.ramp_radio)
        self.mode_group.addButton(self.absolute_radio)
        for radio in (self.ramp_radio, self.absolute_radio):
            radio.setStyleSheet("font-size: 21px; spacing: 12px;")
            settings_layout.addWidget(radio)

        mode = read_throttle_mode()
        (self.absolute_radio if mode == "absolute" else self.ramp_radio).setChecked(True)
        self.settings_message = QLabel("Select a mode to save. Restart PyCab to apply.")
        self.settings_message.setWordWrap(True)
        self.settings_message.setStyleSheet("font-size: 17px; color: #aeb5bf;")
        settings_layout.addWidget(self.settings_message)
        settings_layout.addStretch()
        self.ramp_radio.clicked.connect(lambda: self.save_throttle_mode("ramp"))
        self.absolute_radio.clicked.connect(lambda: self.save_throttle_mode("absolute"))
        self.tabs.addTab(settings_page, "Settings")
        self.system_table = QTableWidget(9, 2)
        self.system_table.setHorizontalHeaderLabels(["Metric", "Value"])

        self.system_table.verticalHeader().setVisible(False)
        self.system_table.verticalHeader().setDefaultSectionSize(38)

        self.system_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )

        self.system_table.setSelectionMode(
            QTableWidget.SelectionMode.NoSelection
        )

        header = self.system_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)

        self.system_table.setColumnWidth(0, 145)
        self.system_table.setColumnWidth(1, 205)

        self.system_metrics = [
            "CPU",
            "Core 0",
            "Core 1",
            "Core 2",
            "Core 3",
            "Temperature",
            "Memory",
            "Uptime",
            "StevoDefib",
        ]

        for row, metric in enumerate(self.system_metrics):
            self.system_table.setItem(
                row, 0, QTableWidgetItem(metric)
            )
            self.system_table.setItem(
                row, 1, QTableWidgetItem("...")
            )

        system_layout.addWidget(self.system_table)
        try:
            self.previous_cpu = cpu_times()
            self.previous_cores = core_times()
        except (IndexError, ValueError):
            self.previous_cpu = None
            self.previous_cores = {}
        self.previous_threads = {}
        self.previous_thread_time = None
        self.tick = QTimer(self)
        self.tick.timeout.connect(self.refresh)
        self.tick.start(2000)
        self.refresh()


    def save_throttle_mode(self, mode):
        try:
            write_throttle_mode(mode)
        except (OSError, ValueError) as exc:
            self.settings_message.setText(f"Save failed: {exc}")
            saved = read_throttle_mode()
            (self.absolute_radio if saved == "absolute" else self.ramp_radio).setChecked(True)
        else:
            self.settings_message.setText("Saved. Restart PyCab with the red button to apply.")

    def refresh_processes(self):
        processes = []

        for proc in psutil.process_iter(
            ["pid", "cmdline", "memory_info", "num_threads"]
        ):
            try:
                cmdline = proc.info["cmdline"] or []
                command = " ".join(cmdline).lower()

                if "stevodefib.py" in command:
                    name = "StevoDefib"
                elif "pytrain_ui.qt.haptic_output" in command:
                    name = "Haptic"
                elif "pytrain_ui.qt.pycab" in command:
                    name = "PyCab"
                elif "stevostatus" in command:
                    name = "StevoStatus"
                elif "stevohelp" in command:
                    name = "StevoHelp"
                elif "stevohud" in command:
                    name = "StevoHud"
                else:
                    continue

                memory = proc.info["memory_info"]
                rss = memory.rss / (1024 * 1024) if memory else 0

                processes.append((
                    name,
                    proc.info["pid"],
                    proc.cpu_percent(interval=None),
                    rss,
                    proc.info["num_threads"] or 0,
                ))

            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        processes.sort(key=lambda p: p[0])

        self.process_table.setRowCount(len(processes))

        for row, (name, pid, cpu, rss, threads) in enumerate(processes):
            values = [
                name,
                str(pid),
                f"{cpu:.1f}",
                f"{rss:.1f}",
                str(threads),
            ]

            for column, value in enumerate(values):
                item = QTableWidgetItem(value)

                if column > 0:
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignCenter
                    )

                self.process_table.setItem(row, column, item)


    def refresh_threads(self):
        import time

        now = time.monotonic()
        elapsed = (
            now - self.previous_thread_time
            if self.previous_thread_time is not None
            else 0
        )

        current_threads = {}
        rows = []

        for proc in psutil.process_iter(["pid", "cmdline"]):
            try:
                command = " ".join(
                    proc.info["cmdline"] or []
                ).lower()

                if "stevodefib.py" in command:
                    name = "Defib"
                elif "pytrain_ui.qt.haptic_output" in command:
                    name = "Haptic"
                elif "pytrain_ui.qt.pycab" in command:
                    name = "PyCab"
                elif "stevostatus" in command:
                    name = "Status"
                elif "stevohelp" in command:
                    name = "Help"
                else:
                    continue

                for thread in proc.threads():
                    key = (proc.pid, thread.id)
                    cpu_time = thread.user_time + thread.system_time

                    current_threads[key] = cpu_time
                    previous = self.previous_threads.get(key)

                    cpu = (
                        100 * (cpu_time - previous) / elapsed
                        if previous is not None and elapsed > 0
                        else 0
                    )

                    rows.append((name, thread.id, max(0, cpu)))

            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        self.previous_threads = current_threads
        self.previous_thread_time = now

        rows.sort(key=lambda row: row[2], reverse=True)

        self.thread_table.setRowCount(len(rows))

        for row, (name, tid, cpu) in enumerate(rows):
            values = [name, str(tid), f"{cpu:.1f}"]

            for column, value in enumerate(values):
                item = QTableWidgetItem(value)

                if column > 0:
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignCenter
                    )

                self.thread_table.setItem(row, column, item)

    def refresh_logs(self):
        try:
            result = subprocess.run(
                [
                    "journalctl",
                    "-u", "stevodefib.service",
                    "-n", "30",
                    "--no-pager",
                    "--output=cat",
                ],
                capture_output=True,
                text=True,
                timeout=1,
                check=False,
            )

            if result.returncode == 0:
                lines = []

                for line in result.stdout.splitlines():
                    line = re.sub(
                        r"^\d{4}-\d{2}-\d{2} (\d{2}:\d{2}:\d{2}),\d{3}",
                        r"\1",
                        line,
                    )
                    lines.append(line)

                self.log_view.setPlainText("\n".join(lines))
            else:
                self.log_view.setPlainText(
                    result.stderr or "Unable to read journal"
                )

        except (OSError, subprocess.TimeoutExpired):
            self.log_view.setPlainText(
                "StevoDefib journal unavailable"
            )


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
        values = {
            "CPU": usage,
            "Temperature": temperature(),
            "Memory": memory_usage(),
            "Uptime": uptime(),
            "StevoDefib": defib_status(),
        }

        for index, core in enumerate(core_usage[:4]):
            values[f"Core {index}"] = core.split(": ", 1)[-1]

        for row, metric in enumerate(self.system_metrics):
            self.system_table.item(row, 1).setText(
                values.get(metric, "N/A")
            )
        self.refresh_processes()
        if self.tabs.currentWidget() is self.thread_page:
            self.refresh_threads()
        elif self.tabs.currentWidget() is self.logs_page:
            self.refresh_logs()
        else:
            self.previous_threads = {}
            self.previous_thread_time = None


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
