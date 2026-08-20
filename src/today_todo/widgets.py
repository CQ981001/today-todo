from __future__ import annotations

import math

from PySide6.QtCore import QEvent, QPointF, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QConicalGradient,
    QFont,
    QFontMetrics,
    QKeyEvent,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QStyleOption,
    QVBoxLayout,
    QWidget,
)

from .models import Task, TaskStatus
from .theme import theme_tokens


def _dark_mode() -> bool:
    application = QApplication.instance()
    return bool(application and application.property("todayTodoDark"))


def _alpha_color(value: str, alpha: int) -> QColor:
    color = QColor(value)
    color.setAlpha(alpha)
    return color


def _paint_liquid_glass_overlay(
    painter: QPainter,
    rect: QRectF,
    radius: float,
    tokens: dict[str, str],
    *,
    intensity: float = 1.0,
) -> None:
    """Paint the specular rim and prismatic edge that make glass read as glass."""
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    dark = _dark_mode()

    painter.save()
    painter.setClipPath(path)

    glaze = QLinearGradient(rect.topLeft(), rect.bottomRight())
    glaze.setColorAt(
        0.0,
        _alpha_color(
            tokens["glass_highlight"], round((112 if not dark else 64) * intensity)
        ),
    )
    glaze.setColorAt(
        0.2,
        _alpha_color(
            tokens["glass_highlight"], round((36 if not dark else 22) * intensity)
        ),
    )
    glaze.setColorAt(0.48, _alpha_color(tokens["glass_highlight"], 0))
    glaze.setColorAt(
        1.0,
        _alpha_color(
            tokens["glass_highlight"], round((42 if not dark else 18) * intensity)
        ),
    )
    painter.fillPath(path, QBrush(glaze))

    caustic = QRadialGradient(
        QPointF(
            rect.right() - rect.width() * 0.08, rect.bottom() + rect.height() * 0.2
        ),
        max(48.0, rect.width() * 0.46),
    )
    caustic.setColorAt(
        0.0,
        _alpha_color(tokens["orb_primary"], round(62 * intensity)),
    )
    caustic.setColorAt(
        0.42,
        _alpha_color(tokens["orb_tertiary"], round(24 * intensity)),
    )
    caustic.setColorAt(1.0, _alpha_color(tokens["orb_tertiary"], 0))
    painter.fillPath(path, QBrush(caustic))

    top_glint = QPainterPath(QPointF(rect.left() + radius * 0.8, rect.top() + 1.6))
    top_glint.cubicTo(
        QPointF(rect.left() + rect.width() * 0.25, rect.top() + 0.6),
        QPointF(rect.left() + rect.width() * 0.42, rect.top() + 2.4),
        QPointF(rect.left() + rect.width() * 0.58, rect.top() + 1.3),
    )
    glint_gradient = QLinearGradient(
        QPointF(rect.left() + radius, rect.top()),
        QPointF(rect.left() + rect.width() * 0.6, rect.top()),
    )
    glint_gradient.setColorAt(
        0.0,
        _alpha_color(
            tokens["glass_highlight"], round((238 if not dark else 154) * intensity)
        ),
    )
    glint_gradient.setColorAt(1.0, _alpha_color(tokens["glass_highlight"], 0))
    painter.setPen(QPen(QBrush(glint_gradient), 1.8))
    painter.drawPath(top_glint)

    lower_edge = QPainterPath(
        QPointF(rect.left() + rect.width() * 0.36, rect.bottom() - 1.2)
    )
    lower_edge.cubicTo(
        QPointF(rect.left() + rect.width() * 0.58, rect.bottom() - 0.3),
        QPointF(rect.left() + rect.width() * 0.78, rect.bottom() - 2.1),
        QPointF(rect.right() - radius * 0.72, rect.bottom() - 1.4),
    )
    prism = QLinearGradient(lower_edge.currentPosition(), rect.bottomRight())
    prism.setColorAt(0.0, _alpha_color(tokens["orb_tertiary"], 0))
    prism.setColorAt(0.45, _alpha_color(tokens["orb_tertiary"], round(90 * intensity)))
    prism.setColorAt(0.74, _alpha_color(tokens["orb_primary"], round(112 * intensity)))
    prism.setColorAt(1.0, _alpha_color(tokens["orb_secondary"], 0))
    painter.setPen(QPen(QBrush(prism), 1.5))
    painter.drawPath(lower_edge)
    painter.restore()

    rim = QLinearGradient(rect.topLeft(), rect.bottomRight())
    rim.setColorAt(
        0.0,
        _alpha_color(
            tokens["glass_highlight"], round((244 if not dark else 158) * intensity)
        ),
    )
    rim.setColorAt(
        0.38,
        _alpha_color(
            tokens["glass_highlight"], round((112 if not dark else 72) * intensity)
        ),
    )
    rim.setColorAt(0.72, _alpha_color(tokens["orb_tertiary"], round(88 * intensity)))
    rim.setColorAt(1.0, _alpha_color(tokens["orb_primary"], round(118 * intensity)))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QBrush(rim), 1.15))
    painter.drawPath(path)


