import sys
import os
from typing import Optional, Dict, Any
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QSplitter, QStatusBar, QToolBar, QMenuBar, QMenu,
    QAction, QMessageBox, QFileDialog, QProgressBar,
    QLabel, QFrame, QSizePolicy, QInputDialog, QApplication
)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QObject
from PyQt5.QtGui import QFont, QIcon, QKeySequence

from ssh_client import SSHClient
from treemap_widget import TreemapView
from path_navigation import PathNavigation
from command_sender import CommandSender


class WorkerSignals(QObject):
    finished = pyqtSignal(object)
    error = pyqtSignal(str)
    progress = pyqtSignal(int, str)


class DiskAnalyzerWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        
        self.ssh_client: Optional[SSHClient] = None
        self.home_path = "/"
        self.current_path = "/"
        self.is_connected = False
        
        self._setup_ui()
        self._setup_menu_bar()
        self._setup_toolbar()
        self._setup_status_bar()
        self._connect_signals()
        
        self.setWindowTitle("磁盘空间分析器 - 未连接")
        self.setMinimumSize(1000, 700)
        self.resize(1200, 800)
        
        QTimer.singleShot(100, self._try_connect)
        
    def _setup_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        self.path_navigation = PathNavigation()
        main_layout.addWidget(self.path_navigation)
        
        splitter = QSplitter(Qt.Vertical)
        
        self.treemap_view = TreemapView()
        splitter.addWidget(self.treemap_view)
        
        self.command_sender = CommandSender()
        splitter.addWidget(self.command_sender)
        
        splitter.setSizes([500, 200])
        
        main_layout.addWidget(splitter)
        
    def _setup_menu_bar(self):
        menubar = self.menuBar()
        
        file_menu = menubar.addMenu("文件(&F)")
        
        connect_action = QAction("连接服务器(&C)", self)
        connect_action.setShortcut(QKeySequence("Ctrl+Shift+C"))
        connect_action.triggered.connect(self._try_connect)
        file_menu.addAction(connect_action)
        
        disconnect_action = QAction("断开连接(&D)", self)
        disconnect_action.setShortcut(QKeySequence("Ctrl+Shift+D"))
        disconnect_action.triggered.connect(self._disconnect)
        file_menu.addAction(disconnect_action)
        
        file_menu.addSeparator()
        
        refresh_action = QAction("刷新(&R)", self)
        refresh_action.setShortcut(QKeySequence("F5"))
        refresh_action.triggered.connect(self._refresh)
        file_menu.addAction(refresh_action)
        
        file_menu.addSeparator()
        
        upload_action = QAction("上传文件(&U)", self)
        upload_action.setShortcut(QKeySequence("Ctrl+U"))
        upload_action.triggered.connect(self._upload_file)
        file_menu.addAction(upload_action)
        
        file_menu.addSeparator()
        
        exit_action = QAction("退出(&X)", self)
        exit_action.setShortcut(QKeySequence("Ctrl+Q"))
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        
        view_menu = menubar.addMenu("视图(&V)")
        
        go_home_action = QAction("前往主目录(&H)", self)
        go_home_action.setShortcut(QKeySequence("Alt+Home"))
        go_home_action.triggered.connect(self._go_home)
        view_menu.addAction(go_home_action)
        
        go_root_action = QAction("前往根目录(&G)", self)
        go_root_action.setShortcut(QKeySequence("Alt+Up"))
        go_root_action.triggered.connect(self._go_root)
        view_menu.addAction(go_root_action)
        
        go_up_action = QAction("返回上级(&U)", self)
        go_up_action.setShortcut(QKeySequence("Backspace"))
        go_up_action.triggered.connect(self._go_up)
        view_menu.addAction(go_up_action)
        
        view_menu.addSeparator()
        
        toggle_command_action = QAction("显示/隐藏命令面板(&T)", self)
        toggle_command_action.setShortcut(QKeySequence("Ctrl+`"))
        toggle_command_action.triggered.connect(self._toggle_command_panel)
        view_menu.addAction(toggle_command_action)
        
        help_menu = menubar.addMenu("帮助(&H)")
        
        about_action = QAction("关于(&A)", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)
        
    def _setup_toolbar(self):
        toolbar = self.addToolBar("主工具栏")
        toolbar.setMovable(False)
        
        self.connect_btn = QAction("🔗 连接", self)
        self.connect_btn.triggered.connect(self._try_connect)
        toolbar.addAction(self.connect_btn)
        
        self.disconnect_btn = QAction("⏹ 断开", self)
        self.disconnect_btn.triggered.connect(self._disconnect)
        self.disconnect_btn.setEnabled(False)
        toolbar.addAction(self.disconnect_btn)
        
        toolbar.addSeparator()
        
        refresh_btn = QAction("🔄 刷新", self)
        refresh_btn.triggered.connect(self._refresh)
        toolbar.addAction(refresh_btn)
        
        toolbar.addSeparator()
        
        home_btn = QAction("🏠 主目录", self)
        home_btn.triggered.connect(self._go_home)
        toolbar.addAction(home_btn)
        
        up_btn = QAction("⬆ 上级", self)
        up_btn.triggered.connect(self._go_up)
        toolbar.addAction(up_btn)
        
        toolbar.addSeparator()
        
        upload_btn = QAction("📤 上传", self)
        upload_btn.triggered.connect(self._upload_file)
        toolbar.addAction(upload_btn)
        
    def _setup_status_bar(self):
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        
        self.connection_status_label = QLabel("状态: 未连接")
        self.connection_status_label.setStyleSheet("color: #e74c3c;")
        self.status_bar.addWidget(self.connection_status_label)
        
        self.status_bar.addPermanentWidget(QLabel(" | "))
        
        self.path_status_label = QLabel("路径: /")
        self.status_bar.addWidget(self.path_status_label)
        
        self.status_bar.addPermanentWidget(QLabel(" | "))
        
        self.size_status_label = QLabel("总大小: 0 B")
        self.status_bar.addWidget(self.size_status_label)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setMaximumWidth(200)
        self.progress_bar.setVisible(False)
        self.status_bar.addPermanentWidget(self.progress_bar)
        
    def _connect_signals(self):
        self.path_navigation.signals.path_changed.connect(self._on_path_changed)
        self.path_navigation.signals.navigate_up.connect(self._go_up)
        
        self.treemap_view.signals.item_double_clicked.connect(self._on_item_double_clicked)
        self.treemap_view.signals.navigate_up.connect(self._go_up)
        self.treemap_view.signals.open_file_manager.connect(self._on_open_file_manager)
        self.treemap_view.signals.transfer_file.connect(self._on_transfer_file)
        self.treemap_view.signals.execute_command.connect(self._on_execute_command)
        
    def _try_connect(self):
        if self.is_connected:
            QMessageBox.information(self, "提示", "已经连接到服务器")
            return
        
        self.status_bar.showMessage("正在连接服务器...")
        self.setEnabled(False)
        QApplication.processEvents()
        
        self.ssh_client = SSHClient()
        
        if self.ssh_client.connect():
            self.is_connected = True
            self._on_connected()
        else:
            self._on_connection_failed()
        
        self.setEnabled(True)
        
    def _on_connected(self):
        self.connection_status_label.setText("状态: 已连接")
        self.connection_status_label.setStyleSheet("color: #27ae60;")
        self.connect_btn.setEnabled(False)
        self.disconnect_btn.setEnabled(True)
        
        self.home_path = self.ssh_client.get_home_directory()
        self.path_navigation.set_home_path(self.home_path)
        self.command_sender.set_ssh_client(self.ssh_client)
        
        self.setWindowTitle(f"磁盘空间分析器 - 已连接到 {self.ssh_client.ssh.get_transport().getpeername()[0]}")
        
        self.status_bar.showMessage(f"已连接到服务器，主目录: {self.home_path}")
        
        self._navigate_to(self.home_path)
        
    def _on_connection_failed(self):
        self.connection_status_label.setText("状态: 连接失败")
        self.connection_status_label.setStyleSheet("color: #e74c3c;")
        self.status_bar.showMessage("连接服务器失败，请检查配置")
        QMessageBox.critical(self, "连接失败", "无法连接到服务器，请检查 .env 配置文件中的主机地址、用户名和密码")
        
    def _disconnect(self):
        if not self.is_connected:
            return
        
        if self.ssh_client:
            self.ssh_client.disconnect()
        
        self.is_connected = False
        self.connection_status_label.setText("状态: 未连接")
        self.connection_status_label.setStyleSheet("color: #e74c3c;")
        self.connect_btn.setEnabled(True)
        self.disconnect_btn.setEnabled(False)
        
        self.setWindowTitle("磁盘空间分析器 - 未连接")
        self.status_bar.showMessage("已断开连接")
        
    def _navigate_to(self, path: str):
        if not self.is_connected or not self.ssh_client:
            return
        
        if path == "__HOME__":
            path = self.home_path
        
        if not self.ssh_client.path_exists(path):
            QMessageBox.warning(self, "路径不存在", f"路径不存在: {path}")
            return
        
        self.current_path = path
        self.path_navigation.set_path(path)
        self.path_status_label.setText(f"路径: {path}")
        self.command_sender.set_current_path(path)
        
        self._load_directory(path)
        
    def _load_directory(self, path: str):
        if not self.is_connected or not self.ssh_client:
            return
        
        self.status_bar.showMessage(f"正在加载目录: {path} ...")
        QApplication.processEvents()
        
        try:
            usage = self.ssh_client.get_directory_usage(path)
            
            if 'error' in usage:
                QMessageBox.warning(self, "加载失败", f"无法加载目录: {usage['error']}")
                self.status_bar.showMessage("加载失败")
                return
            
            self.treemap_view.set_data(usage)
            
            total_size = usage.get('total_size', 0)
            self.size_status_label.setText(f"总大小: {self._format_size(total_size)}")
            
            self.status_bar.showMessage(f"已加载: {path}")
            
        except Exception as e:
            QMessageBox.critical(self, "错误", f"加载目录时发生错误: {str(e)}")
            self.status_bar.showMessage("加载出错")
            
    def _format_size(self, size: int) -> str:
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024.0:
                return f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{size:.1f} PB"
        
    def _on_path_changed(self, path: str):
        self._navigate_to(path)
        
    def _on_item_double_clicked(self, item_data: Dict[str, Any]):
        if item_data.get('is_dir', False):
            path = item_data.get('path')
            if path:
                self._navigate_to(path)
                
    def _go_home(self):
        if self.is_connected:
            self._navigate_to(self.home_path)
            
    def _go_root(self):
        self._navigate_to("/")
        
    def _go_up(self):
        if self.current_path == "/" or self.current_path == self.home_path:
            return
        
        parent = self.path_navigation.get_parent_path()
        if parent:
            self._navigate_to(parent)
            
    def _refresh(self):
        if self.is_connected:
            self._load_directory(self.current_path)
            
    def _toggle_command_panel(self):
        if self.command_sender.isVisible():
            self.command_sender.hide()
        else:
            self.command_sender.show()
            
    def _on_open_file_manager(self, path: str):
        if not self.is_connected:
            return
        
        QMessageBox.information(
            self, 
            "文件管理器", 
            f"当前路径: {path}\n\n"
            f"提示: 你可以使用下方的命令传送器执行文件操作命令，\n"
            f"或使用上传/下载功能传输文件。"
        )
        
    def _on_transfer_file(self, item_data: Dict[str, Any]):
        if not self.is_connected:
            return
        
        is_dir = item_data.get('is_dir', False)
        path = item_data.get('path')
        name = item_data.get('name', 'file')
        
        if is_dir:
            QMessageBox.information(
                self,
                "文件夹传输",
                f"文件夹: {path}\n\n"
                f"提示: 文件夹传输需要使用递归方式。\n"
                f"你可以使用命令传送器执行 'tar' 命令打包后下载。"
            )
        else:
            local_path, _ = QFileDialog.getSaveFileName(
                self,
                "保存文件",
                name,
                "所有文件 (*)"
            )
            
            if local_path and self.ssh_client:
                self.status_bar.showMessage(f"正在下载: {path} ...")
                self.progress_bar.setVisible(True)
                self.progress_bar.setRange(0, 0)
                QApplication.processEvents()
                
                try:
                    if self.ssh_client.download_file(path, local_path):
                        self.status_bar.showMessage(f"下载完成: {local_path}")
                        QMessageBox.information(self, "下载成功", f"文件已保存到:\n{local_path}")
                    else:
                        self.status_bar.showMessage("下载失败")
                        QMessageBox.warning(self, "下载失败", "无法下载文件")
                except Exception as e:
                    QMessageBox.critical(self, "下载错误", str(e))
                finally:
                    self.progress_bar.setVisible(False)
                    
    def _upload_file(self):
        if not self.is_connected:
            QMessageBox.warning(self, "提示", "请先连接到服务器")
            return
        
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
        
        self.status_bar.showMessage(f"正在上传: {file_name} ...")
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)
        QApplication.processEvents()
        
        try:
            if self.ssh_client.upload_file(local_path, remote_path):
                self.status_bar.showMessage(f"上传完成: {remote_path}")
                QMessageBox.information(self, "上传成功", f"文件已上传到:\n{remote_path}")
                self._refresh()
            else:
                self.status_bar.showMessage("上传失败")
                QMessageBox.warning(self, "上传失败", "无法上传文件")
        except Exception as e:
            QMessageBox.critical(self, "上传错误", str(e))
        finally:
            self.progress_bar.setVisible(False)
            
    def _on_execute_command(self, path: str):
        if path:
            self.command_sender.set_current_path(path)
            self.command_sender.command_input.setFocus()
            
    def _show_about(self):
        QMessageBox.about(
            self,
            "关于磁盘空间分析器",
            "<h2>磁盘空间分析器</h2>"
            "<p>版本 1.0</p>"
            "<p>一个功能强大的SSH远程磁盘空间分析工具</p>"
            "<h3>功能特点:</h3>"
            "<ul>"
            "<li>矩形树状图可视化展示磁盘占用</li>"
            "<li>双击目录深入查看</li>"
            "<li>右键菜单操作</li>"
            "<li>文件上传下载</li>"
            "<li>集成命令传送器</li>"
            "<li>路径导航历史</li>"
            "</ul>"
        )
        
    def create_test_file(self, size_mb: int = 100) -> bool:
        if not self.is_connected or not self.ssh_client:
            QMessageBox.warning(self, "提示", "请先连接到服务器")
            return False
        
        test_file = self.home_path.rstrip('/') + '/test_' + str(size_mb) + 'mb_random.bin'
        
        self.status_bar.showMessage(f"正在创建 {size_mb}MB 测试文件...")
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)
        QApplication.processEvents()
        
        try:
            success = self.ssh_client.create_test_file(test_file, size_mb)
            
            if success:
                self.status_bar.showMessage(f"测试文件已创建: {test_file}")
                QMessageBox.information(
                    self,
                    "测试文件创建成功",
                    f"已在主目录创建 {size_mb}MB 随机文件:\n{test_file}\n\n"
                    f"请刷新界面查看磁盘占用情况"
                )
                return True
            else:
                self.status_bar.showMessage("创建测试文件失败")
                QMessageBox.warning(self, "创建失败", "无法创建测试文件")
                return False
        except Exception as e:
            QMessageBox.critical(self, "错误", str(e))
            return False
        finally:
            self.progress_bar.setVisible(False)
            
    def closeEvent(self, event):
        if self.is_connected and self.ssh_client:
            self.ssh_client.disconnect()
        event.accept()
