from __future__ import annotations

import argparse
import os
import sys
import tempfile
from datetime import date
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication

from today_todo.database import TaskRepository
from today_todo.main_window import MainWindow
from today_todo.theme import build_stylesheet


class PreviewStartupManager:
    is_supported = False

    def is_enabled(self) -> bool:
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Render a 今日待办 visual preview.")
    parser.add_argument("output", type=Path)
    parser.add_argument("--theme", choices=("light", "dark"), default="light")
    parser.add_argument("--empty", action="store_true")
    parser.add_argument("--width", type=int, default=360)
    parser.add_argument("--height", type=int, default=520)
    arguments = parser.parse_args()

    application = QApplication.instance() or QApplication(sys.argv)
    windows_font = Path("/mnt/c/Windows/Fonts/msyh.ttc")
    if windows_font.exists():
        QFontDatabase.addApplicationFont(str(windows_font))
    dark = arguments.theme == "dark"
    application.setProperty("todayTodoDark", dark)
    application.setStyleSheet(build_stylesheet(dark))

    with tempfile.TemporaryDirectory() as temporary_directory:
        temporary = Path(temporary_directory)
        repository = TaskRepository(temporary / "preview.db")
        today = date(2026, 8, 19)
        if not arguments.empty:
            repository.add_task(today, "完成产品周报并同步给项目组")
            completed = repository.add_task(today, "确认本周迭代验收标准")
            repository.set_completed(completed.id, True)
            repository.add_task(
                today,
                "整理客户反馈中的关键问题，并在下午评审会前给出处理建议",
            )

        settings = QSettings(
            str(temporary / "preview.ini"),
            QSettings.Format.IniFormat,
        )
        window = MainWindow(
            repository,
            settings,
            date_provider=lambda: today,
            startup_manager=PreviewStartupManager(),
            enable_tray=False,
        )
        window.resize(arguments.width, arguments.height)
        window.show()
        application.processEvents()
        arguments.output.parent.mkdir(parents=True, exist_ok=True)
        saved = window.grab().save(str(arguments.output))
        window._is_quitting = True
        window.close()
        repository.close()
    return 0 if saved else 1


if __name__ == "__main__":
    raise SystemExit(main())
