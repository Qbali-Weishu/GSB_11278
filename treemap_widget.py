import sys
import math
from typing import Dict, Any, List, Optional, Callable
from PyQt5.QtWidgets import (
    QGraphicsView, QGraphicsScene, QGraphicsRectItem, 
    QGraphicsTextItem, QMenu, QAction, QApplication, QStyle,
    QGraphicsItemGroup, QMessageBox
)
from PyQt5.QtCore import Qt, QRectF, QPointF, pyqtSignal, QObject
from PyQt5.QtGui import QColor, QBrush, QPen, QFont, QPainter, QCursor
import squarify


class TreemapSignals(QObject):
    item_double_clicked = pyqtSignal(dict)
    navigate_up = pyqtSignal()
    open_file_manager = pyqtSignal(str)
    transfer_file = pyqtSignal(dict)
    execute_command = pyqtSignal(str)


class TreemapItem(QGraphicsRectItem):
    def __init__(self, rect: QRectF, data: Dict[str, Any], parent=None):
        super().__init__(rect, parent)
        self.data = data
        self.setAcceptHoverEvents(True)
        self.setFlag(QGraphicsRectItem.ItemIsSelectable, True)
        self._original_color = QColor("#3498db")
        self._hover_color = QColor("#5dade2")

    def set_color(self, color: QColor):
        self._original_color = color
        self.setBrush(QBrush(color))

    def hoverEnterEvent(self, event):
        self.setBrush(QBrush(self._hover_color))
        self.setPen(QPen(QColor("#ffffff"), 2))
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event):
        self.setBrush(QBrush(self._original_color))
        self.setPen(QPen(QColor("#ffffff"), 1))
        super().hoverLeaveEvent(event)


