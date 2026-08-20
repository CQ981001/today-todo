from __future__ import annotations

import sqlite3
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path

from PySide6.QtCore import QByteArray, QSettings, Qt, QTimer
from PySide6.QtGui import (
    QAction,
    QCloseEvent,
    QColor,
    QCursor,
    QGuiApplication,
    QHideEvent,
    QIcon,
    QMouseEvent,
    QMoveEvent,
    QResizeEvent,
    QShowEvent,
)
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from .database import TaskRepository
from .models import Task
from .startup import StartupManager
from .theme import THEME_SETTING_KEY, apply_theme
from .widgets import (
    ArtRootFrame,
    EmptyState,
    FocusLineEdit,
    HeroCard,
    LineIconButton,
    LiquidGlassCard,
    MoveHandle,
    ProgressRing,
    TaskRow,
)

WEEKDAYS = "一二三四五六日"


class MainWindow(QMainWindow):
    def __init__(
        self,
        repository: TaskRepository,
        settings: QSettings,
        *,
        date_provider: Callable[[], date] | None = None,
        startup_manager: StartupManager | None = None,
        enable_tray: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repository = repository
        self.settings = settings
        self.date_provider = date_provider or date.today
        self.startup_manager = startup_manager or StartupManager()
        self._today = self.date_provider()
        self._selected_date = self._today
        self._deleted_task: Task | None = None
        self._is_quitting = False
        self._restored_geometry = False
        self._resize_margin = 9

        self.repository.rollover_to(self._today)

        self.setObjectName("windowSurface")
        self.setWindowTitle("今日待办")
        self.setMinimumSize(320, 360)
        self.resize(360, 520)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        self._pinned = self.settings.value("window/pinned", True, type=bool)
        flags = Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
        if self._pinned:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)

        self._save_geometry_timer = QTimer(self)
        self._save_geometry_timer.setSingleShot(True)
        self._save_geometry_timer.setInterval(250)
        self._save_geometry_timer.timeout.connect(self._save_geometry)

        self._undo_timer = QTimer(self)
        self._undo_timer.setSingleShot(True)
        self._undo_timer.setInterval(5000)
        self._undo_timer.timeout.connect(self._expire_undo)

        self._day_timer = QTimer(self)
        self._day_timer.setInterval(30_000)
        self._day_timer.timeout.connect(self._check_for_new_day)
        self._day_timer.start()

        self._build_interface()
        self._restore_geometry()
        self._setup_tray(enable_tray)
        self.refresh()
        self.add_input.setFocus(Qt.FocusReason.ActiveWindowFocusReason)

    @property
    def selected_date(self) -> date:
        return self._selected_date

    def _build_interface(self) -> None:
        surface = QWidget(self)
        surface.setObjectName("windowSurface")
        self.setCentralWidget(surface)
        surface_layout = QVBoxLayout(surface)
        surface_layout.setContentsMargins(10, 10, 10, 10)

        self.root_card = ArtRootFrame(surface)
        self.root_card.setObjectName("rootCard")
        surface_layout.addWidget(self.root_card)

        shadow = QGraphicsDropShadowEffect(self.root_card)
        shadow.setBlurRadius(22)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(16, 19, 36, 68))
        self.root_card.setGraphicsEffect(shadow)

        root_layout = QVBoxLayout(self.root_card)
        root_layout.setContentsMargins(14, 13, 14, 14)
        root_layout.setSpacing(9)

        self.hero_card = HeroCard(self.root_card)
        self.hero_card.setObjectName("heroCard")
        self.hero_card.setFixedHeight(156)
        hero_layout = QVBoxLayout(self.hero_card)
        hero_layout.setContentsMargins(14, 10, 14, 12)
        hero_layout.setSpacing(4)

        title_bar = MoveHandle(self.hero_card)
        title_layout = QHBoxLayout(title_bar)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(4)
        brand_dot = QLabel(title_bar)
        brand_dot.setObjectName("brandDot")
        brand_dot.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        title_layout.addWidget(brand_dot)
        title_layout.addSpacing(4)
        title = QLabel("今日待办", title_bar)
        title.setObjectName("appTitle")
        title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        title_layout.addWidget(title)
        title_layout.addStretch(1)

        self.theme_button = LineIconButton("moon", title_bar)
        self.theme_button.setObjectName("windowButton")
        self.theme_button.setFixedSize(28, 28)
        self.theme_button.clicked.connect(self._toggle_theme)
        self._sync_theme_button()
        title_layout.addWidget(self.theme_button)

        self.pin_button = LineIconButton("pin", title_bar)
        self.pin_button.setObjectName("windowButton")
        self.pin_button.setCheckable(True)
        self.pin_button.setChecked(self._pinned)
        self.pin_button.setFixedSize(28, 28)
        self.pin_button.setToolTip("取消置顶" if self._pinned else "置顶")
        self.pin_button.setAccessibleName(self.pin_button.toolTip())
        self.pin_button.toggled.connect(self._set_pinned)
        title_layout.addWidget(self.pin_button)

        close_button = LineIconButton("close", title_bar)
        close_button.setObjectName("closeButton")
        close_button.setFixedSize(28, 28)
        close_button.setToolTip("隐藏到系统托盘")
        close_button.setAccessibleName("隐藏到系统托盘")
        close_button.clicked.connect(self.close)
        title_layout.addWidget(close_button)
        hero_layout.addWidget(title_bar)

        date_row = QHBoxLayout()
        date_row.setContentsMargins(0, 0, 0, 0)
        date_row.setSpacing(7)
        self.day_number_label = QLabel(self.hero_card)
        self.day_number_label.setObjectName("dayNumber")
        self.day_number_label.setFixedWidth(45)
        self.day_number_label.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        date_row.addWidget(self.day_number_label)

        date_meta = QVBoxLayout()
        date_meta.setContentsMargins(0, 1, 0, 1)
        date_meta.setSpacing(0)
        self.hero_context_label = QLabel(self.hero_card)
        self.hero_context_label.setObjectName("heroContext")
        date_meta.addWidget(self.hero_context_label)

        self.date_button = QPushButton(self.hero_card)
        self.date_button.setObjectName("dateButton")
        self.date_button.setToolTip("历史记录中点击可返回今天")
        self.date_button.clicked.connect(self._return_to_today)
        date_meta.addWidget(self.date_button)

        date_meta_bottom = QHBoxLayout()
        date_meta_bottom.setContentsMargins(0, 0, 0, 0)
        date_meta_bottom.setSpacing(2)
        self.year_week_label = QLabel(self.hero_card)
        self.year_week_label.setObjectName("yearWeekLabel")
        date_meta_bottom.addWidget(self.year_week_label)
        date_meta_bottom.addStretch(1)

        self.previous_button = LineIconButton("previous", self.hero_card)
        self.previous_button.setObjectName("navButton")
        self.previous_button.setFixedSize(24, 24)
        self.previous_button.setToolTip("前一天")
        self.previous_button.setAccessibleName("查看前一天")
        self.previous_button.clicked.connect(self._show_previous_day)
        date_meta_bottom.addWidget(self.previous_button)

        self.next_button = LineIconButton("next", self.hero_card)
        self.next_button.setObjectName("navButton")
        self.next_button.setFixedSize(24, 24)
        self.next_button.setToolTip("后一天")
        self.next_button.setAccessibleName("查看后一天")
        self.next_button.clicked.connect(self._show_next_day)
        date_meta_bottom.addWidget(self.next_button)
        date_meta.addLayout(date_meta_bottom)
        date_row.addLayout(date_meta, 1)

        self.progress_ring = ProgressRing(self.hero_card)
        self.progress_ring.setFixedSize(60, 60)
        self.progress_ring.setAccessibleName("环形任务完成进度")
        date_row.addWidget(self.progress_ring, 0, Qt.AlignmentFlag.AlignVCenter)
        hero_layout.addLayout(date_row)

        self.progress_label = QLabel(self.hero_card)
        self.progress_label.setObjectName("progressLabel")
        hero_layout.addWidget(self.progress_label)

        self.progress_bar = QProgressBar(self.hero_card)
        self.progress_bar.setObjectName("heroProgress")
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setAccessibleName("任务完成进度")
        hero_layout.addWidget(self.progress_bar)
        root_layout.addWidget(self.hero_card)

        self.add_card = LiquidGlassCard(self.root_card)
        self.add_card.setObjectName("addCard")
        self.add_card.setProperty("focused", False)
        self.add_card.setFixedHeight(50)
        add_layout = QHBoxLayout(self.add_card)
        add_layout.setContentsMargins(12, 7, 7, 7)
        add_layout.setSpacing(6)
        self.add_input = FocusLineEdit(self.add_card)
        self.add_input.setObjectName("addInput")
        self.add_input.setPlaceholderText("写下今天最值得完成的一件事…")
        self.add_input.setAccessibleName("新增待办")
        self.add_input.setMaxLength(500)
        self.add_input.returnPressed.connect(self._add_task)
        self.add_input.focus_changed.connect(self._set_add_card_focus)
        add_layout.addWidget(self.add_input, 1)
        self.add_button = LineIconButton("add", self.add_card)
        self.add_button.setObjectName("addButton")
        self.add_button.setToolTip("添加待办")
        self.add_button.setAccessibleName("添加待办")
        self.add_button.clicked.connect(self._add_task)
        add_layout.addWidget(self.add_button)
        root_layout.addWidget(self.add_card)

        section_row = QHBoxLayout()
        section_row.setContentsMargins(2, 1, 3, 0)
        self.section_title = QLabel("今日清单", self.root_card)
        self.section_title.setObjectName("sectionTitle")
        section_row.addWidget(self.section_title)
        section_row.addStretch(1)
        self.section_count = QLabel(self.root_card)
        self.section_count.setObjectName("sectionCount")
        section_row.addWidget(self.section_count)
        root_layout.addLayout(section_row)

        self.task_scroll = QScrollArea(self.root_card)
        self.task_scroll.setObjectName("taskScroll")
        self.task_scroll.setWidgetResizable(True)
        self.task_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.task_container = QWidget(self.task_scroll)
        self.task_layout = QVBoxLayout(self.task_container)
        self.task_layout.setContentsMargins(0, 1, 2, 1)
        self.task_layout.setSpacing(8)
        self.task_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.task_scroll.setWidget(self.task_container)
        root_layout.addWidget(self.task_scroll, 1)

        self.undo_bar = QFrame(self.root_card)
        self.undo_bar.setObjectName("undoBar")
        undo_layout = QHBoxLayout(self.undo_bar)
        undo_layout.setContentsMargins(11, 6, 7, 6)
        self.undo_label = QLabel(self.undo_bar)
        undo_layout.addWidget(self.undo_label, 1)
        undo_button = QPushButton("撤销", self.undo_bar)
        undo_button.setAccessibleName("撤销删除")
        undo_button.clicked.connect(self._undo_delete)
        undo_layout.addWidget(undo_button)
        self.undo_bar.hide()
        root_layout.addWidget(self.undo_bar)

    def _setup_tray(self, enabled: bool) -> None:
        icon_path = Path(__file__).resolve().parent / "assets" / "app_icon.svg"
        icon = QIcon(str(icon_path))
        self.setWindowIcon(icon)
        application = QApplication.instance()
        if application is not None:
            application.setWindowIcon(icon)

        self._tray_available = bool(enabled and QSystemTrayIcon.isSystemTrayAvailable())
        self.tray_icon: QSystemTrayIcon | None = None
        self.tray_show_action: QAction | None = None
        if not self._tray_available:
            return

        self.tray_icon = QSystemTrayIcon(icon, self)
        self.tray_icon.setToolTip("今日待办")
        menu = QMenu()
        self.tray_menu = menu
        self.tray_show_action = menu.addAction("显示今日待办")
        self.tray_show_action.triggered.connect(self._toggle_visible)
        menu.addSeparator()

        self.startup_action = menu.addAction("开机启动")
        self.startup_action.setCheckable(True)
        self.startup_action.setEnabled(self.startup_manager.is_supported)
        self.startup_action.setChecked(self.startup_manager.is_enabled())
        self.startup_action.toggled.connect(self._set_startup_enabled)

        pin_action = menu.addAction("窗口置顶")
        pin_action.setCheckable(True)
        pin_action.setChecked(self._pinned)
        pin_action.toggled.connect(self.pin_button.setChecked)
        self.pin_button.toggled.connect(pin_action.setChecked)

        menu.addSeparator()
        quit_action = menu.addAction("退出")
        quit_action.triggered.connect(self.request_quit)
        self.tray_icon.setContextMenu(menu)
        self.tray_icon.activated.connect(self._tray_activated)
        self.tray_icon.show()

    def refresh(self) -> None:
        history = self._selected_date != self._today
        self.add_card.setVisible(not history)
        self.next_button.setEnabled(self._selected_date < self._today)
        weekday = WEEKDAYS[self._selected_date.weekday()]
        self.hero_context_label.setText("HISTORY / 历史" if history else "TODAY / 今日")
        self.day_number_label.setText(f"{self._selected_date.day:02}")
        self.date_button.setText(f"{self._selected_date.month}月")
        self.year_week_label.setText(f"星期{weekday} · {self._selected_date.year}")
        self.date_button.setAccessibleName(
            f"当前日期：{self._format_date(self._selected_date)}"
            + ("，点击返回今天" if history else "")
        )

        while self.task_layout.count():
            item = self.task_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        tasks = self.repository.list_tasks(self._selected_date)
        self.section_title.setText("历史清单" if history else "今日清单")
        self.section_count.setText(f"{len(tasks):02} ITEMS")
        if not tasks:
            empty_state = EmptyState(self.task_container)
            empty_state.set_history_mode(history)
            self.task_layout.addWidget(empty_state, 1)
        else:
            for index, task in enumerate(tasks, start=1):
                row = TaskRow(
                    task,
                    read_only=history,
                    index=index,
                    parent=self.task_container,
                )
                row.completion_changed.connect(self._set_task_completed)
                row.title_changed.connect(self._update_task_title)
                row.delete_requested.connect(self._delete_task)
                self.task_layout.addWidget(row)

        self._refresh_progress()

    def _refresh_progress(self) -> None:
        stats = self.repository.stats_for_date(self._selected_date)
        pending = stats.active_total - stats.completed
        if self._selected_date == self._today:
            if stats.active_total:
                self.progress_label.setText(
                    f"已完成 {stats.completed}/{stats.active_total}"
                )
            else:
                self.progress_label.setText("今天还没有待办")
        else:
            total_records = stats.active_total + stats.carried
            if total_records:
                pieces = [f"已完成 {stats.completed}", f"未完成 {pending}"]
                if stats.carried:
                    pieces.append(f"已延续 {stats.carried}")
                self.progress_label.setText(" · ".join(pieces))
            else:
                self.progress_label.setText("这一天没有记录")

        self.progress_bar.setRange(0, max(1, stats.active_total))
        self.progress_bar.setValue(stats.completed)
        self.progress_bar.setAccessibleDescription(self.progress_label.text())
        self.progress_ring.setRange(0, max(1, stats.active_total))
        self.progress_ring.setValue(stats.completed)
        self.progress_ring.setAccessibleDescription(self.progress_label.text())

    def _set_add_card_focus(self, focused: bool) -> None:
        self.add_card.setProperty("focused", focused)
        style = self.add_card.style()
        style.unpolish(self.add_card)
        style.polish(self.add_card)
        self.add_card.update()

    def _add_task(self) -> None:
        title = self.add_input.text()
        try:
            self.repository.add_task(self._today, title)
        except ValueError as error:
            self._show_error(str(error))
            return
        self.add_input.clear()
        self.refresh()
        self.add_input.setFocus(Qt.FocusReason.OtherFocusReason)

    def _set_task_completed(self, task_id: str, completed: bool) -> None:
        try:
            self.repository.set_completed(task_id, completed)
        except (KeyError, ValueError) as error:
            self._show_error(str(error))
        self.refresh()

    def _update_task_title(self, task_id: str, title: str) -> None:
        try:
            self.repository.update_title(task_id, title)
        except (KeyError, ValueError) as error:
            self._show_error(str(error))
        self.refresh()

    def _delete_task(self, task_id: str) -> None:
        try:
            self._deleted_task = self.repository.delete_task(task_id)
        except KeyError:
            return
        display_title = self._deleted_task.title
        if len(display_title) > 20:
            display_title = display_title[:19] + "…"
        self.undo_label.setText(f"已删除“{display_title}”")
        self.undo_bar.show()
        self._undo_timer.start()
        self.refresh()

    def _undo_delete(self) -> None:
        if self._deleted_task is None:
            return
        try:
            self.repository.restore_task(self._deleted_task)
        except (KeyError, sqlite3.DatabaseError) as error:
            self._show_error(f"无法撤销删除：{error}")
        self._deleted_task = None
        self._undo_timer.stop()
        self.undo_bar.hide()
        self.refresh()

    def _expire_undo(self) -> None:
        self._deleted_task = None
        self.undo_bar.hide()

    def _show_previous_day(self) -> None:
        self._selected_date -= timedelta(days=1)
        self.refresh()

    def _show_next_day(self) -> None:
        self._selected_date = min(
            self._today,
            self._selected_date + timedelta(days=1),
        )
        self.refresh()

    def _return_to_today(self) -> None:
        if self._selected_date != self._today:
            self._selected_date = self._today
            self.refresh()

    def _check_for_new_day(self) -> None:
        new_today = self.date_provider()
        if new_today == self._today:
            return
        previously_viewing_today = self._selected_date == self._today
        self.repository.rollover_to(new_today)
        self._today = new_today
        if previously_viewing_today:
            self._selected_date = new_today
        self.refresh()

    def _toggle_theme(self) -> None:
        application = QApplication.instance()
        if application is None:
            return
        dark = not bool(application.property("todayTodoDark"))
        self.settings.setValue(THEME_SETTING_KEY, dark)
        self.settings.sync()
        apply_theme(application, dark)
        self._sync_theme_button()

    def _sync_theme_button(self) -> None:
        application = QApplication.instance()
        dark = bool(application and application.property("todayTodoDark"))
        self.theme_button.icon_kind = "sun" if dark else "moon"
        tooltip = "切换到浅色模式" if dark else "切换到深色模式"
        self.theme_button.setToolTip(tooltip)
        self.theme_button.setAccessibleName(tooltip)
        self.theme_button.update()

    def _set_pinned(self, pinned: bool) -> None:
        if pinned == self._pinned:
            return
        geometry = self.geometry()
        was_visible = self.isVisible()
        self._pinned = pinned
        self.settings.setValue("window/pinned", pinned)
        self.pin_button.setToolTip("取消置顶" if pinned else "置顶")
        self.pin_button.setAccessibleName(self.pin_button.toolTip())
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, pinned)
        self.setGeometry(geometry)
        if was_visible:
            self.show()
            self.raise_()

    def _set_startup_enabled(self, enabled: bool) -> None:
        try:
            self.startup_manager.set_enabled(enabled)
        except (OSError, RuntimeError) as error:
            if hasattr(self, "startup_action"):
                self.startup_action.blockSignals(True)
                self.startup_action.setChecked(not enabled)
                self.startup_action.blockSignals(False)
            self._show_error(f"无法修改开机启动：{error}")

    def _tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self._toggle_visible()

    def _toggle_visible(self) -> None:
        if self.isVisible() and not self.isMinimized():
            self.hide()
        else:
            self.bring_to_front()

    def bring_to_front(self) -> None:
        self._selected_date = self._today
        self.refresh()
        if self.isMinimized():
            self.showNormal()
        else:
            self.show()
        self.raise_()
        self.activateWindow()

    def request_quit(self) -> None:
        self._is_quitting = True
        self._save_geometry()
        if self.tray_icon is not None:
            self.tray_icon.hide()
        self.close()
        QApplication.instance().quit()

    def closeEvent(self, event: QCloseEvent) -> None:
        self._save_geometry()
        if self._is_quitting:
            event.accept()
            return
        if self._tray_available:
            event.ignore()
            self.hide()
        else:
            self.showMinimized()
            event.ignore()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        QTimer.singleShot(0, self._ensure_visible_geometry)
        if self.tray_show_action is not None:
            self.tray_show_action.setText("隐藏今日待办")

    def hideEvent(self, event: QHideEvent) -> None:
        self._save_geometry()
        super().hideEvent(event)
        if self.tray_show_action is not None:
            self.tray_show_action.setText("显示今日待办")

    def moveEvent(self, event: QMoveEvent) -> None:
        super().moveEvent(event)
        if self._restored_geometry:
            self._save_geometry_timer.start()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if self._restored_geometry:
            self._save_geometry_timer.start()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() is Qt.MouseButton.LeftButton:
            edges = self._edges_at(event.position().toPoint())
            handle = self.windowHandle()
            if edges and handle is not None and handle.startSystemResize(edges):
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if not event.buttons():
            self._update_resize_cursor(self._edges_at(event.position().toPoint()))
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        self.unsetCursor()
        super().leaveEvent(event)

    def _edges_at(self, point) -> Qt.Edge:
        edges = Qt.Edge(0)
        if point.x() <= self._resize_margin:
            edges |= Qt.Edge.LeftEdge
        elif point.x() >= self.width() - self._resize_margin:
            edges |= Qt.Edge.RightEdge
        if point.y() <= self._resize_margin:
            edges |= Qt.Edge.TopEdge
        elif point.y() >= self.height() - self._resize_margin:
            edges |= Qt.Edge.BottomEdge
        return edges

    def _update_resize_cursor(self, edges: Qt.Edge) -> None:
        diagonal_down = Qt.Edge.LeftEdge | Qt.Edge.TopEdge
        diagonal_up = Qt.Edge.RightEdge | Qt.Edge.TopEdge
        if edges in (diagonal_down, Qt.Edge.RightEdge | Qt.Edge.BottomEdge):
            cursor = Qt.CursorShape.SizeFDiagCursor
        elif edges in (diagonal_up, Qt.Edge.LeftEdge | Qt.Edge.BottomEdge):
            cursor = Qt.CursorShape.SizeBDiagCursor
        elif edges in (Qt.Edge.LeftEdge, Qt.Edge.RightEdge):
            cursor = Qt.CursorShape.SizeHorCursor
        elif edges in (Qt.Edge.TopEdge, Qt.Edge.BottomEdge):
            cursor = Qt.CursorShape.SizeVerCursor
        else:
            self.unsetCursor()
            return
        self.setCursor(QCursor(cursor))

    def _restore_geometry(self) -> None:
        saved = self.settings.value("window/geometry")
        if isinstance(saved, QByteArray) and not saved.isEmpty():
            self.restoreGeometry(saved)
        else:
            self.resize(360, 520)
            QTimer.singleShot(0, self._place_default)
        self._restored_geometry = True

    def _place_default(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        available = screen.availableGeometry()
        self.move(
            available.right() - self.width() - 31,
            available.top() + 64,
        )

    def _ensure_visible_geometry(self) -> None:
        screens = QGuiApplication.screens()
        if not screens:
            return
        center = self.frameGeometry().center()
        screen = QGuiApplication.screenAt(center) or QGuiApplication.primaryScreen()
        if screen is None:
            return
        available = screen.availableGeometry()
        width = min(self.width(), available.width())
        height = min(self.height(), available.height())
        if width != self.width() or height != self.height():
            self.resize(width, height)
        x = min(max(self.x(), available.left()), available.right() - width + 1)
        y = min(max(self.y(), available.top()), available.bottom() - height + 1)
        if x != self.x() or y != self.y():
            self.move(x, y)

    def _save_geometry(self) -> None:
        if not self._restored_geometry:
            return
        self.settings.setValue("window/geometry", self.saveGeometry())
        self.settings.sync()

    @staticmethod
    def _format_date(work_date: date) -> str:
        weekday = WEEKDAYS[work_date.weekday()]
        return f"{work_date.month}月{work_date.day}日 · 星期{weekday}"

    def _show_error(self, message: str) -> None:
        QMessageBox.warning(self, "今日待办", message)