class ArtRootFrame(QFrame):
    """Layered translucent background inspired by iPhone liquid glass."""

    def paintEvent(self, event: QEvent) -> None:
        option = QStyleOption()
        option.initFrom(self)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        tokens = theme_tokens(_dark_mode())

        rect = QRectF(self.rect()).adjusted(0.6, 0.6, -0.6, -0.6)
        path = QPainterPath()
        path.addRoundedRect(rect, 28, 28)

        base = QLinearGradient(rect.topLeft(), rect.bottomRight())
        base_start = QColor(tokens["root_start"])
        base_end = QColor(tokens["root_end"])
        base_start.setAlpha(246 if not _dark_mode() else 238)
        base_end.setAlpha(242 if not _dark_mode() else 234)
        base.setColorAt(0, base_start)
        base.setColorAt(1, base_end)
        painter.fillPath(path, QBrush(base))

        painter.save()
        painter.setClipPath(path)
        first_orb = QRadialGradient(
            QPointF(rect.right() - 12, rect.top() + 42),
            max(120.0, rect.width() * 0.62),
        )
        first_orb.setColorAt(
            0,
            _alpha_color(tokens["orb_primary"], 108 if not _dark_mode() else 122),
        )
        first_orb.setColorAt(1, _alpha_color(tokens["orb_primary"], 0))
        painter.fillRect(rect, QBrush(first_orb))

        second_orb = QRadialGradient(
            QPointF(rect.left() + 5, rect.bottom() - 10),
            max(100.0, rect.width() * 0.52),
        )
        second_orb.setColorAt(
            0,
            _alpha_color(tokens["orb_secondary"], 82 if not _dark_mode() else 98),
        )
        second_orb.setColorAt(1, _alpha_color(tokens["orb_secondary"], 0))
        painter.fillRect(rect, QBrush(second_orb))

        third_orb = QRadialGradient(
            QPointF(rect.width() * 0.48, rect.height() * 0.44),
            max(90.0, rect.width() * 0.4),
        )
        third_orb.setColorAt(
            0,
            _alpha_color(tokens["orb_tertiary"], 70 if not _dark_mode() else 86),
        )
        third_orb.setColorAt(1, _alpha_color(tokens["orb_tertiary"], 0))
        painter.fillRect(rect, QBrush(third_orb))

        fourth_orb = QRadialGradient(
            QPointF(rect.right() + 12, rect.height() * 0.72),
            max(110.0, rect.width() * 0.54),
        )
        fourth_orb.setColorAt(
            0,
            _alpha_color(tokens["orb_secondary"], 64 if not _dark_mode() else 76),
        )
        fourth_orb.setColorAt(1, _alpha_color(tokens["orb_secondary"], 0))
        painter.fillRect(rect, QBrush(fourth_orb))

        ribbon = QPainterPath(QPointF(rect.left() - 30, rect.height() * 0.56))
        ribbon.cubicTo(
            QPointF(rect.width() * 0.25, rect.height() * 0.42),
            QPointF(rect.width() * 0.52, rect.height() * 0.7),
            QPointF(rect.right() + 24, rect.height() * 0.5),
        )
        ribbon.lineTo(QPointF(rect.right() + 24, rect.height() * 0.61))
        ribbon.cubicTo(
            QPointF(rect.width() * 0.55, rect.height() * 0.8),
            QPointF(rect.width() * 0.22, rect.height() * 0.52),
            QPointF(rect.left() - 30, rect.height() * 0.68),
        )
        ribbon.closeSubpath()
        ribbon_gradient = QLinearGradient(rect.topLeft(), rect.topRight())
        ribbon_gradient.setColorAt(0.0, _alpha_color(tokens["orb_tertiary"], 22))
        ribbon_gradient.setColorAt(0.5, _alpha_color(tokens["orb_primary"], 30))
        ribbon_gradient.setColorAt(1.0, _alpha_color(tokens["orb_secondary"], 32))
        painter.fillPath(ribbon, QBrush(ribbon_gradient))

        sheen = QLinearGradient(rect.topLeft(), rect.bottomRight())
        sheen.setColorAt(0.0, _alpha_color(tokens["glass_highlight"], 62))
        sheen.setColorAt(0.22, _alpha_color(tokens["glass_highlight"], 8))
        sheen.setColorAt(0.48, _alpha_color(tokens["glass_highlight"], 0))
        sheen.setColorAt(0.67, _alpha_color(tokens["glass_highlight"], 28))
        sheen.setColorAt(0.82, _alpha_color(tokens["glass_highlight"], 0))
        painter.fillRect(rect, QBrush(sheen))

        line_color = _alpha_color(tokens["art_line"], 32 if not _dark_mode() else 46)
        painter.setPen(QPen(line_color, 1.0))
        liquid_line = QPainterPath(QPointF(rect.left() - 24, rect.height() * 0.72))
        liquid_line.cubicTo(
            QPointF(rect.width() * 0.24, rect.height() * 0.58),
            QPointF(rect.width() * 0.42, rect.height() * 0.86),
            QPointF(rect.right() + 18, rect.height() * 0.66),
        )
        painter.drawPath(liquid_line)

        bubble_pen = QPen(
            _alpha_color(tokens["glass_highlight"], 72 if not _dark_mode() else 44),
            1.0,
        )
        painter.setPen(bubble_pen)
        painter.setBrush(_alpha_color(tokens["glass_highlight"], 8))
        painter.drawEllipse(QPointF(rect.right() - 8, rect.bottom() - 12), 26, 26)
        painter.drawEllipse(QPointF(rect.left() + 25, rect.top() + 205), 7, 7)
        painter.restore()

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(tokens["root_border"]), 1.0))
        painter.drawPath(path)
        inner = QPainterPath()
        inner.addRoundedRect(rect.adjusted(1.5, 1.5, -1.5, -1.5), 26.5, 26.5)
        painter.setPen(
            QPen(
                _alpha_color(
                    tokens["glass_highlight"], 150 if not _dark_mode() else 62
                ),
                1.0,
            )
        )
        painter.drawPath(inner)
        painter.end()


