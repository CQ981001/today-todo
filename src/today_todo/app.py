from __future__ import annotations

import os
import sys

from PySide6.QtCore import QCoreApplication, QSettings
from PySide6.QtWidgets import QApplication

from .database import TaskRepository, default_database_path
from .main_window import MainWindow
from .single_instance import SingleInstance
from .theme import load_theme


def _set_windows_app_id() -> None:
    if os.name != "nt":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "TodayTodo.Desktop.1"
        )
    except (AttributeError, OSError):
        pass


def main() -> int:
    _set_windows_app_id()
    QCoreApplication.setOrganizationName("TodayTodo")
    QCoreApplication.setOrganizationDomain("local.todaytodo")
    QCoreApplication.setApplicationName("今日待办")
    QCoreApplication.setApplicationVersion("1.0.0")

    application = QApplication(sys.argv)
    application.setQuitOnLastWindowClosed(False)
    settings = QSettings()
    load_theme(application, settings)

    instance = SingleInstance("TodayTodo.Desktop.SingleInstance", application)
    if not instance.acquire():
        return 0

    repository = TaskRepository(default_database_path())
    window = MainWindow(repository, settings)
    instance.activation_requested.connect(window.bring_to_front)
    application.aboutToQuit.connect(repository.close)
    window.show()
    return application.exec()


if __name__ == "__main__":
    raise SystemExit(main())
