"""
Project Card Widget for MooaToon Launcher
"""
import os
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QSizePolicy
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap, QFont

from core.config import ProjectConfig
from i18n import tr


class ProjectCard(QFrame):
    """Card widget representing a single project"""
    
    launch_requested = Signal(int, bool)  # project_index, with_sync
    edit_requested = Signal(int)  # project_index
    
    def __init__(self, project: ProjectConfig, index: int, parent=None):
        super().__init__(parent)
        self.project = project
        self.index = index
        self._setup_ui()
    
    def _setup_ui(self):
        self.setObjectName("projectCard")
        self.setProperty("class", "projectCard")
        self.setFixedSize(200, 280)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)
        
        # Thumbnail
        self.thumbnail = QLabel()
        self.thumbnail.setObjectName("projectThumbnail")
        self.thumbnail.setFixedHeight(100)
        self.thumbnail.setAlignment(Qt.AlignCenter)
        self.thumbnail.setStyleSheet("""
            background-color: #3d3d3d;
            border-radius: 8px;
        """)
        
        if self.project.thumbnail and os.path.exists(self.project.thumbnail):
            pixmap = QPixmap(self.project.thumbnail)
            self.thumbnail.setPixmap(pixmap.scaled(
                176, 100, 
                Qt.KeepAspectRatio, 
                Qt.SmoothTransformation
            ))
        else:
            # Default icon/text
            self.thumbnail.setText("UE")
            self.thumbnail.setStyleSheet("""
                background-color: #3d3d3d;
                border-radius: 8px;
                font-size: 32px;
                font-weight: bold;
                color: #808080;
            """)
        
        layout.addWidget(self.thumbnail)
        
        # Project Name
        self.name_label = QLabel(self.project.name)
        self.name_label.setAlignment(Qt.AlignCenter)
        font = QFont()
        font.setPointSize(12)
        font.setBold(True)
        self.name_label.setFont(font)
        self.name_label.setStyleSheet("color: #ffffff;")
        layout.addWidget(self.name_label)
        
        # Engine Version Badge
        engine_text = f"UE {self.project.engine_branch}" if self.project.engine_branch else tr("project_card.engine_not_set")
        engine_color = "#4caf50" if self.project.engine_branch else "#f44336"
        
        self.engine_label = QLabel(engine_text)
        self.engine_label.setAlignment(Qt.AlignCenter)
        self.engine_label.setStyleSheet(f"""
            color: {engine_color};
            font-size: 11px;
            background-color: #252525;
            border-radius: 4px;
            padding: 2px 8px;
        """)
        layout.addWidget(self.engine_label)
        
        # P4 Workspace info (if set)
        if self.project.p4_workspace:
            p4_label = QLabel(f"P4: {self.project.p4_workspace}")
            p4_label.setAlignment(Qt.AlignCenter)
            p4_label.setStyleSheet("color: #808080; font-size: 10px;")
            layout.addWidget(p4_label)
        
        layout.addStretch()
        
        # Buttons
        btn_layout = QVBoxLayout()
        btn_layout.setSpacing(6)
        
        # Sync + Launch button (primary)
        self.sync_launch_btn = QPushButton(tr("project_card.sync_and_run"))
        self.sync_launch_btn.setCursor(Qt.PointingHandCursor)
        self.sync_launch_btn.setStyleSheet("""
            QPushButton {
                background-color: #0078d4;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 8px;
                font-size: 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #1084d8;
            }
            QPushButton:disabled {
                background-color: #2d2d2d;
                color: #606060;
            }
        """)
        self.sync_launch_btn.clicked.connect(lambda: self._on_launch_clicked(True))
        
        # Enable only if P4 workspace is set
        if not self.project.p4_workspace:
            self.sync_launch_btn.setEnabled(False)
            self.sync_launch_btn.setToolTip(tr("project_card.tooltip_no_workspace"))
        
        btn_layout.addWidget(self.sync_launch_btn)
        
        # Launch only button (secondary)
        launch_row = QHBoxLayout()
        launch_row.setSpacing(6)
        
        self.launch_btn = QPushButton(tr("project_card.run"))
        self.launch_btn.setCursor(Qt.PointingHandCursor)
        self.launch_btn.setStyleSheet("""
            QPushButton {
                background-color: #4caf50;
                color: #e0e0e0;
                border: none;
                border-radius: 6px;
                padding: 8px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #66bb6a;
            }
            QPushButton:disabled {
                background-color: #2d2d2d;
                color: #606060;
            }
        """)
        self.launch_btn.clicked.connect(lambda: self._on_launch_clicked(False))
        
        # Check if project exists
        if not self.project.exists():
            self.launch_btn.setEnabled(False)
            self.sync_launch_btn.setEnabled(False)
            self.launch_btn.setToolTip(tr("project_card.tooltip_project_not_found", path=self.project.uproject))
        
        launch_row.addWidget(self.launch_btn)
        
        # Edit button
        self.edit_btn = QPushButton(tr("project_card.edit"))
        self.edit_btn.setFixedWidth(50)
        self.edit_btn.setCursor(Qt.PointingHandCursor)
        self.edit_btn.setStyleSheet("""
            QPushButton {
                background-color: #3d3d3d;
                color: #a0a0a0;
                border: none;
                border-radius: 6px;
                padding: 8px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #4d4d4d;
            }
        """)
        self.edit_btn.clicked.connect(self._on_edit_clicked)
        launch_row.addWidget(self.edit_btn)
        
        btn_layout.addLayout(launch_row)
        layout.addLayout(btn_layout)
        
        # Card styling
        self.setStyleSheet("""
            ProjectCard {
                background-color: #2d2d2d;
                border-radius: 12px;
            }
            ProjectCard:hover {
                background-color: #353535;
            }
        """)
    
    def _on_launch_clicked(self, with_sync: bool):
        """Handle launch button click"""
        self.launch_requested.emit(self.index, with_sync)
    
    def _on_edit_clicked(self):
        """Handle edit button click"""
        self.edit_requested.emit(self.index)
    
    def set_syncing(self, syncing: bool):
        """Update UI when syncing"""
        if syncing:
            self.sync_launch_btn.setText(tr("project_card.syncing"))
            self.sync_launch_btn.setEnabled(False)
            self.launch_btn.setEnabled(False)
        else:
            self.sync_launch_btn.setText(tr("project_card.sync_and_run"))
            self.sync_launch_btn.setEnabled(bool(self.project.p4_workspace) and self.project.exists())
            self.launch_btn.setEnabled(self.project.exists())
    
    def set_launching(self, launching: bool):
        """Update UI when launching"""
        if launching:
            self.launch_btn.setText(tr("project_card.running"))
            self.launch_btn.setEnabled(False)
            self.sync_launch_btn.setEnabled(False)
        else:
            self.launch_btn.setText(tr("project_card.run"))
            self.launch_btn.setEnabled(self.project.exists())
            self.sync_launch_btn.setEnabled(bool(self.project.p4_workspace) and self.project.exists())
