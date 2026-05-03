from typing import Optional
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTextEdit, 
    QLineEdit, QPushButton, QLabel, QSplitter,
    QGroupBox, QComboBox, QCheckBox, QMessageBox
)
from PyQt5.QtCore import Qt, pyqtSignal, QObject, QTimer
from PyQt5.QtGui import QFont, QTextCursor, QColor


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
        
        self._setup_ui()
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(5)
        
        header_layout = QHBoxLayout()
        
        path_label = QLabel("当前路径:")
        path_label.setFont(QFont("Arial", 10, QFont.Bold))
        header_layout.addWidget(path_label)
        
        self.path_display = QLabel("/")
        self.path_display.setStyleSheet("background-color: #f0f0f0; padding: 5px; border-radius: 3px;")
        header_layout.addWidget(self.path_display, 1)
        
        self.quick_commands = QComboBox()
        self.quick_commands.setMinimumWidth(150)
        self._populate_quick_commands()
        self.quick_commands.activated.connect(self._on_quick_command_selected)
        header_layout.addWidget(self.quick_commands)
        
        self.btn_clear = QPushButton("清空输出")
        self.btn_clear.clicked.connect(self._on_clear_clicked)
        header_layout.addWidget(self.btn_clear)
        
        layout.addLayout(header_layout)
        
        self.output_text = QTextEdit()
        self.output_text.setReadOnly(True)
        self.output_text.setFont(QFont("Monaco", 10))
        self.output_text.setStyleSheet("""
            QTextEdit {
                background-color: #1e1e1e;
                color: #d4d4d4;
                border: 1px solid #333;
            }
        """)
        layout.addWidget(self.output_text, 1)
        
        input_layout = QHBoxLayout()
        
        prompt_label = QLabel("$")
        prompt_label.setFont(QFont("Monaco", 10))
        prompt_label.setStyleSheet("color: #4ec9b0; font-weight: bold;")
        input_layout.addWidget(prompt_label)
        
        self.command_input = QLineEdit()
        self.command_input.setFont(QFont("Monaco", 10))
        self.command_input.setPlaceholderText("输入命令... (按Enter执行, ↑↓浏览历史)")
        self.command_input.returnPressed.connect(self._execute_current_command)
        self.command_input.installEventFilter(self)
        input_layout.addWidget(self.command_input, 1)
        
        self.btn_execute = QPushButton("执行")
        self.btn_execute.clicked.connect(self._execute_current_command)
        input_layout.addWidget(self.btn_execute)
        
        layout.addLayout(input_layout)
        
        self.setMinimumHeight(200)
        
    def _populate_quick_commands(self):
        quick_cmds = [
            ("常用命令", ""),
            ("列出文件", "ls -la"),
            ("查看磁盘使用", "df -h"),
            ("查看当前目录大小", "du -sh ."),
            ("查看内存使用", "free -h"),
            ("查看系统信息", "uname -a"),
            ("查看网络连接", "netstat -tuln"),
            ("查看进程", "ps aux"),
            ("查看CPU信息", "cat /proc/cpuinfo | head -20"),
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
            self._append_output("错误: 未连接到服务器", "error")
            return
        
        full_command = f"cd {self._escape_path(self.current_path)} && {command}"
        
        self._append_output(f"$ {command}", "command")
        
        try:
            output, error, return_code = self.ssh_client.execute_command(full_command)
            
            if output:
                self._append_output(output, "output")
            if error:
                self._append_output(error, "error")
            
            if return_code != 0:
                self._append_output(f"命令执行返回码: {return_code}", "error")
            
            self.signals.command_executed.emit(command, output, error, return_code)
            
        except Exception as e:
            self._append_output(f"执行错误: {str(e)}", "error")
    
    def _escape_path(self, path: str) -> str:
        return path.replace("'", "'\\''")
    
    def _append_output(self, text: str, text_type: str = "output"):
        cursor = self.output_text.textCursor()
        cursor.movePosition(QTextCursor.End)
        
        if text_type == "command":
            color = "#4ec9b0"
            prefix = ""
        elif text_type == "error":
            color = "#f44747"
            prefix = ""
        else:
            color = "#d4d4d4"
            prefix = ""
        
        formatted_text = prefix + text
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
