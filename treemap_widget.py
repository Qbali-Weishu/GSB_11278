import sys
import math
from typing import Dict, Any, List, Optional, Callable
from PyQt5.QtWidgets import (
    QGraphicsView, QGraphicsScene, QGraphicsRectItem, 
    QGraphicsTextItem, QMenu, QAction, QApplication, QStyle,
    QGraphicsItemGroup, QMessageBox
)
from PyQt5.QtCore import Qt, QRectF, QPointF, pyqtSignal, QObject
from PyQt5.QtGui import QColor, QBrush, QPen, QFont, QPainter, QCursor, QLinearGradient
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
        self._original_color = QColor("#3b82f6")
        self._hover_color = QColor("#60a5fa")
        self._base_color = QColor("#3b82f6")

    def set_color(self, color: QColor):
        self._original_color = color
        self._base_color = color
        self._hover_color = color.lighter(130)
        self.setBrush(QBrush(color))

    def hoverEnterEvent(self, event):
        self.setBrush(QBrush(self._hover_color))
        self.setPen(QPen(QColor("#ffffff"), 3))
        self.setZValue(self.zValue() + 1)
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event):
        self.setBrush(QBrush(self._original_color))
        self.setPen(QPen(QColor("#ffffff"), 1))
        self.setZValue(self.zValue() - 1)
        super().hoverLeaveEvent(event)


