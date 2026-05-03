from typing import Optional
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTextEdit, 
    QLineEdit, QPushButton, QLabel, QSplitter,
    QGroupBox, QComboBox, QCheckBox, QMessageBox
)
from PyQt5.QtCore import Qt, pyqtSignal, QObject, QTimer, QThread
from PyQt5.QtGui import QFont, QTextCursor, QColor


class CommandExecuteThread(QThread):
    def __init__(self, ssh_client, command: str):
        super().__init__()
        self.ssh_client = ssh_client
        self.command = command
        self.signals = WorkerSignals()
        
    def run(self):
        try:
            output, error, return_code = self.ssh_client.execute_command(self.command)
            self.signals.finished.emit({
                'output': output,
                'error': error,
                'return_code': return_code,
                'command': self.command
            })
        except Exception as e:
            self.signals.error.emit(str(e))


class WorkerSignals(QObject):
    finished = pyqtSignal(object)
    error = pyqtSignal(str)
    progress = pyqtSignal(int, str)


class CommandSenderSignals(QObject):
    command_executed = pyqtSignal(str, str, str, int)


class CommandSender(QWidget):
    def __init__(self, ssh_client=None, parent=None):
        super().__init__(parent)
        self.ssh_client = ssh_client
        self.signals = CommandSenderSignals()
        self.current_path = "/"
        self.command_history = []
        self.history_index = -1
        self.exec_thread: Optional[QThread] = None
        self._is_executing = False
        
        self._setup_ui()
        self._apply_fluent_style()
        
    def _apply_fluent_style(self):
        self.setStyleSheet("""
            CommandSender {
                background-color: #ffffff;
            }
            
            QLabel {
                color: #374151;
                font-weight: 500;
            }
            
            QPushButton {
                background-color: #ffffff;
                color: #374151;
                border: 1px solid #d1d5db;
                padding: 8px 16px;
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
            
            QLineEdit {
                padding: 10px 14px;
                border: 1px solid #d1d5db;
                border-radius: 8px;
                background-color: #ffffff;
                color: #1f2937;
                font-family: "SF Mono", Monaco, "Fira Code", Consolas, monospace;
            }
            QLineEdit:focus {
                border: 2px solid #3b82f6;
                background-color: #ffffff;
            }
            QLineEdit:disabled {
                background-color: #f9fafb;
                color: #9ca3af;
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
            
            QTextEdit {
                border: 1px solid #e5e7eb;
                border-radius: 8px;
                background-color: #f9fafb;
                color: #1f2937;
                font-family: "SF Mono", Monaco, "Fira Code", Consolas, monospace;
                font-size: 12px;
            }
            QTextEdit:focus {
                border: 1px solid #d1d5db;
            }
        """)
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)
        
        header_layout = QHBoxLayout()
        header_layout.setSpacing(8)
        
        path_label = QLabel("📍")
        path_label.setStyleSheet("font-size: 16px;")
        header_layout.addWidget(path_label)
        
        path_text_label = QLabel("当前路径:")
        header_layout.addWidget(path_text_label)
        
        self.path_display = QLabel("/")
        self.path_display.setStyleSheet("""
            background-color: #f9fafb;
            border: 1px solid #e5e7eb;
            border-radius: 8px;
            padding: 8px 12px;
            color: #374151;
            font-weight: 500;
        """)
        header_layout.addWidget(self.path_display, 1)
        
        self.quick_commands = QComboBox()
        self.quick_commands.setMinimumWidth(140)
        self._populate_quick_commands()
        self.quick_commands.activated.connect(self._on_quick_command_selected)
        header_layout.addWidget(self.quick_commands)
        
        self.btn_clear = QPushButton("🗑️ 清空")
        self.btn_clear.clicked.connect(self._on_clear_clicked)
        header_layout.addWidget(self.btn_clear)
        
        layout.addLayout(header_layout)
        
        self.output_text = QTextEdit()
        self.output_text.setReadOnly(True)
        self.output_text.setFont(QFont("SF Mono", 12))
        self.output_text.setPlaceholderText("命令输出将显示在这里...")
        layout.addWidget(self.output_text, 1)
        
        input_layout = QHBoxLayout()
        input_layout.setSpacing(8)
        
        prompt_label = QLabel("❯")
        prompt_label.setStyleSheet("""
            color: #22c55e;
            font-weight: bold;
            font-size: 16px;
            padding: 0 4px;
        """)
        input_layout.addWidget(prompt_label)
        
        self.command_input = QLineEdit()
        self.command_input.setFont(QFont("SF Mono", 12))
        self.command_input.setPlaceholderText("输入命令... (按Enter执行, ↑↓浏览历史)")
        self.command_input.returnPressed.connect(self._execute_current_command)
        self.command_input.installEventFilter(self)
        input_layout.addWidget(self.command_input, 1)
        
        self.btn_execute = QPushButton("▶ 执行")
        self.btn_execute.setProperty("class", "primary")
        self.btn_execute.clicked.connect(self._execute_current_command)
        input_layout.addWidget(self.btn_execute)
        
        layout.addLayout(input_layout)
        
        self.setMinimumHeight(200)
        
    def _populate_quick_commands(self):
        quick_cmds = [
            ("⚡ 常用命令", ""),
            ("📄 列出文件", "ls -la"),
            ("💾 磁盘使用", "df -h"),
            ("📊 目录大小", "du -sh ."),
            ("🧠 内存使用", "free -h"),
            ("🖥️ 系统信息", "uname -a"),
            ("🌐 网络连接", "netstat -tuln"),
            ("⚙️  查看进程", "ps aux"),
            ("🔧 CPU信息", "cat /proc/cpuinfo | head -20"),
        ]
        
        for name, cmd in quick_cmds:
            self.quick_commands.addItem(name, cmd)
    
    def _on_quick_command_selected(self, index):
        cmd = self.quick_commands.currentData()
        if cmd:
            self.command_input.setText(cmd)
            self.command_input.setFocus()
    
    def set_ssh_client(self, ssh_client):
        self.ssh_client = ssh_client
    
    def set_current_path(self, path: str):
        self.current_path = path
        self.path_display.setText(path)
        
    def get_current_path(self) -> str:
        return self.current_path
    
    def _execute_current_command(self):
        if self._is_executing:
            return
            
        command = self.command_input.text().strip()
        if not command:
            return
        
        self.command_input.clear()
        
        if command:
            self.command_history.append(command)
            self.history_index = len(self.command_history)
        
        self._execute_command(command)
    
    def _execute_command(self, command: str):
        if not self.ssh_client or not self.ssh_client.connected:
            self._append_output("❌ 错误: 未连接到服务器", "error")
            return
        
        if self._is_executing:
            self._append_output("⏳ 正在执行上一个命令，请等待...", "warning")
            return
        
        self._is_executing = True
        self.command_input.setEnabled(False)
        self.btn_execute.setEnabled(False)
        self.btn_execute.setText("⏳ 执行中...")
        
        full_command = f"cd {self._escape_path(self.current_path)} && {command}"
        
        self._append_output(f"❯ {command}", "command")
        
        if self.exec_thread and self.exec_thread.isRunning():
            self.exec_thread.terminate()
            self.exec_thread.wait()
        
        self.exec_thread = CommandExecuteThread(self.ssh_client, full_command)
        self.exec_thread.signals.finished.connect(self._on_command_finished)
        self.exec_thread.signals.error.connect(self._on_command_error)
        self.exec_thread.start()
    
    def _on_command_finished(self, result):
        output = result.get('output', '')
        error = result.get('error', '')
        return_code = result.get('return_code', 0)
        original_command = result.get('command', '')
        
        if output:
            self._append_output(output, "output")
        if error:
            self._append_output(error, "error")
        
        if return_code != 0:
            self._append_output(f"⚠️  命令执行返回码: {return_code}", "warning")
        
        self.signals.command_executed.emit(original_command, output, error, return_code)
        
        self._reset_execution_state()
    
    def _on_command_error(self, error_msg):
        self._append_output(f"❌ 执行错误: {error_msg}", "error")
        self._reset_execution_state()
    
    def _reset_execution_state(self):
        self._is_executing = False
        self.command_input.setEnabled(True)
        self.btn_execute.setEnabled(True)
        self.btn_execute.setText("▶ 执行")
        self.command_input.setFocus()
    
    def _escape_path(self, path: str) -> str:
        return path.replace("'", "'\\''")
    
    def _append_output(self, text: str, text_type: str = "output"):
        cursor = self.output_text.textCursor()
        cursor.movePosition(QTextCursor.End)
        
        if text_type == "command":
            color = "#22c55e"
        elif text_type == "error":
            color = "#ef4444"
        elif text_type == "warning":
            color = "#f59e0b"
        else:
            color = "#374151"
        
        formatted_text = text
        if not formatted_text.endswith("\n"):
            formatted_text += "\n"
        
        cursor.insertHtml(f'<span style="color: {color};">{self._escape_html(formatted_text)}</span>')
        
        self.output_text.verticalScrollBar().setValue(
            self.output_text.verticalScrollBar().maximum()
        )
    
    def _escape_html(self, text: str) -> str:
        return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    
    def _on_clear_clicked(self):
        self.output_text.clear()
    
    def eventFilter(self, obj, event):
        if obj == self.command_input and event.type() == event.KeyPress:
            if event.key() == Qt.Key_Up:
                self._browse_history(-1)
                return True
            elif event.key() == Qt.Key_Down:
                self._browse_history(1)
                return True
            elif event.key() == Qt.Key_C and event.modifiers() == Qt.ControlModifier:
                if self._is_executing and self.exec_thread:
                    self.exec_thread.terminate()
                    self.exec_thread.wait()
                    self._append_output("\n⚠️  命令已取消", "warning")
                    self._reset_execution_state()
                return True
        return super().eventFilter(obj, event)
    
    def _browse_history(self, direction: int):
        if not self.command_history:
            return
        
        new_index = self.history_index + direction
        
        if 0 <= new_index < len(self.command_history):
            self.history_index = new_index
            self.command_input.setText(self.command_history[new_index])
        elif new_index < 0:
            self.history_index = -1
            self.command_input.clear()
        elif new_index >= len(self.command_history):
            self.history_index = len(self.command_history)
            self.command_input.clear()
