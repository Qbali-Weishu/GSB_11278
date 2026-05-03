import os
from typing import Optional, Dict, Any, List
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QLineEdit, QTreeWidget, QTreeWidgetItem,
    QSplitter, QMenu, QAction, QMessageBox, QFileDialog,
    QProgressBar, QStatusBar, QToolBar, QWidget, QFrame,
    QSizePolicy, QInputDialog
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QObject, QTimer
from PyQt5.QtGui import QFont, QColor, QBrush, QIcon, QCursor


class WorkerSignals(QObject):
    finished = pyqtSignal(object)
    error = pyqtSignal(str)
    progress = pyqtSignal(int, int, str)


class DirectoryLoaderThread(QThread):
    def __init__(self, ssh_client, path: str):
        super().__init__()
        self.ssh_client = ssh_client
        self.path = path
        self.signals = WorkerSignals()
        self._is_cancelled = False
        
    def run(self):
        try:
            items = self.ssh_client.list_directory(self.path)
            result = []
            dirs = []
            files = []
            
            total_items = len(items)
            processed = 0
            
            for item in items:
                if self._is_cancelled:
                    break
                    
                if item['is_dir']:
                    processed += 1
                    self.signals.progress.emit(processed, total_items, f"正在计算: {item['name']}")
                    item['size'] = self.ssh_client.get_directory_size(item['path'])
                    dirs.append(item)
                else:
                    files.append(item)
            
            dirs.sort(key=lambda x: x['name'].lower())
            files.sort(key=lambda x: x['name'].lower())
            
            result = dirs + files
            self.signals.finished.emit(result)
        except Exception as e:
            self.signals.error.emit(str(e))
    
    def cancel(self):
        self._is_cancelled = True


class FileTransferThread(QThread):
    def __init__(self, ssh_client, local_path: str, remote_path: str, is_download: bool):
        super().__init__()
        self.ssh_client = ssh_client
        self.local_path = local_path
        self.remote_path = remote_path
        self.is_download = is_download
        self.signals = WorkerSignals()
        self._is_cancelled = False
        
    def run(self):
        try:
            if self.is_download:
                success = self.ssh_client.download_file(self.remote_path, self.local_path)
            else:
                success = self.ssh_client.upload_file(self.local_path, self.remote_path)
            
            if success:
                self.signals.finished.emit({
                    'success': True,
                    'is_download': self.is_download,
                    'local_path': self.local_path,
                    'remote_path': self.remote_path
                })
            else:
                self.signals.error.emit("传输失败")
        except Exception as e:
            self.signals.error.emit(str(e))


def _escape_for_shell(s: str) -> str:
    return s.replace("'", "'\\''")


