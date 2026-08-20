from __future__ import annotations

import uuid
from datetime import UTC, date, datetime

import pytest
from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import QApplication, QPushButton

from today_todo.database import TaskRepository
from today_todo.main_window import MainWindow
from today_todo.models import TaskStatus
from today_todo.single_instance import SingleInstance
from today_todo.theme import apply_theme, load_theme
from today_todo.widgets import TaskRow

LONG_TASK_TITLE = (
    "整理季度项目复盘材料，包括关键结论、风险记录、后续负责人和每个里程碑的完成时间，"
    "并在发送给团队之前逐项核对相关附件和数据来源。" * 3
)


class UnsupportedStartupManager:
    is_supported = False

    def is_enabled(self) -> bool:
        return False

    def set_enabled(self, enabled: bool) -> None:
        raise RuntimeError("unsupported")


@pytest.fixture
def widget(tmp_path, qtbot):
    repository = TaskRepository(
        tmp_path / "data.db",
        now_provider=lambda: datetime(2026, 8, 19, 9, 0, tzinfo=UTC),
    )
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    window = MainWindow(
        repository,
        settings,
        date_provider=lambda: date(2026, 8, 19),
        startup_manager=UnsupportedStartupManager(),
        enable_tray=False,
    )
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)
    yield window, repository
    window._is_quitting = True
    window.close()
    repository.close()


def _rows(window: MainWindow) -> list[TaskRow]:
    return [
        widget
        for index in range(window.task_layout.count())
        if isinstance((widget := window.task_layout.itemAt(index).widget()), TaskRow)
    ]


def test_add_complete_edit_delete_and_undo(widget, qtbot) -> None:
    window, repository = widget

    window.add_input.setText("整理项目周报")
    qtbot.keyClick(window.add_input, Qt.Key.Key_Return)
    assert [task.title for task in repository.list_tasks(date(2026, 8, 19))] == [
        "整理项目周报"
    ]
    assert window.progress_label.text() == "已完成 0/1"

    row = _rows(window)[0]
    row.checkbox.click()
    assert repository.list_tasks(date(2026, 8, 19))[0].status is TaskStatus.COMPLETED
    assert window.progress_label.text() == "已完成 1/1"

    row = _rows(window)[0]
    row.start_edit()
    row.editor.setText("完成项目周报")
    qtbot.keyClick(row.editor, Qt.Key.Key_Return)
    assert repository.list_tasks(date(2026, 8, 19))[0].title == "完成项目周报"

    row = _rows(window)[0]
    row.delete_button.click()
    assert repository.list_tasks(date(2026, 8, 19)) == []
    assert window.undo_bar.isVisible()

    undo_button = window.undo_bar.findChild(QPushButton)
    assert undo_button is not None
    undo_button.click()
    assert repository.list_tasks(date(2026, 8, 19))[0].title == "完成项目周报"


def test_long_task_can_expand_and_collapse(widget, qtbot) -> None:
    window, repository = widget
    repository.add_task(date(2026, 8, 19), "简短待办")
    repository.add_task(date(2026, 8, 19), LONG_TASK_TITLE)
    window.refresh()

    short_row, long_row = _rows(window)
    qtbot.waitUntil(lambda: long_row.detail_button.isVisible())

    assert not short_row.detail_button.isVisible()
    assert long_row.detail_button.text() == "详情"
    collapsed_height = long_row.height()

    long_row.detail_button.click()
    qtbot.waitUntil(
        lambda: (
            long_row.detail_button.text() == "收起"
            and long_row.height() > collapsed_height
        )
    )
    assert long_row.label.is_expanded()
    assert long_row.label.text() == LONG_TASK_TITLE
    expanded_height = long_row.height()

    long_row.detail_button.click()
    qtbot.waitUntil(
        lambda: (
            long_row.detail_button.text() == "详情"
            and long_row.height() == collapsed_height
        )
    )
    assert not long_row.label.is_expanded()
    assert long_row.height() < expanded_height


def test_history_is_read_only_and_shows_carried_state(tmp_path, qtbot) -> None:
    repository = TaskRepository(tmp_path / "history.db")
    yesterday = date(2026, 8, 18)
    today = date(2026, 8, 19)
    repository.add_task(yesterday, LONG_TASK_TITLE)
    finished = repository.add_task(yesterday, "发送会议纪要")
    repository.set_completed(finished.id, True)
    settings = QSettings(str(tmp_path / "history.ini"), QSettings.Format.IniFormat)
    window = MainWindow(
        repository,
        settings,
        date_provider=lambda: today,
        startup_manager=UnsupportedStartupManager(),
        enable_tray=False,
    )
    qtbot.addWidget(window)
    window.show()
    window._selected_date = yesterday
    window.refresh()

    rows = _rows(window)
    assert len(rows) == 2
    assert all(row.read_only for row in rows)
    assert all(not row.checkbox.isEnabled() for row in rows)
    assert all(not row.delete_button.isVisible() for row in rows)
    assert "已延续 1" in window.progress_label.text()
    assert not window.add_card.isVisible()

    long_row = next(row for row in rows if row.task.title == LONG_TASK_TITLE)
    qtbot.waitUntil(lambda: long_row.detail_button.isVisible())
    collapsed_height = long_row.height()
    long_row.detail_button.click()
    qtbot.waitUntil(
        lambda: (
            long_row.detail_button.text() == "收起"
            and long_row.height() > collapsed_height
        )
    )

    window._is_quitting = True
    window.close()
    repository.close()