class TreemapView(QGraphicsView):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.signals = TreemapSignals()
        self.scene = QGraphicsScene(self)
        self.setScene(self.scene)
        self.setRenderHint(QPainter.Antialiasing)
        self.setDragMode(QGraphicsView.NoDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorUnderMouse)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setMinimumSize(400, 300)
        
        self.current_data: Optional[Dict[str, Any]] = None
        self.current_path = "/"
        self.items: List[TreemapItem] = []
        self._context_menu_data: Optional[Dict[str, Any]] = None
        
        self._setup_context_menu()
        
    def _setup_context_menu(self):
        self.context_menu = QMenu(self)
        
        self.action_open = QAction("在文件管理器中打开", self)
        self.action_open.triggered.connect(self._on_open_file_manager)
        self.context_menu.addAction(self.action_open)
        
        self.context_menu.addSeparator()
        
        self.action_transfer = QAction("传输文件/文件夹", self)
        self.action_transfer.triggered.connect(self._on_transfer_file)
        self.context_menu.addAction(self.action_transfer)
        
        self.context_menu.addSeparator()
        
        self.action_command = QAction("在此处打开命令传送器", self)
        self.action_command.triggered.connect(self._on_execute_command)
        self.context_menu.addAction(self.action_command)
        
        self.context_menu.addSeparator()
        
        self.action_navigate_up = QAction("返回上级目录", self)
        self.action_navigate_up.triggered.connect(self._on_navigate_up)
        self.context_menu.addAction(self.action_navigate_up)
        
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)

    def set_data(self, data: Dict[str, Any]):
        self.current_data = data
        self.current_path = data.get('path', '/')
        self._render()

    def _render(self):
        self.scene.clear()
        self.items = []
        
        if not self.current_data or 'items' not in self.current_data:
            return
        
        items = self.current_data['items']
        total_size = self.current_data.get('total_size', 0)
        
        if not items or total_size <= 0:
            text = QGraphicsTextItem("无数据或目录为空")
            text.setDefaultTextColor(QColor("#7f8c8d"))
            text.setFont(QFont("Arial", 14))
            self.scene.addItem(text)
            return
        
        sizes = [item['size'] for item in items]
        
        view_rect = self.viewport().rect()
        padding = 20
        rect = QRectF(
            padding, padding,
            view_rect.width() - 2 * padding,
            view_rect.height() - 2 * padding
        )
        
        try:
            normalized = squarify.normalize_sizes(sizes, rect.width(), rect.height())
            rects = squarify.squarify(normalized, rect.x(), rect.y(), rect.width(), rect.height())
        except Exception as e:
            print(f"Treemap计算错误: {e}")
            return
        
        max_size = max(sizes) if sizes else 1
        
        for i, (r, item_data) in enumerate(zip(rects, items)):
            qrect = QRectF(r['x'], r['y'], r['dx'], r['dy'])
            treemap_item = TreemapItem(qrect, item_data)
            
            size_ratio = item_data['size'] / max_size if max_size > 0 else 0
            color = self._get_color_by_ratio(size_ratio)
            treemap_item.set_color(color)
            treemap_item._hover_color = color.lighter(120)
            
            pen = QPen(QColor("#ffffff"), 1)
            treemap_item.setPen(pen)
            
            self.scene.addItem(treemap_item)
            self.items.append(treemap_item)
            
            if qrect.width() > 50 and qrect.height() > 30:
                self._add_label(treemap_item, item_data, qrect)

    def _add_label(self, parent: TreemapItem, data: Dict[str, Any], rect: QRectF):
        name = data['name']
        size_str = self._format_size(data['size'])
        
        label_group = QGraphicsItemGroup(parent)
        
        max_width = rect.width() - 10
        max_height = rect.height() - 10
        
        font = QFont("Arial", 9, QFont.Bold)
        fm = self.fontMetrics()
        
        name_text = name
        while fm.horizontalAdvance(name_text, font) > max_width and len(name_text) > 3:
            name_text = name_text[:-4] + "..."
        
        name_item = QGraphicsTextItem(name_text, label_group)
        name_item.setDefaultTextColor(QColor("#ffffff"))
        name_item.setFont(font)
        
        size_font = QFont("Arial", 8)
        size_item = QGraphicsTextItem(size_str, label_group)
        size_item.setDefaultTextColor(QColor("#ecf0f1"))
        size_item.setFont(size_font)
        
        name_height = name_item.boundingRect().height()
        total_height = name_height + size_item.boundingRect().height() + 5
        
        x = rect.x() + 5
        y = rect.y() + (rect.height() - total_height) / 2
        
        name_item.setPos(x, y)
        size_item.setPos(x, y + name_height + 2)

    def _get_color_by_ratio(self, ratio: float) -> QColor:
        base_hue = 200
        saturation = 70
        value = 60 + int(ratio * 40)
        return QColor.fromHsv(base_hue, saturation, value)

    def _format_size(self, size: int) -> str:
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024.0:
                return f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{size:.1f} PB"

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            scene_pos = self.mapToScene(event.pos())
            item = self.scene.itemAt(scene_pos, self.transform())
            
            if isinstance(item, TreemapItem):
                if item.data.get('is_dir', False):
                    self.signals.item_double_clicked.emit(item.data)
            elif isinstance(item, QGraphicsItemGroup):
                parent = item.parentItem()
                if isinstance(parent, TreemapItem) and parent.data.get('is_dir', False):
                    self.signals.item_double_clicked.emit(parent.data)
        
        super().mouseDoubleClickEvent(event)

    def _show_context_menu(self, pos):
        scene_pos = self.mapToScene(pos)
        item = self.scene.itemAt(scene_pos, self.transform())
        
        if isinstance(item, TreemapItem):
            self._context_menu_data = item.data
        elif isinstance(item, QGraphicsItemGroup):
            parent = item.parentItem()
            if isinstance(parent, TreemapItem):
                self._context_menu_data = parent.data
            else:
                self._context_menu_data = None
        else:
            self._context_menu_data = None
        
        self.action_open.setEnabled(self._context_menu_data is not None)
        self.action_transfer.setEnabled(self._context_menu_data is not None)
        self.action_command.setEnabled(True)
        
        global_pos = self.mapToGlobal(pos)
        self.context_menu.exec_(global_pos)

    def _on_open_file_manager(self):
        if self._context_menu_data:
            path = self._context_menu_data.get('path', self.current_path)
            self.signals.open_file_manager.emit(path)

    def _on_transfer_file(self):
        if self._context_menu_data:
            self.signals.transfer_file.emit(self._context_menu_data)

    def _on_execute_command(self):
        path = self.current_path
        if self._context_menu_data:
            if self._context_menu_data.get('is_dir', False):
                path = self._context_menu_data.get('path', path)
            else:
                path = '/'.join(self._context_menu_data.get('path', path).split('/')[:-1])
        self.signals.execute_command.emit(path)

    def _on_navigate_up(self):
        self.signals.navigate_up.emit()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.current_data:
            self._render()