class FileBrowserWindow(QDialog):
    def __init__(self, ssh_client, initial_path: str = "/", parent=None):
        super().__init__(parent)
        self.ssh_client = ssh_client
        self.current_path = initial_path
        self.history: List[str] = [initial_path]
        self.history_index = 0
        self.loader_thread: Optional[QThread] = None
        self.transfer_thread: Optional[QThread] = None
        
        self._setup_ui()
        self._connect_signals()
        
        self.setWindowTitle(f"文件浏览器 - {initial_path}")
        self.setMinimumSize(900, 600)
        self.resize(1000, 700)
        
        QTimer.singleShot(100, self._load_current_directory)
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        toolbar = QWidget()
        toolbar.setStyleSheet("""
            QWidget {
                background-color: #f8f9fa;
                border-bottom: 1px solid #e9ecef;
            }
        """)
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(10, 8, 10, 8)
        toolbar_layout.setSpacing(8)
        
        self.btn_back = QPushButton("◀")
        self.btn_back.setToolTip("返回")
        self.btn_back.setFixedSize(36, 36)
        self.btn_back.setEnabled(False)
        toolbar_layout.addWidget(self.btn_back)
        
        self.btn_forward = QPushButton("▶")
        self.btn_forward.setToolTip("前进")
        self.btn_forward.setFixedSize(36, 36)
        self.btn_forward.setEnabled(False)
        toolbar_layout.addWidget(self.btn_forward)
        
        self.btn_up = QPushButton("⬆")
        self.btn_up.setToolTip("上级目录")
        self.btn_up.setFixedSize(36, 36)
        toolbar_layout.addWidget(self.btn_up)
        
        self.btn_home = QPushButton("🏠")
        self.btn_home.setToolTip("主目录")
        self.btn_home.setFixedSize(36, 36)
        toolbar_layout.addWidget(self.btn_home)
        
        self.btn_root = QPushButton("/")
        self.btn_root.setToolTip("根目录")
        self.btn_root.setFixedSize(36, 36)
        toolbar_layout.addWidget(self.btn_root)
        
        separator1 = QFrame()
        separator1.setFrameShape(QFrame.VLine)
        separator1.setFixedWidth(1)
        separator1.setStyleSheet("background-color: #dee2e6;")
        toolbar_layout.addWidget(separator1)
        
        path_label = QLabel("路径:")
        path_label.setStyleSheet("color: #495057; font-weight: 500;")
        toolbar_layout.addWidget(path_label)
        
        self.path_edit = QLineEdit()
        self.path_edit.setText(self.current_path)
        self.path_edit.setStyleSheet("""
            QLineEdit {
                padding: 8px 12px;
                border: 1px solid #dee2e6;
                border-radius: 6px;
                background-color: white;
                font-size: 13px;
            }
            QLineEdit:focus {
                border: 2px solid #4dabf7;
            }
        """)
        toolbar_layout.addWidget(self.path_edit, 1)
        
        self.btn_go = QPushButton("前往")
        self.btn_go.setToolTip("跳转到输入的路径")
        self.btn_go.setStyleSheet("""
            QPushButton {
                padding: 8px 16px;
                background-color: #4dabf7;
                color: white;
                border: none;
                border-radius: 6px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #339af0;
            }
            QPushButton:pressed {
                background-color: #228be6;
            }
        """)
        toolbar_layout.addWidget(self.btn_go)
        
        separator2 = QFrame()
        separator2.setFrameShape(QFrame.VLine)
        separator2.setFixedWidth(1)
        separator2.setStyleSheet("background-color: #dee2e6;")
        toolbar_layout.addWidget(separator2)
        
        self.btn_upload = QPushButton("📤 上传")
        self.btn_upload.setToolTip("上传文件")
        self.btn_upload.setStyleSheet("""
            QPushButton {
                padding: 8px 16px;
                background-color: #51cf66;
                color: white;
                border: none;
                border-radius: 6px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #40c057;
            }
            QPushButton:pressed {
                background-color: #37b24d;
            }
        """)
        toolbar_layout.addWidget(self.btn_upload)
        
        self.btn_refresh = QPushButton("🔄")
        self.btn_refresh.setToolTip("刷新")
        self.btn_refresh.setFixedSize(36, 36)
        toolbar_layout.addWidget(self.btn_refresh)
        
        layout.addWidget(toolbar)
        
        content_splitter = QSplitter(Qt.Horizontal)
        
        self.file_tree = QTreeWidget()
        self.file_tree.setHeaderLabels(["名称", "大小", "类型", "修改时间"])
        self.file_tree.setColumnWidth(0, 300)
        self.file_tree.setColumnWidth(1, 100)
        self.file_tree.setColumnWidth(2, 100)
        self.file_tree.setColumnWidth(3, 150)
        self.file_tree.setRootIsDecorated(False)
        self.file_tree.setAlternatingRowColors(True)
        self.file_tree.setSelectionMode(QTreeWidget.ExtendedSelection)
        self.file_tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.file_tree.setStyleSheet("""
            QTreeWidget {
                border: none;
                background-color: white;
                alternate-background-color: #f8f9fa;
            }
            QTreeWidget::item {
                padding: 4px;
            }
            QTreeWidget::item:selected {
                background-color: #e7f5ff;
                color: #1864ab;
            }
            QHeaderView::section {
                background-color: #f1f3f5;
                padding: 8px;
                border: none;
                border-bottom: 1px solid #dee2e6;
                font-weight: 500;
                color: #495057;
            }
        """)
        content_splitter.addWidget(self.file_tree)
        
        content_splitter.setSizes([700, 0])
        
        layout.addWidget(content_splitter, 1)
        
        status_widget = QWidget()
        status_widget.setStyleSheet("""
            QWidget {
                background-color: #f8f9fa;
                border-top: 1px solid #e9ecef;
            }
        """)
        status_layout = QHBoxLayout(status_widget)
        status_layout.setContentsMargins(10, 8, 10, 8)
        
        self.status_label = QLabel("就绪")
        self.status_label.setStyleSheet("color: #6c757d;")
        status_layout.addWidget(self.status_label)
        
        status_layout.addStretch()
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedWidth(200)
        self.progress_bar.setVisible(False)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                border: 1px solid #dee2e6;
                border-radius: 4px;
                text-align: center;
            }
            QProgressBar::chunk {
                background-color: #4dabf7;
                border-radius: 3px;
            }
        """)
        status_layout.addWidget(self.progress_bar)
        
        self.item_count_label = QLabel("0 个项目")
        self.item_count_label.setStyleSheet("color: #6c757d;")
        status_layout.addWidget(self.item_count_label)
        
        layout.addWidget(status_widget)
        
    def _connect_signals(self):
        self.btn_back.clicked.connect(self._on_back_clicked)
        self.btn_forward.clicked.connect(self._on_forward_clicked)
        self.btn_up.clicked.connect(self._on_up_clicked)
        self.btn_home.clicked.connect(self._on_home_clicked)
        self.btn_root.clicked.connect(self._on_root_clicked)
        self.btn_go.clicked.connect(self._on_go_clicked)
        self.path_edit.returnPressed.connect(self._on_go_clicked)
        self.btn_upload.clicked.connect(self._on_upload_clicked)
        self.btn_refresh.clicked.connect(self._load_current_directory)
        
        self.file_tree.itemDoubleClicked.connect(self._on_item_double_clicked)
        self.file_tree.customContextMenuRequested.connect(self._show_context_menu)
        
    def _format_size(self, size: int) -> str:
        if size < 0:
            return "-"
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024.0:
                return f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{size:.1f} PB"
    
    def _load_current_directory(self):
        if not self.ssh_client or not self.ssh_client.connected:
            return
        
        self.status_label.setText(f"正在加载: {self.current_path} ...")
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)
        self.file_tree.setEnabled(False)
        
        self.path_edit.setText(self.current_path)
        self.setWindowTitle(f"文件浏览器 - {self.current_path}")
        
        if self.loader_thread and self.loader_thread.isRunning():
            self.loader_thread.terminate()
            self.loader_thread.wait()
        
        self.loader_thread = DirectoryLoaderThread(self.ssh_client, self.current_path)
        self.loader_thread.signals.finished.connect(self._on_directory_loaded)
        self.loader_thread.signals.error.connect(self._on_load_error)
        self.loader_thread.start()
        
    def _on_directory_loaded(self, items):
        self.file_tree.clear()
        
        for item in items:
            tree_item = QTreeWidgetItem(self.file_tree)
            tree_item.setText(0, item['name'])
            tree_item.setData(0, Qt.UserRole, item)
            
            if item['is_dir']:
                tree_item.setText(1, self._format_size(item['size']))
                tree_item.setText(2, "文件夹")
                tree_item.setIcon(0, QIcon())
            else:
                tree_item.setText(1, self._format_size(item['size']))
                tree_item.setText(2, "文件")
                tree_item.setIcon(0, QIcon())
            
            tree_item.setText(3, "-")
        
        self.item_count_label.setText(f"{len(items)} 个项目")
        self.status_label.setText("就绪")
        self.progress_bar.setVisible(False)
        self.file_tree.setEnabled(True)
        
        self._update_navigation_buttons()
        
    def _on_load_error(self, error_msg):
        self.status_label.setText(f"加载失败: {error_msg}")
        self.progress_bar.setVisible(False)
        self.file_tree.setEnabled(True)
        QMessageBox.warning(self, "加载失败", f"无法加载目录:\n{error_msg}")
        
    def _update_navigation_buttons(self):
        self.btn_back.setEnabled(self.history_index > 0)
        self.btn_forward.setEnabled(self.history_index < len(self.history) - 1)
        
        is_root = self.current_path == "/"
        self.btn_up.setEnabled(not is_root)
        
    def _navigate_to(self, path: str, add_to_history: bool = True):
        if not path:
            path = "/"
        
        path = path.rstrip('/') or '/'
        
        if path == self.current_path:
            return
        
        if add_to_history:
            if self.history_index < len(self.history) - 1:
                self.history = self.history[:self.history_index + 1]
            
            self.history.append(path)
            self.history_index = len(self.history) - 1
        
        self.current_path = path
        self._load_current_directory()
        
    def _on_item_double_clicked(self, item, column):
        data = item.data(0, Qt.UserRole)
        if data and data.get('is_dir', False):
            self._navigate_to(data['path'])
            
    def _on_back_clicked(self):
        if self.history_index > 0:
            self.history_index -= 1
            path = self.history[self.history_index]
            self._navigate_to(path, add_to_history=False)
            
    def _on_forward_clicked(self):
        if self.history_index < len(self.history) - 1:
            self.history_index += 1
            path = self.history[self.history_index]
            self._navigate_to(path, add_to_history=False)
            
    def _on_up_clicked(self):
        if self.current_path == "/":
            return
        
        parts = self.current_path.rstrip('/').split('/')
        if len(parts) <= 1:
            parent = "/"
        else:
            parent = '/'.join(parts[:-1]) or "/"
        
        self._navigate_to(parent)
        
    def _on_home_clicked(self):
        home_dir = self.ssh_client.get_home_directory() if self.ssh_client else "/home/ubuntu"
        self._navigate_to(home_dir)
        
    def _on_root_clicked(self):
        self._navigate_to("/")
        
    def _on_go_clicked(self):
        path = self.path_edit.text().strip()
        if path:
            self._navigate_to(path)
            
    def _show_context_menu(self, pos):
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: white;
                border: 1px solid #dee2e6;
                border-radius: 8px;
                padding: 4px;
            }
            QMenu::item {
                padding: 8px 20px;
                border-radius: 4px;
            }
            QMenu::item:selected {
                background-color: #e7f5ff;
                color: #1864ab;
            }
            QMenu::separator {
                height: 1px;
                background-color: #dee2e6;
                margin: 4px 8px;
            }
        """)
        
        current_item = self.file_tree.itemAt(pos)
        selected_items = self.file_tree.selectedItems()
        
        if current_item:
            data = current_item.data(0, Qt.UserRole)
            is_dir = data.get('is_dir', False) if data else False
            
            open_action = QAction("📂 打开" if is_dir else "📄 打开", self)
            open_action.triggered.connect(lambda: self._open_item(current_item))
            menu.addAction(open_action)
            
            menu.addSeparator()
            
            if not is_dir:
                download_action = QAction("📥 下载", self)
                download_action.triggered.connect(lambda: self._download_item(current_item))
                menu.addAction(download_action)
            
            if is_dir:
                open_in_treemap_action = QAction("📊 在树状图中查看", self)
                open_in_treemap_action.triggered.connect(lambda: self._open_in_treemap(data))
                menu.addAction(open_in_treemap_action)
            
            menu.addSeparator()
            
            rename_action = QAction("✏️ 重命名", self)
            rename_action.triggered.connect(lambda: self._rename_item(current_item))
            menu.addAction(rename_action)
            
            delete_action = QAction("🗑️ 删除", self)
            delete_action.triggered.connect(lambda: self._delete_selected_items())
            menu.addAction(delete_action)
        
        else:
            menu.addSeparator()
            
            new_folder_action = QAction("📁 新建文件夹", self)
            new_folder_action.triggered.connect(self._create_new_folder)
            menu.addAction(new_folder_action)
            
            upload_action = QAction("📤 上传文件", self)
            upload_action.triggered.connect(self._on_upload_clicked)
            menu.addAction(upload_action)
            
            menu.addSeparator()
            
            refresh_action = QAction("🔄 刷新", self)
            refresh_action.triggered.connect(self._load_current_directory)
            menu.addAction(refresh_action)
        
        menu.exec_(self.file_tree.viewport().mapToGlobal(pos))
        
    def _open_item(self, item):
        data = item.data(0, Qt.UserRole)
        if data and data.get('is_dir', False):
            self._navigate_to(data['path'])
        else:
            QMessageBox.information(self, "提示", "文件预览功能开发中，您可以下载文件后查看。")
            
    def _download_item(self, item):
        data = item.data(0, Qt.UserRole)
        if not data:
            return
        
        file_name = data.get('name', 'file')
        remote_path = data.get('path')
        
        local_path, _ = QFileDialog.getSaveFileName(
            self,
            "保存文件",
            file_name,
            "所有文件 (*)"
        )
        
        if not local_path:
            return
        
        self._start_transfer(local_path, remote_path, is_download=True)
        
    def _start_transfer(self, local_path: str, remote_path: str, is_download: bool):
        if self.transfer_thread and self.transfer_thread.isRunning():
            QMessageBox.warning(self, "提示", "当前有文件正在传输，请等待完成")
            return
        
        self.status_label.setText(f"正在{'下载' if is_download else '上传'}文件...")
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)
        
        self.transfer_thread = FileTransferThread(
            self.ssh_client, local_path, remote_path, is_download
        )
        self.transfer_thread.signals.finished.connect(self._on_transfer_finished)
        self.transfer_thread.signals.error.connect(self._on_transfer_error)
        self.transfer_thread.start()
        
    def _on_transfer_finished(self, result):
        is_download = result.get('is_download', False)
        local_path = result.get('local_path', '')
        remote_path = result.get('remote_path', '')
        
        self.status_label.setText(f"{'下载' if is_download else '上传'}完成")
        self.progress_bar.setVisible(False)
        
        QMessageBox.information(
            self,
            "传输完成",
            f"{'下载' if is_download else '上传'}成功!\n\n"
            f"本地: {local_path}\n"
            f"远程: {remote_path}"
        )
        
        if not is_download:
            self._load_current_directory()
            
    def _on_transfer_error(self, error_msg):
        self.status_label.setText(f"传输失败: {error_msg}")
        self.progress_bar.setVisible(False)
        QMessageBox.critical(self, "传输失败", error_msg)
        
    def _on_upload_clicked(self):
        local_path, _ = QFileDialog.getOpenFileName(
            self,
            "选择文件上传",
            "",
            "所有文件 (*)"
        )
        
        if not local_path:
            return
        
        file_name = os.path.basename(local_path)
        remote_path = self.current_path.rstrip('/') + '/' + file_name
        
        self._start_transfer(local_path, remote_path, is_download=False)
        
    def _open_in_treemap(self, data):
        if data:
            self.selected_path_for_treemap = data.get('path')
            self.accept()
            
    def _rename_item(self, item):
        data = item.data(0, Qt.UserRole)
        if not data:
            return
        
        old_name = data.get('name', '')
        new_name, ok = QInputDialog.getText(
            self,
            "重命名",
            "输入新名称:",
            QLineEdit.Normal,
            old_name
        )
        
        if ok and new_name and new_name != old_name:
            old_path = data.get('path')
            parent_path = '/'.join(old_path.rstrip('/').split('/')[:-1]) or "/"
            new_path = parent_path.rstrip('/') + '/' + new_name
            
            command = f"mv '{_escape_for_shell(old_path)}' '{_escape_for_shell(new_path)}'"
            output, error, code = self.ssh_client.execute_command(command)
            
            if code == 0:
                self._load_current_directory()
            else:
                QMessageBox.warning(self, "重命名失败", error or "未知错误")
                
    def _delete_selected_items(self):
        selected_items = self.file_tree.selectedItems()
        if not selected_items:
            return
        
        count = len(selected_items)
        reply = QMessageBox.question(
            self,
            "确认删除",
            f"确定要删除选中的 {count} 个项目吗？\n此操作不可恢复！",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if reply != QMessageBox.Yes:
            return
        
        for item in selected_items:
            data = item.data(0, Qt.UserRole)
            if data:
                path = data.get('path')
                is_dir = data.get('is_dir', False)
                
                if is_dir:
                    command = f"rm -rf '{_escape_for_shell(path)}'"
                else:
                    command = f"rm -f '{_escape_for_shell(path)}'"
                
                self.ssh_client.execute_command(command)
        
        self._load_current_directory()
        
    def _create_new_folder(self):
        folder_name, ok = QInputDialog.getText(
            self,
            "新建文件夹",
            "输入文件夹名称:",
            QLineEdit.Normal,
            "新建文件夹"
        )
        
        if ok and folder_name:
            new_path = self.current_path.rstrip('/') + '/' + folder_name
            command = f"mkdir -p '{_escape_for_shell(new_path)}'"
            output, error, code = self.ssh_client.execute_command(command)
            
            if code == 0:
                self._load_current_directory()
            else:
                QMessageBox.warning(self, "创建失败", error or "未知错误")
                
    def get_selected_path(self) -> Optional[str]:
        return getattr(self, 'selected_path_for_treemap', None)
        
    def closeEvent(self, event):
        if self.loader_thread and self.loader_thread.isRunning():
            self.loader_thread.terminate()
            self.loader_thread.wait()
        if self.transfer_thread and self.transfer_thread.isRunning():
            self.transfer_thread.terminate()
            self.transfer_thread.wait()
        event.accept()