class HeroCard(QFrame):
    """Decorative hero surface layered over the QSS gradient."""

    def paintEvent(self, event: QEvent) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        tokens = theme_tokens(_dark_mode())
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()), 23, 23)
        painter.setClipPath(clip)

        orb = QRadialGradient(QPointF(self.width() - 8, -8), 104)
        orb.setColorAt(
            0,
            _alpha_color(tokens["orb_primary"], 45 if not _dark_mode() else 54),
        )
        orb.setColorAt(1, _alpha_color(tokens["orb_primary"], 0))
        painter.fillRect(self.rect(), QBrush(orb))

        soft_glow = QRadialGradient(
            QPointF(self.width() * 0.48, self.height() + 12),
            max(100.0, self.width() * 0.52),
        )
        soft_glow.setColorAt(
            0,
            _alpha_color(tokens["orb_tertiary"], 32 if not _dark_mode() else 38),
        )
        soft_glow.setColorAt(1, _alpha_color(tokens["orb_tertiary"], 0))
        painter.fillRect(self.rect(), QBrush(soft_glow))

        sheen = QLinearGradient(0, 0, self.width(), self.height())
        sheen.setColorAt(0.0, _alpha_color(tokens["glass_highlight"], 92))
        sheen.setColorAt(0.28, _alpha_color(tokens["glass_highlight"], 12))
        sheen.setColorAt(0.58, _alpha_color(tokens["glass_highlight"], 0))
        sheen.setColorAt(1.0, _alpha_color(tokens["glass_highlight"], 28))
        painter.fillRect(self.rect(), QBrush(sheen))

        arc_rect = QRectF(self.width() - 93, self.height() - 72, 92, 92)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(
            QPen(
                _alpha_color(tokens["art_line"], 72 if not _dark_mode() else 86),
                1.2,
            )
        )
        painter.drawArc(arc_rect, 35 * 16, 215 * 16)
        angle = math.radians(35)
        endpoint = QPointF(
            arc_rect.center().x() + math.cos(angle) * arc_rect.width() / 2,
            arc_rect.center().y() - math.sin(angle) * arc_rect.height() / 2,
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(tokens["coral"]))
        painter.drawEllipse(endpoint, 3.5, 3.5)

        _paint_liquid_glass_overlay(
            painter,
            QRectF(self.rect()).adjusted(0.6, 0.6, -0.6, -0.6),
            22.5,
            tokens,
            intensity=1.0,
        )
        painter.end()


