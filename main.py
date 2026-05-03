import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt5.QtWidgets import QApplication, QMessageBox, QSplashScreen
from PyQt5.QtGui import QPixmap, QPainter, QColor, QFont
from PyQt5.QtCore import Qt, QTimer

from main_window import DiskAnalyzerWindow


def create_splash_screen():
    splash = QSplashScreen()
    pixmap = QPixmap(500, 300)
    pixmap.fill(QColor("#2c3e50"))
    
    painter = QPainter(pixmap)
    
    title_font = QFont("Arial", 28, QFont.Bold)
    painter.setFont(title_font)
    painter.setPen(QColor("#ecf0f1"))
    painter.drawText(pixmap.rect(), Qt.AlignHCenter | Qt.AlignTop, "\n磁盘空间分析器")
    
    subtitle_font = QFont("Arial", 12)
    painter.setFont(subtitle_font)
    painter.setPen(QColor("#95a5a6"))
    painter.drawText(pixmap.rect(), Qt.AlignHCenter | Qt.AlignTop, "\n\n\n\nSSH Remote Disk Analyzer")
    
    version_font = QFont("Arial", 10)
    painter.setFont(version_font)
    painter.setPen(QColor("#7f8c8d"))
    painter.drawText(pixmap.rect(), Qt.AlignHCenter | Qt.AlignBottom, "版本 1.0\n正在初始化...")
    
    painter.end()
    
    splash.setPixmap(pixmap)
    return splash


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("磁盘空间分析器")
    app.setApplicationVersion("1.0")
    app.setStyle("Fusion")
    
    app.setStyleSheet("""
        QMainWindow {
            background-color: #f5f6fa;
        }
        QWidget {
            font-family: "Arial", "Microsoft YaHei", sans-serif;
            font-size: 12px;
        }
        QMenuBar {
            background-color: #2c3e50;
            color: #ecf0f1;
            padding: 2px;
        }
        QMenuBar::item {
            spacing: 3px;
            padding: 5px 10px;
            background-color: transparent;
            border-radius: 3px;
        }
        QMenuBar::item:selected {
            background-color: #34495e;
        }
        QMenu {
            background-color: #34495e;
            color: #ecf0f1;
            border: 1px solid #2c3e50;
        }
        QMenu::item {
            padding: 5px 30px;
        }
        QMenu::item:selected {
            background-color: #3498db;
        }
        QToolBar {
            background-color: #34495e;
            border: none;
            padding: 5px;
            spacing: 5px;
        }
        QToolButton {
            background-color: #2c3e50;
            color: #ecf0f1;
            border: none;
            padding: 8px 12px;
            border-radius: 4px;
            font-weight: bold;
        }
        QToolButton:hover {
            background-color: #3498db;
        }
        QToolButton:pressed {
            background-color: #2980b9;
        }
        QToolButton:disabled {
            background-color: #95a5a6;
            color: #7f8c8d;
        }
        QStatusBar {
            background-color: #2c3e50;
            color: #ecf0f1;
        }
        QPushButton {
            background-color: #3498db;
            color: white;
            border: none;
            padding: 8px 16px;
            border-radius: 4px;
            font-weight: bold;
        }
        QPushButton:hover {
            background-color: #2980b9;
        }
        QPushButton:pressed {
            background-color: #1a5276;
        }
        QPushButton:disabled {
            background-color: #bdc3c7;
            color: #7f8c8d;
        }
        QLineEdit {
            padding: 8px;
            border: 1px solid #bdc3c7;
            border-radius: 4px;
            background-color: white;
        }
        QLineEdit:focus {
            border: 2px solid #3498db;
        }
        QComboBox {
            padding: 8px;
            border: 1px solid #bdc3c7;
            border-radius: 4px;
            background-color: white;
        }
        QComboBox:focus {
            border: 2px solid #3498db;
        }
        QComboBox::drop-down {
            border: none;
            width: 30px;
        }
        QTextEdit {
            border: 1px solid #bdc3c7;
            border-radius: 4px;
        }
        QSplitter::handle {
            background-color: #bdc3c7;
        }
        QSplitter::handle:horizontal {
            width: 3px;
        }
        QSplitter::handle:vertical {
            height: 3px;
        }
        QLabel {
            color: #2c3e50;
        }
        QGraphicsView {
            background-color: #ecf0f1;
            border: 1px solid #bdc3c7;
            border-radius: 4px;
        }
        QMenu {
            background-color: #ffffff;
            color: #2c3e50;
            border: 1px solid #bdc3c7;
        }
        QMenu::item {
            padding: 8px 30px;
        }
        QMenu::item:selected {
            background-color: #3498db;
            color: white;
        }
        QMenu::item:disabled {
            color: #95a5a6;
        }
        QProgressBar {
            border: 1px solid #bdc3c7;
            border-radius: 4px;
            text-align: center;
        }
        QProgressBar::chunk {
            background-color: #3498db;
        }
    """)
    
    splash = create_splash_screen()
    splash.show()
    app.processEvents()
    
    try:
        window = DiskAnalyzerWindow()
        
        QTimer.singleShot(1000, lambda: (splash.finish(window), window.show()))
        
        if len(sys.argv) > 1 and sys.argv[1] == "--create-test":
            size_mb = 100
            if len(sys.argv) > 2:
                try:
                    size_mb = int(sys.argv[2])
                except ValueError:
                    pass
            
            def create_test_after_connect():
                if window.is_connected:
                    window.create_test_file(size_mb)
                else:
                    QTimer.singleShot(500, create_test_after_connect)
            
            QTimer.singleShot(2000, create_test_after_connect)
        
        return app.exec_()
        
    except Exception as e:
        splash.close()
        QMessageBox.critical(None, "启动错误", f"程序启动时发生错误:\n{str(e)}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
