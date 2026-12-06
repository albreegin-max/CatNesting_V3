"""Рабочая область: отображение деталей с масштабированием, перемещением и выбором."""
from __future__ import annotations

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QGraphicsItem, QGraphicsPathItem, QGraphicsScene,
                               QGraphicsSimpleTextItem, QGraphicsView)

from ..core.model import Part, PartGroup


def _palette(i: int) -> QColor:
    c = QColor()
    c.setHsv((i * 47) % 360, 110, 235)
    return c


class PartItem(QGraphicsPathItem):
    def __init__(self, part: Part, group_index: int, path: QPainterPath):
        super().__init__(path)
        self.part = part
        self.group_index = group_index
        self.setFlag(QGraphicsItem.ItemIsSelectable, True)
        self.setAcceptHoverEvents(True)
        self.setToolTip(f"{part.name}\n{part.width:.2f} × {part.height:.2f} мм\n"
                        f"Площадь: {part.area:,.1f} мм²".replace(",", " "))


class Canvas(QGraphicsView):
    group_clicked = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorUnderMouse)
        self.setBackgroundBrush(QBrush(QColor(250, 250, 250)))
        self.setViewportUpdateMode(QGraphicsView.SmartViewportUpdate)
        self._groups: list[PartGroup] = []
        self._labels_on = True
        self._labels: list[QGraphicsSimpleTextItem] = []
        self._items: list[PartItem] = []
        self._scene.selectionChanged.connect(self._on_selection)

    # Данные CAD имеют Y вверх, сцена Qt — Y вниз, поэтому Y инвертируется при построении путей.
    @staticmethod
    def _loop_path(path: QPainterPath, polygon):
        pts = polygon
        path.moveTo(float(pts[0][0]), -float(pts[0][1]))
        for x, y in pts[1:]:
            path.lineTo(float(x), -float(y))
        path.closeSubpath()

    def show_groups(self, groups: list[PartGroup]):
        self._groups = groups
        self._scene.clear()
        self._labels.clear()
        self._items.clear()
        for gi, g in enumerate(groups):
            for part in g.parts:
                path = QPainterPath()
                path.setFillRule(Qt.OddEvenFill)       # отверстия остаются пустыми
                self._loop_path(path, part.outer.polygon)
                for h in part.holes:
                    self._loop_path(path, h.polygon)
                item = PartItem(part, gi, path)
                self._scene.addItem(item)
                self._items.append(item)
                b = part.bbox
                lab = QGraphicsSimpleTextItem(str(gi + 1))
                lab.setFlag(QGraphicsItem.ItemIgnoresTransformations, True)
                lab.setPos((b[0] + b[2]) / 2, -(b[1] + b[3]) / 2)
                lab.setVisible(self._labels_on)
                self._scene.addItem(lab)
                self._labels.append(lab)
        self.refresh_styles()
        self.fit_all()

    def set_theme_colors(self, rgb: tuple):
        self.setBackgroundBrush(QBrush(QColor(*rgb)))

    def show_sheet(self, sheet):
        """Показать один лист раскладки: контур листа, поле раскладки, детали с отверстиями."""
        from PySide6.QtWidgets import QGraphicsRectItem
        from ..core.geometry import apply_mat
        self._groups = []
        self._scene.clear()
        self._labels.clear()
        self._items.clear()
        sheet_rect = QGraphicsRectItem(0, -sheet.height, sheet.width, sheet.height)
        pen = QPen(QColor(30, 30, 30))
        pen.setCosmetic(True)
        pen.setWidthF(2.0)
        sheet_rect.setPen(pen)
        sheet_rect.setBrush(QBrush(QColor(255, 255, 255)))
        sheet_rect.setZValue(-2)
        self._scene.addItem(sheet_rect)
        m = sheet.margin
        if m > 0:
            inner = QGraphicsRectItem(m, -(sheet.height - m), sheet.width - 2 * m, sheet.height - 2 * m)
            ip = QPen(QColor(150, 150, 150))
            ip.setCosmetic(True)
            ip.setStyle(Qt.DashLine)
            inner.setPen(ip)
            inner.setBrush(Qt.NoBrush)
            inner.setZValue(-1)
            self._scene.addItem(inner)
        for p in sheet.placed:
            path = QPainterPath()
            path.setFillRule(Qt.OddEvenFill)
            for lp in [p.part.outer] + p.part.holes:
                self._loop_path(path, apply_mat(p.matrix, lp.polygon))
            item = QGraphicsPathItem(path)
            pp = QPen(QColor(40, 40, 40))
            pp.setCosmetic(True)
            pp.setWidthF(1.2)
            item.setPen(pp)
            item.setBrush(QBrush(_palette(p.group_index)))
            item.setToolTip(f"Позиция {p.group_index + 1}: {p.group.name}\n"
                            f"{p.part.width:.1f} × {p.part.height:.1f} мм, поворот {p.angle:g}°")
            self._scene.addItem(item)
            self._items.append(item)
            b = p.bbox
            lab = QGraphicsSimpleTextItem(str(p.group_index + 1))
            lab.setFlag(QGraphicsItem.ItemIgnoresTransformations, True)
            lab.setPos((b[0] + b[2]) / 2, -(b[1] + b[3]) / 2)
            lab.setVisible(self._labels_on)
            self._scene.addItem(lab)
            self._labels.append(lab)
        self.fit_all()

    def refresh_styles(self):
        if not self._groups:
            return
        for it in self._items:
            g = self._groups[it.group_index]
            pen = QPen(QColor(40, 40, 40) if g.enabled else QColor(150, 150, 150))
            pen.setCosmetic(True)
            pen.setWidthF(1.2)
            if not g.enabled:
                pen.setStyle(Qt.DashLine)
            it.setPen(pen)
            col = _palette(it.group_index) if g.enabled else QColor(225, 225, 225)
            it.setBrush(QBrush(col))

    def set_labels_visible(self, on: bool):
        self._labels_on = on
        for lab in self._labels:
            lab.setVisible(on)

    def select_group(self, gi: int):
        if not self._groups:
            return
        self._scene.blockSignals(True)
        for it in self._items:
            it.setSelected(it.group_index == gi)
        self._scene.blockSignals(False)
        self.viewport().update()

    def _on_selection(self):
        sel = self._scene.selectedItems()
        if sel and isinstance(sel[0], PartItem):
            self.group_clicked.emit(sel[0].group_index)

    def fit_all(self):
        rect = self._scene.itemsBoundingRect()
        if rect.isNull():
            return
        m = max(rect.width(), rect.height()) * 0.05 + 5
        self._scene.setSceneRect(rect.adjusted(-m * 20, -m * 20, m * 20, m * 20))
        self.fitInView(rect.adjusted(-m, -m, m, m), Qt.KeepAspectRatio)

    def wheelEvent(self, e):
        factor = 1.2 if e.angleDelta().y() > 0 else 1 / 1.2
        self.scale(factor, factor)