class TreemapView(QGraphicsView):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.signals = TreemapSignals()
        self.scene = QGraphicsScene(self)
        self.setScene(self.scene)
        self.setRenderHint(QPainter.Antialiasing)
        self.setRenderHint(QPainter.SmoothPixmapTransform)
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
        self._apply_fluent_style()
        
    def _apply_fluent_style(self):
        self.setStyleSheet("""
            TreemapView {
                background-color: #f9fafb;
                border: 1px solid #e5e7eb;
                border-radius: 12px;
            }
            
            QMenu {
                background-color: #ffffff;
                border: 1px solid #e5e7eb;
                border-radius: 12px;
                padding: 8px;
            }
            QMenu::item {
                padding: 10px 16px;
                border-radius: 8px;
                color: #374151;
            }
            QMenu::item:selected {
                background-color: #eff6ff;
                color: #1d4ed8;
            }
            QMenu::item:disabled {
                color: #9ca3af;
            }
            QMenu::separator {
                height: 1px;
                background-color: #e5e7eb;
                margin: 4px 12px;
            }
            
            QScrollBar:vertical {
                background-color: #f9fafb;
                width: 10px;
                border-radius: 5px;
                margin: 0;
            }
            QScrollBar::handle:vertical {
                background-color: #d1d5db;
                border-radius: 5px;
                min-height: 30px;
                margin: 2px;
            }
            QScrollBar::handle:vertical:hover {
                background-color: #9ca3af;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0;
            }
            
            QScrollBar:horizontal {
                background-color: #f9fafb;
                height: 10px;
                border-radius: 5px;
                margin: 0;
            }
            QScrollBar::handle:horizontal {
                background-color: #d1d5db;
                border-radius: 5px;
                min-width: 30px;
                margin: 2px;
            }
            QScrollBar::handle:horizontal:hover {
                background-color: #9ca3af;
            }
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
                width: 0;
            }
        """)
        
    def _setup_context_menu(self):
        self.context_menu = QMenu(self)
        
        self.action_open = QAction("📂 在文件管理器中打开", self)
        self.action_open.triggered.connect(self._on_open_file_manager)
        self.context_menu.addAction(self.action_open)
        
        self.context_menu.addSeparator()
        
        self.action_transfer = QAction("📥 传输文件/文件夹", self)
        self.action_transfer.triggered.connect(self._on_transfer_file)
        self.context_menu.addAction(self.action_transfer)
        
        self.context_menu.addSeparator()
        
        self.action_command = QAction("💻 在此处打开命令传送器", self)
        self.action_command.triggered.connect(self._on_execute_command)
        self.context_menu.addAction(self.action_command)
        
        self.context_menu.addSeparator()
        
        self.action_navigate_up = QAction("⬆ 返回上级目录", self)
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
            self._show_empty_state("无数据")
            return
        
        items = self.current_data['items']
        total_size = self.current_data.get('total_size', 0)
        current_path = self.current_data.get('path', '/')
        
        if not items:
            self._show_empty_state(f"目录为空\n\n路径: {current_path}")
            return
        
        if total_size <= 0:
            self._show_empty_state(f"目录总大小为 0\n\n路径: {current_path}\n\n提示: 该目录可能没有文件或权限受限")
            return
        
        sizes = [item['size'] for item in items]
        
        view_rect = self.viewport().rect()
        padding = 24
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
            self._show_empty_state()
            return
        
        max_size = max(sizes) if sizes else 1
        
        for i, (r, item_data) in enumerate(zip(rects, items)):
            qrect = QRectF(r['x'], r['y'], r['dx'], r['dy'])
            treemap_item = TreemapItem(qrect, item_data)
            
            size_ratio = item_data['size'] / max_size if max_size > 0 else 0
            color = self._get_color_by_ratio(size_ratio, item_data.get('is_dir', False))
            treemap_item.set_color(color)
            
            pen = QPen(QColor("#ffffff"), 1)
            treemap_item.setPen(pen)
            
            self.scene.addItem(treemap_item)
            self.items.append(treemap_item)
            
            if qrect.width() > 60 and qrect.height() > 40:
                self._add_label(treemap_item, item_data, qrect)

    def _show_empty_state(self, message: str = "无数据或目录为空"):
        self.scene.clear()
        
        view_rect = self.viewport().rect()
        center_x = view_rect.width() / 2
        center_y = view_rect.height() / 2
        
        text = QGraphicsTextItem(f"📭 {message}")
        text.setDefaultTextColor(QColor("#9ca3af"))
        text.setFont(QFont("Arial", 14, QFont.Medium))
        text.setTextWidth(500)
        
        text_rect = text.boundingRect()
        text.setPos(center_x - text_rect.width() / 2, center_y - text_rect.height() / 2)
        
        self.scene.addItem(text)

    def _add_label(self, parent: TreemapItem, data: Dict[str, Any], rect: QRectF):
        name = data['name']
        size_str = self._format_size(data['size'])
        is_dir = data.get('is_dir', False)
        
        label_group = QGraphicsItemGroup(parent)
        
        max_width = rect.width() - 16
        max_height = rect.height() - 16
        
        font = QFont("SF Pro Display", 10, QFont.Bold)
        fm = self.fontMetrics()
        
        name_text = name
        while fm.horizontalAdvance(name_text, font) > max_width and len(name_text) > 4:
            name_text = name_text[:-5] + "..."
        
        display_name = ("📁 " if is_dir else "📄 ") + name_text
        
        name_item = QGraphicsTextItem(display_name, label_group)
        name_item.setDefaultTextColor(QColor("#ffffff"))
        name_item.setFont(font)
        
        size_font = QFont("SF Pro Display", 9)
        size_item = QGraphicsTextItem(size_str, label_group)
        size_item.setDefaultTextColor(QColor("#e2e8f0"))
        size_item.setFont(size_font)
        
        name_height = name_item.boundingRect().height()
        total_height = name_height + size_item.boundingRect().height() + 8
        
        x = rect.x() + 8
        y = rect.y() + (rect.height() - total_height) / 2
        
        name_item.setPos(x, y)
        size_item.setPos(x, y + name_height + 4)

    def _get_color_by_ratio(self, ratio: float, is_dir: bool) -> QColor:
        if is_dir:
            base_hue = 210
        else:
            base_hue = 180
        
        saturation = 60 + int(ratio * 20)
        value = 50 + int(ratio * 30)
        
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