class LiquidGlassCard(QFrame):
    def paintEvent(self, event: QEvent) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        _paint_liquid_glass_overlay(
            painter,
            QRectF(self.rect()).adjusted(0.6, 0.6, -0.6, -0.6),
            17.5,
            theme_tokens(_dark_mode()),
            intensity=0.92,
        )
        painter.end()


class ProgressRing(QProgressBar):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(64, 64)
        self.setTextVisible(False)
        self.setRange(0, 1)
        self.setValue(0)

    def paintEvent(self, event: QEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        tokens = theme_tokens(_dark_mode())
        arc_rect = QRectF(self.rect()).adjusted(6, 6, -6, -6)

        painter.setBrush(Qt.BrushStyle.NoBrush)
        track_pen = QPen(QColor(tokens["hero_track"]), 6)
        track_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(track_pen)
        painter.drawEllipse(arc_rect)

        minimum = self.minimum()
        maximum = self.maximum()
        span = max(1, maximum - minimum)
        percentage = max(0.0, min(1.0, (self.value() - minimum) / span))
        if percentage:
            gradient = QConicalGradient(arc_rect.center(), -90)
            gradient.setColorAt(0.0, QColor(tokens["accent"]))
            gradient.setColorAt(0.64, QColor(tokens["accent_alt"]))
            gradient.setColorAt(1.0, QColor(tokens["coral"]))
            progress_pen = QPen(QBrush(gradient), 6)
            progress_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(progress_pen)
            painter.drawArc(arc_rect, 90 * 16, -round(percentage * 360 * 16))

        painter.setPen(QColor(tokens["hero_text"]))
        font = QFont(self.font())
        font.setPointSizeF(max(8.0, font.pointSizeF()))
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        painter.drawText(
            self.rect(),
            Qt.AlignmentFlag.AlignCenter,
            f"{round(percentage * 100)}%",
        )
        painter.end()


class LineIconButton(QPushButton):
    def __init__(
        self,
        icon_kind: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.icon_kind = icon_kind
        self.setText("")

    def paintEvent(self, event: QEvent) -> None:
        super().paintEvent(event)
        if (
            self.icon_kind == "delete"
            and not self.hasFocus()
            and not (self.parentWidget() and self.parentWidget().underMouse())
        ):
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = self.palette().color(QPalette.ColorRole.ButtonText)
        pen = QPen(color, 1.65)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        center = QPointF(self.width() / 2, self.height() / 2)
        size = min(self.width(), self.height()) * 0.22
        if self.icon_kind in {"close", "delete"}:
            painter.drawLine(
                QPointF(center.x() - size, center.y() - size),
                QPointF(center.x() + size, center.y() + size),
            )
            painter.drawLine(
                QPointF(center.x() + size, center.y() - size),
                QPointF(center.x() - size, center.y() + size),
            )
        elif self.icon_kind in {"previous", "next"}:
            direction = -1 if self.icon_kind == "previous" else 1
            path = QPainterPath(
                QPointF(center.x() - direction * size, center.y() - size)
            )
            path.lineTo(QPointF(center.x() + direction * size, center.y()))
            path.lineTo(QPointF(center.x() - direction * size, center.y() + size))
            painter.drawPath(path)
        elif self.icon_kind == "add":
            painter.drawLine(
                QPointF(center.x() - size, center.y()),
                QPointF(center.x() + size, center.y()),
            )
            painter.drawLine(
                QPointF(center.x(), center.y() - size),
                QPointF(center.x(), center.y() + size),
            )
        elif self.icon_kind == "pin":
            painter.save()
            painter.translate(center)
            painter.rotate(-42)
            head = QRectF(-size * 0.72, -size * 0.78, size * 1.44, size * 0.9)
            if self.isChecked():
                painter.setBrush(color)
            painter.drawRoundedRect(head, 1.6, 1.6)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawLine(QPointF(-size, size * 0.15), QPointF(size, size * 0.15))
            painter.drawLine(QPointF(0, size * 0.15), QPointF(0, size * 1.35))
            painter.restore()
        elif self.icon_kind == "sun":
            painter.drawEllipse(center, size * 0.58, size * 0.58)
            for angle in range(0, 360, 45):
                radians = math.radians(angle)
                inner = QPointF(
                    center.x() + math.cos(radians) * size * 0.92,
                    center.y() + math.sin(radians) * size * 0.92,
                )
                outer = QPointF(
                    center.x() + math.cos(radians) * size * 1.35,
                    center.y() + math.sin(radians) * size * 1.35,
                )
                painter.drawLine(inner, outer)
        elif self.icon_kind == "moon":
            outer = QPainterPath()
            outer.addEllipse(center, size * 1.05, size * 1.05)
            cutout = QPainterPath()
            cutout.addEllipse(
                QPointF(center.x() + size * 0.55, center.y() - size * 0.38),
                size * 0.92,
                size * 0.92,
            )
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            painter.drawPath(outer.subtracted(cutout))
        painter.end()


class FocusLineEdit(QLineEdit):
    focus_changed = Signal(bool)

    def focusInEvent(self, event: QEvent) -> None:
        super().focusInEvent(event)
        self.focus_changed.emit(True)

    def focusOutEvent(self, event: QEvent) -> None:
        super().focusOutEvent(event)
        self.focus_changed.emit(False)


class ElidingLabel(QWidget):
    double_clicked = Signal()

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._text = text
        self._strike_out = False
        self._double_click_enabled = True
        self._expanded = False
        self.setObjectName("taskTitle")
        self.setToolTip(text)
        self.setMinimumWidth(0)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred,
        )

    def text(self) -> str:
        return self._text

    def set_text(self, text: str) -> None:
        self._text = text
        self.setToolTip(text)
        self.updateGeometry()
        self.update()

    def is_expanded(self) -> bool:
        return self._expanded

    def set_expanded(self, expanded: bool) -> None:
        if self._expanded == expanded:
            return
        self._expanded = expanded
        self.updateGeometry()
        self.update()

    def is_elided(self, available_width: int | None = None) -> bool:
        width = self.width() if available_width is None else available_width
        return QFontMetrics(self.font()).horizontalAdvance(self._text) > max(0, width)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        metrics = QFontMetrics(self.font())
        if not self._expanded:
            return metrics.height() + 4
        flags = Qt.TextFlag.TextWordWrap | Qt.TextFlag.TextWrapAnywhere
        bounds = metrics.boundingRect(
            QRect(0, 0, max(1, width), 100_000),
            flags,
            self._text,
        )
        return max(metrics.height() + 4, bounds.height() + 4)

    def set_strike_out(self, enabled: bool) -> None:
        self._strike_out = enabled
        self.update()

    def set_double_click_enabled(self, enabled: bool) -> None:
        self._double_click_enabled = enabled

    def sizeHint(self) -> QSize:
        metrics = QFontMetrics(self.font())
        width = metrics.horizontalAdvance(self._text) + 2
        return QSize(width, self.heightForWidth(max(1, width)))

    def minimumSizeHint(self) -> QSize:
        return QSize(20, QFontMetrics(self.font()).height() + 4)

    def paintEvent(self, event: QEvent) -> None:
        painter = QPainter(self)
        font = self.font()
        font.setStrikeOut(self._strike_out)
        painter.setFont(font)
        option = QStyleOption()
        option.initFrom(self)
        painter.setPen(option.palette.color(QPalette.ColorRole.Text))
        metrics = QFontMetrics(font)
        if self._expanded:
            painter.drawText(
                self.rect().adjusted(0, 2, 0, -2),
                Qt.AlignmentFlag.AlignLeft
                | Qt.AlignmentFlag.AlignTop
                | Qt.TextFlag.TextWordWrap
                | Qt.TextFlag.TextWrapAnywhere,
                self._text,
            )
        else:
            rendered = metrics.elidedText(
                self._text,
                Qt.TextElideMode.ElideRight,
                max(0, self.width()),
            )
            painter.drawText(
                self.rect(),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                rendered,
            )
        painter.end()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if self._double_click_enabled and event.button() is Qt.MouseButton.LeftButton:
            self.double_clicked.emit()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)