def test_running_across_midnight_rolls_once(tmp_path, qtbot) -> None:
    current_day = [date(2026, 8, 19)]
    repository = TaskRepository(tmp_path / "midnight.db")
    repository.add_task(current_day[0], "跨日任务")
    settings = QSettings(str(tmp_path / "midnight.ini"), QSettings.Format.IniFormat)
    window = MainWindow(
        repository,
        settings,
        date_provider=lambda: current_day[0],
        startup_manager=UnsupportedStartupManager(),
        enable_tray=False,
    )
    qtbot.addWidget(window)

    current_day[0] = date(2026, 8, 20)
    window._check_for_new_day()
    window._check_for_new_day()

    assert window.selected_date == current_day[0]
    assert len(repository.list_tasks(current_day[0])) == 1
    assert repository.list_tasks(date(2026, 8, 19))[0].status is TaskStatus.CARRIED

    window._is_quitting = True
    window.close()
    repository.close()


def test_pin_preference_is_persisted(widget) -> None:
    window, _ = widget
    window.pin_button.setChecked(False)
    assert window.settings.value("window/pinned", type=bool) is False
    window.pin_button.setChecked(True)
    assert window.settings.value("window/pinned", type=bool) is True


def test_theme_button_toggles_and_persists_appearance(widget, qtbot) -> None:
    window, _ = widget
    application = QApplication.instance()
    assert application is not None

    initial_dark = bool(application.property("todayTodoDark"))
    initial_tooltip = window.theme_button.toolTip()
    initial_icon_kind = window.theme_button.icon_kind

    assert initial_tooltip
    assert window.theme_button.accessibleName() == initial_tooltip
    assert initial_icon_kind

    window.theme_button.click()
    expected_dark = not initial_dark
    qtbot.waitUntil(
        lambda: bool(application.property("todayTodoDark")) is expected_dark
    )

    assert window.settings.value("appearance/dark", type=bool) is expected_dark
    assert window.theme_button.toolTip()
    assert window.theme_button.toolTip() != initial_tooltip
    assert window.theme_button.accessibleName() == window.theme_button.toolTip()
    assert window.theme_button.icon_kind != initial_icon_kind

    window.theme_button.click()
    qtbot.waitUntil(lambda: bool(application.property("todayTodoDark")) is initial_dark)


def test_saved_theme_preference_is_restored(tmp_path, qapp) -> None:
    initial_dark = bool(qapp.property("todayTodoDark"))
    settings = QSettings(
        str(tmp_path / "theme.ini"),
        QSettings.Format.IniFormat,
    )
    settings.setValue("appearance/dark", True)
    settings.sync()

    try:
        apply_theme(qapp, False)
        assert load_theme(qapp, settings) is True
        assert bool(qapp.property("todayTodoDark")) is True
    finally:
        apply_theme(qapp, initial_dark)


def test_many_tasks_scroll_without_horizontal_overflow(widget, qtbot) -> None:
    window, repository = widget
    for index in range(30):
        repository.add_task(
            date(2026, 8, 19),
            f"第 {index + 1} 项：这是一条用于检查长文本省略和大量任务滚动的待办",
        )
    window.refresh()
    qtbot.waitUntil(lambda: window.task_scroll.verticalScrollBar().maximum() > 0)

    assert len(_rows(window)) == 30
    assert window.task_scroll.verticalScrollBar().maximum() > 0
    assert window.task_scroll.horizontalScrollBar().maximum() == 0


def test_progress_ring_matches_linear_progress(widget) -> None:
    window, repository = widget
    tasks = [
        repository.add_task(date(2026, 8, 19), f"进度任务 {index}")
        for index in range(3)
    ]
    repository.set_completed(tasks[0].id, True)
    window.refresh()

    assert window.progress_bar.maximum() == 3
    assert window.progress_bar.value() == 1
    assert window.progress_ring.maximum() == 3
    assert window.progress_ring.value() == 1


def test_second_instance_detects_existing_server(qapp) -> None:
    server_name = f"TodayTodo.Test.{uuid.uuid4()}"
    first = SingleInstance(server_name)
    second = SingleInstance(server_name)
    assert first.acquire() is True
    assert second.acquire() is False
