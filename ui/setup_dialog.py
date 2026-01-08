"""
Setup Dialog for MooaToon Launcher
First-run wizard for engine installation
"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QLabel, QPushButton
)
from PySide6.QtCore import Signal
from PySide6.QtGui import QFont

from core.config import ConfigManager
from ui.engine_installer_dialog import EngineInstallerDialog


class SetupDialog(QDialog):
    """Initial setup dialog for MooaToon Launcher"""
    
    setup_completed = Signal()
    
    def __init__(self, config_manager: ConfigManager, parent=None):
        super().__init__(parent)
        self.config_manager = config_manager
        self._setup_ui()
    
    def _setup_ui(self):
        self.setWindowTitle("MooaToon 초기 설정")
        self.setMinimumSize(500, 300)
        self.setStyleSheet("""
            QDialog {
                background-color: #1e1e1e;
            }
            QLabel {
                color: #e0e0e0;
            }
            QPushButton {
                background-color: #0078d4;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 12px 24px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #1084d8;
            }
        """)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(20)
        
        # Title
        title = QLabel("MooaToon 런처에 오신 것을 환영합니다!")
        title.setFont(QFont("Segoe UI", 18, QFont.Bold))
        layout.addWidget(title)
        
        # Description
        desc = QLabel(
            "MooaToon 엔진을 사용하려면 먼저 엔진을 설치해야 합니다.\n\n"
            "설치할 엔진 버전을 선택하고 설치 경로를 지정해주세요."
        )
        desc.setWordWrap(True)
        desc.setStyleSheet("color: #a0a0a0; font-size: 13px; line-height: 1.5;")
        layout.addWidget(desc)
        
        layout.addStretch()
        
        # Install button
        install_btn = QPushButton("엔진 설치 시작")
        install_btn.clicked.connect(self._start_installation)
        layout.addWidget(install_btn)
        
        # Skip button (나중에 설치할 수도 있게)
        skip_btn = QPushButton("나중에 설치")
        skip_btn.setStyleSheet("""
            QPushButton {
                background-color: #3d3d3d;
                color: #e0e0e0;
            }
            QPushButton:hover {
                background-color: #4d4d4d;
            }
        """)
        skip_btn.clicked.connect(self._skip_installation)
        layout.addWidget(skip_btn)
    
    def _start_installation(self):
        """엔진 설치 다이얼로그 열기"""
        installer = EngineInstallerDialog(self.config_manager, self)
        installer.installation_finished.connect(self._on_installation_finished)
        installer.exec()
    
    def _on_installation_finished(self, success: bool):
        """설치 완료"""
        if success:
            self.config_manager.set_first_run_complete()
            self.setup_completed.emit()
            self.accept()
    
    def _skip_installation(self):
        """설치 건너뛰기"""
        self.config_manager.set_first_run_complete()
        self.accept()