class MoveHandle(QWidget):
    """A title-bar surface that asks the OS to move the frameless window."""

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() is Qt.MouseButton.LeftButton:
            window = self.window().windowHandle()
            if window is not None and window.startSystemMove():
                event.accept()
                return
        super().mousePressEvent(event)


class TaskRow(QFrame):
    completion_changed = Signal(str, bool)
    title_changed = Signal(str, str)
    delete_requested = Signal(str)

    def __init__(
        self,
        task: Task,
        *,
        read_only: bool,
        index: int = 1,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.task = task
        self.read_only = read_only
        self._editing = False
        self._cancel_edit = False
        self._expanded = False
        self._collapsed_height = 56
        self.setObjectName("taskRow")
        self.setProperty("taskState", task.status.value)
        self.setProperty("readOnly", read_only)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setFixedHeight(self._collapsed_height)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self.row_layout = QHBoxLayout(self)
        self.row_layout.setContentsMargins(9, 8, 7, 8)
        self.row_layout.setSpacing(7)

        accent_names = ("violet", "coral", "mint")
        accent_name = accent_names[(max(1, index) - 1) % len(accent_names)]
        self.accent = QFrame(self)
        self.accent.setObjectName("taskAccent")
        self.accent.setProperty("accent", accent_name)
        self.accent.setProperty("taskState", task.status.value)
        self.row_layout.addWidget(self.accent, 0, Qt.AlignmentFlag.AlignVCenter)

        self.index_label = QLabel(f"{index:02}", self)
        self.index_label.setObjectName("taskIndex")
        self.index_label.setFixedWidth(17)
        self.index_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.row_layout.addWidget(self.index_label, 0, Qt.AlignmentFlag.AlignVCenter)

        self.checkbox = QCheckBox(self)
        self.checkbox.setObjectName("taskCheck")
        self.checkbox.setAccessibleName(f"完成：{task.title}")
        self.checkbox.setChecked(task.status is TaskStatus.COMPLETED)
        self.checkbox.setEnabled(
            not read_only and task.status is not TaskStatus.CARRIED
        )
        self.checkbox.toggled.connect(self._emit_completion)
        self.row_layout.addWidget(self.checkbox, 0, Qt.AlignmentFlag.AlignVCenter)

        self.text_stack = QStackedWidget(self)
        self.text_stack.setMinimumWidth(0)
        self.label = ElidingLabel(task.title, self.text_stack)
        self.label.setProperty("taskState", task.status.value)
        self.label.set_strike_out(task.status is TaskStatus.COMPLETED)
        self.label.set_double_click_enabled(
            not read_only and task.status is not TaskStatus.CARRIED
        )
        self.label.double_clicked.connect(self.start_edit)
        self.editor = QLineEdit(task.title, self.text_stack)
        self.editor.setObjectName("inlineEditor")
        self.editor.setMaxLength(500)
        self.editor.setAccessibleName("编辑待办内容")
        self.editor.installEventFilter(self)
        self.editor.editingFinished.connect(self._finish_edit)
        self.text_stack.addWidget(self.label)
        self.text_stack.addWidget(self.editor)
        self.text_stack.setFixedHeight(self.label.heightForWidth(1))
        self.row_layout.addWidget(self.text_stack, 1)

        self.detail_button = QPushButton("详情", self)
        self.detail_button.setObjectName("taskDetailsButton")
        self.detail_button.setAccessibleName("展开待办详情")
        self.detail_button.setToolTip("展开完整待办内容")
        self.detail_button.setFixedSize(42, 24)
        self.detail_button.clicked.connect(self._toggle_details)
        self.detail_button.hide()
        self.row_layout.addWidget(self.detail_button, 0, Qt.AlignmentFlag.AlignVCenter)

        if task.status is TaskStatus.CARRIED:
            badge = QLabel("已延续", self)
            badge.setObjectName("statusBadge")
            badge.setAccessibleName("状态：已延续")
            self.row_layout.addWidget(badge, 0, Qt.AlignmentFlag.AlignVCenter)
            self.status_badge = badge
        else:
            self.status_badge = None

        self.delete_button = LineIconButton("delete", self)
        self.delete_button.setObjectName("rowDeleteButton")
        self.delete_button.setAccessibleName(f"删除：{task.title}")
        self.delete_button.setToolTip("删除")
        self.delete_button.setFixedSize(28, 28)
        self.delete_button.clicked.connect(
            lambda: self.delete_requested.emit(self.task.id)
        )
        self.delete_button.setVisible(not read_only)
        self.row_layout.addWidget(self.delete_button, 0, Qt.AlignmentFlag.AlignVCenter)
        self._edge_widgets = [
            self.accent,
            self.index_label,
            self.checkbox,
            self.detail_button,
            self.delete_button,
        ]
        if self.status_badge is not None:
            self._edge_widgets.append(self.status_badge)
        self._detail_layout_timer = QTimer(self)
        self._detail_layout_timer.setSingleShot(True)
        self._detail_layout_timer.timeout.connect(self._sync_detail_button)
        self._schedule_detail_sync()

    def paintEvent(self, event: QEvent) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        _paint_liquid_glass_overlay(
            painter,
            QRectF(self.rect()).adjusted(0.6, 0.6, -0.6, -0.6),
            17.5,
            theme_tokens(_dark_mode()),
            intensity=0.92 if self.underMouse() else 0.76,
        )
        painter.end()

    def start_edit(self) -> None:
        if self.read_only or self.task.status is TaskStatus.CARRIED:
            return
        self._set_expanded(False)
        self._editing = True
        self._cancel_edit = False
        self.detail_button.hide()
        self.editor.setText(self.task.title)
        self.text_stack.setCurrentWidget(self.editor)
        self.text_stack.setFixedHeight(self.editor.sizeHint().height())
        self.setFixedHeight(self._collapsed_height)
        self.editor.setFocus(Qt.FocusReason.MouseFocusReason)
        self.editor.selectAll()

    def eventFilter(self, watched: object, event: QEvent) -> bool:
        if watched is self.editor and event.type() is QEvent.Type.KeyPress:
            key_event = event if isinstance(event, QKeyEvent) else None
            if key_event and key_event.key() == Qt.Key.Key_Escape:
                self._cancel_edit = True
                self._finish_edit()
                return True
        return super().eventFilter(watched, event)

    def _finish_edit(self) -> None:
        if not self._editing:
            return
        self._editing = False
        self.text_stack.setCurrentWidget(self.label)
        self.text_stack.setFixedHeight(self.label.heightForWidth(1))
        title = " ".join(self.editor.text().strip().splitlines())
        if self._cancel_edit or not title or title == self.task.title:
            self.editor.setText(self.task.title)
            self._schedule_detail_sync()
            return
        self.title_changed.emit(self.task.id, title)

    def resizeEvent(self, event: QEvent) -> None:
        super().resizeEvent(event)
        if hasattr(self, "_detail_layout_timer"):
            self._schedule_detail_sync()

    def _toggle_details(self) -> None:
        self._set_expanded(not self._expanded)

    def _set_expanded(self, expanded: bool) -> None:
        self._expanded = expanded
        self.label.set_expanded(expanded)
        self.detail_button.setText("收起" if expanded else "详情")
        self.detail_button.setAccessibleName(
            "收起待办详情" if expanded else "展开待办详情"
        )
        self.detail_button.setToolTip(
            "收起完整待办内容" if expanded else "展开完整待办内容"
        )
        alignment = (
            Qt.AlignmentFlag.AlignTop if expanded else Qt.AlignmentFlag.AlignVCenter
        )
        for widget in self._edge_widgets:
            self.row_layout.setAlignment(widget, alignment)
        self._update_row_height()

    def _schedule_detail_sync(self) -> None:
        self._detail_layout_timer.start(0)

    def _sync_detail_button(self) -> None:
        if self._editing or self.label.width() <= 0:
            return
        available_width = self.label.width()
        if self.detail_button.isVisible():
            available_width += self.detail_button.width() + self.row_layout.spacing()
        needs_details = self.label.is_elided(available_width)
        if not needs_details and self._expanded:
            self._set_expanded(False)
        self.detail_button.setVisible(needs_details)
        self._update_row_height()

    def _update_row_height(self) -> None:
        label_width = max(1, self.text_stack.width())
        label_height = self.label.heightForWidth(label_width)
        self.text_stack.setFixedHeight(label_height)
        margins = self.row_layout.contentsMargins()
        row_height = label_height + margins.top() + margins.bottom()
        self.setFixedHeight(max(self._collapsed_height, row_height))
        self.updateGeometry()

    def _emit_completion(self, checked: bool) -> None:
        self.completion_changed.emit(self.task.id, checked)


class EmptyIllustration(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(76, 76)

    def paintEvent(self, event: QEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        tokens = theme_tokens(_dark_mode())
        center = QPointF(self.width() / 2, self.height() / 2)

        halo = QRadialGradient(center, 34)
        halo.setColorAt(0, _alpha_color(tokens["accent"], 44))
        halo.setColorAt(1, _alpha_color(tokens["accent"], 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(halo)
        painter.drawEllipse(center, 34, 34)

        orbit = QRectF(13, 13, 50, 50)
        orbit_pen = QPen(QColor(tokens["accent_alt"]), 2.2)
        orbit_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(orbit_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawArc(orbit, 28 * 16, 252 * 16)

        painter.setPen(
            QPen(
                QColor(tokens["text"]),
                2.4,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
        )
        check = QPainterPath(QPointF(27, 38))
        check.lineTo(QPointF(35, 46))
        check.lineTo(QPointF(51, 29))
        painter.drawPath(check)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(tokens["coral"]))
        painter.drawEllipse(QPointF(58, 19), 4, 4)
        painter.end()


class EmptyState(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 18, 16, 12)
        layout.setSpacing(5)
        layout.addStretch(1)
        illustration = EmptyIllustration(self)
        layout.addWidget(illustration, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addSpacing(5)
        self.title = QLabel("今天是一张空白画布", self)
        self.title.setObjectName("emptyTitle")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hint = QLabel("写下第一件值得完成的事", self)
        self.hint.setObjectName("emptyHint")
        self.hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.title)
        layout.addWidget(self.hint)
        layout.addStretch(2)

    def set_history_mode(self, history: bool) -> None:
        if history:
            self.title.setText("这一天没有记录")
            self.hint.setText("可以切换日期查看其他工作记录")
        else:
            self.title.setText("今天是一张空白画布")
            self.hint.setText("写下第一件值得完成的事")
