from typing import List, Callable, Optional
from PyQt5.QtWidgets import (
    QWidget, QHBoxLayout, QPushButton, QLabel, 
    QComboBox, QSizePolicy, QFrame, QMenu, QAction
)
from PyQt5.QtCore import Qt, pyqtSignal, QObject
from PyQt5.QtGui import QFont, QCursor


class PathNavigationSignals(QObject):
    path_changed = pyqtSignal(str)
    navigate_up = pyqtSignal()
    history_selected = pyqtSignal(str)


class PathNavigation(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.signals = PathNavigationSignals()
        
        self.current_path = "/"
        self.history: List[str] = ["/"]
        self.history_index = 0
        self.max_history = 50
        
        self._setup_ui()
        self._apply_fluent_style()
        
    def _apply_fluent_style(self):
        self.setStyleSheet("""
            PathNavigation {
                background-color: #ffffff;
                border-bottom: 1px solid #e5e7eb;
            }
            
            QPushButton {
                background-color: #ffffff;
                color: #374151;
                border: 1px solid #d1d5db;
                padding: 8px 12px;
                border-radius: 8px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #f9fafb;
                border-color: #9ca3af;
            }
            QPushButton:pressed {
                background-color: #f3f4f6;
            }
            QPushButton:disabled {
                background-color: #f3f4f6;
                color: #9ca3af;
                border-color: #e5e7eb;
            }
            
            QPushButton[class="nav"] {
                min-width: 36px;
                min-height: 36px;
                padding: 6px 8px;
                font-size: 14px;
            }
            
            QPushButton[class="primary"] {
                background-color: #3b82f6;
                color: #ffffff;
                border: none;
            }
            QPushButton[class="primary"]:hover {
                background-color: #2563eb;
            }
            QPushButton[class="primary"]:pressed {
                background-color: #1d4ed8;
            }
            
            QComboBox {
                padding: 10px 14px;
                border: 1px solid #d1d5db;
                border-radius: 8px;
                background-color: #ffffff;
                color: #1f2937;
            }
            QComboBox:focus {
                border: 2px solid #3b82f6;
            }
            QComboBox::drop-down {
                border: none;
                width: 30px;
            }
            QComboBox::down-arrow {
                image: none;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 6px solid #6b7280;
                margin-right: 8px;
            }
            QComboBox QAbstractItemView {
                background-color: #ffffff;
                border: 1px solid #e5e7eb;
                border-radius: 8px;
                selection-background-color: #eff6ff;
                selection-color: #1d4ed8;
                padding: 4px;
            }
            
            QLabel {
                color: #374151;
                font-weight: 500;
            }
            
            QFrame[class="separator"] {
                background-color: #e5e7eb;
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
        """)
        
    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(8)
        
        self.btn_back = QPushButton("◀")
        self.btn_back.setToolTip("返回上级目录")
        self.btn_back.setProperty("class", "nav")
        self.btn_back.setFixedSize(40, 40)
        self.btn_back.clicked.connect(self._on_back_clicked)
        layout.addWidget(self.btn_back)
        
        self.btn_forward = QPushButton("▶")
        self.btn_forward.setToolTip("前进")
        self.btn_forward.setProperty("class", "nav")
        self.btn_forward.setFixedSize(40, 40)
        self.btn_forward.clicked.connect(self._on_forward_clicked)
        self.btn_forward.setEnabled(False)
        layout.addWidget(self.btn_forward)
        
        self.btn_history = QPushButton("☰")
        self.btn_history.setToolTip("历史记录")
        self.btn_history.setProperty("class", "nav")
        self.btn_history.setFixedSize(40, 40)
        self.btn_history.clicked.connect(self._show_history_menu)
        layout.addWidget(self.btn_history)
        
        separator1 = QFrame()
        separator1.setFrameShape(QFrame.VLine)
        separator1.setProperty("class", "separator")
        separator1.setFixedWidth(1)
        layout.addWidget(separator1)
        
        self.path_label = QLabel("📍 路径:")
        self.path_label.setStyleSheet("font-size: 13px;")
        layout.addWidget(self.path_label)
        
        self.path_combo = QComboBox()
        self.path_combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.path_combo.setEditable(True)
        self.path_combo.setMinimumContentsLength(30)
        self.path_combo.activated.connect(self._on_path_selected)
        self.path_combo.lineEdit().returnPressed.connect(self._on_path_edited)
        layout.addWidget(self.path_combo)
        
        self.btn_go = QPushButton("前往")
        self.btn_go.setToolTip("跳转到输入的路径")
        self.btn_go.setProperty("class", "primary")
        self.btn_go.clicked.connect(self._on_go_clicked)
        layout.addWidget(self.btn_go)
        
        separator2 = QFrame()
        separator2.setFrameShape(QFrame.VLine)
        separator2.setProperty("class", "separator")
        separator2.setFixedWidth(1)
        layout.addWidget(separator2)
        
        self.btn_home = QPushButton("🏠 主目录")
        self.btn_home.setToolTip("跳转到用户主目录")
        self.btn_home.clicked.connect(self._on_home_clicked)
        layout.addWidget(self.btn_home)
        
        self.btn_root = QPushButton("/ 根目录")
        self.btn_root.setToolTip("跳转到根目录")
        self.btn_root.clicked.connect(self._on_root_clicked)
        layout.addWidget(self.btn_root)
        
        self._update_navigation_buttons()
        
    def set_path(self, path: str, add_to_history: bool = True):
        if not path:
            path = "/"
        
        path = path.rstrip('/') or '/'
        self.current_path = path
        
        if add_to_history:
            if self.history_index < len(self.history) - 1:
                self.history = self.history[:self.history_index + 1]
            
            if self.history and self.history[-1] == path:
                pass
            else:
                self.history.append(path)
                if len(self.history) > self.max_history:
                    self.history.pop(0)
                self.history_index = len(self.history) - 1
        
        self._update_path_display()
        self._update_navigation_buttons()
        
    def get_path(self) -> str:
        return self.current_path
    
    def get_parent_path(self) -> str:
        if self.current_path == "/":
            return "/"
        parts = self.current_path.rstrip('/').split('/')
        if len(parts) <= 1:
            return "/"
        return '/'.join(parts[:-1]) or "/"
    
    def _update_path_display(self):
        self.path_combo.setCurrentText(self.current_path)
        
        current_index = self.path_combo.findText(self.current_path)
        if current_index == -1:
            self.path_combo.insertItem(0, self.current_path)
            self.path_combo.setCurrentIndex(0)
        else:
            self.path_combo.setCurrentIndex(current_index)
        
        count = self.path_combo.count()
        if count > 20:
            for i in range(count - 1, 19, -1):
                self.path_combo.removeItem(i)
    
    def _update_navigation_buttons(self):
        self.btn_back.setEnabled(self.history_index > 0 or self.current_path != "/")
        self.btn_forward.setEnabled(self.history_index < len(self.history) - 1)
        
        is_root = self.current_path == "/"
        self.btn_back.setToolTip("返回上级目录" if not is_root else "已经是根目录")
    
    def _on_back_clicked(self):
        if self.history_index > 0:
            self.history_index -= 1
            path = self.history[self.history_index]
            self.set_path(path, add_to_history=False)
            self.signals.path_changed.emit(path)
        elif self.current_path != "/":
            parent = self.get_parent_path()
            self.signals.navigate_up.emit()
    
    def _on_forward_clicked(self):
        if self.history_index < len(self.history) - 1:
            self.history_index += 1
            path = self.history[self.history_index]
            self.set_path(path, add_to_history=False)
            self.signals.path_changed.emit(path)
    
    def _on_path_selected(self, index):
        path = self.path_combo.itemText(index)
        if path and path != self.current_path:
            self.set_path(path)
            self.signals.path_changed.emit(path)
    
    def _on_path_edited(self):
        path = self.path_combo.currentText().strip()
        if path and path != self.current_path:
            self.set_path(path)
            self.signals.path_changed.emit(path)
    
    def _on_go_clicked(self):
        self._on_path_edited()
    
    def _on_home_clicked(self):
        self.signals.path_changed.emit("__HOME__")
    
    def _on_root_clicked(self):
        self.set_path("/")
        self.signals.path_changed.emit("/")
    
    def _show_history_menu(self):
        menu = QMenu(self)
        
        if not self.history:
            action = QAction("📭 无历史记录", menu)
            action.setEnabled(False)
            menu.addAction(action)
        else:
            title_action = QAction("📜 最近访问", menu)
            title_action.setEnabled(False)
            menu.addAction(title_action)
            menu.addSeparator()
            
            for i, path in enumerate(reversed(self.history[-15:])):
                display_path = path
                if len(display_path) > 50:
                    display_path = "..." + display_path[-47:]
                
                action = QAction(display_path, menu)
                action.setData(path)
                action.triggered.connect(lambda checked, p=path: self._on_history_item_clicked(p))
                menu.addAction(action)
        
        menu.exec_(self.btn_history.mapToGlobal(self.btn_history.rect().bottomLeft()))
    
    def _on_history_item_clicked(self, path):
        if path != self.current_path:
            index = self.history.index(path) if path in self.history else -1
            if index >= 0:
                self.history_index = index
                self.set_path(path, add_to_history=False)
                self.signals.path_changed.emit(path)
    
    def add_quick_path(self, path: str, name: str = None):
        if not name:
            name = path
        self.path_combo.addItem(name, path)
    
    def set_home_path(self, path: str):
        self._home_path = path
        self.btn_home.setToolTip(f"跳转到主目录: {path}")
