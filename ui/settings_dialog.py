"""
Settings Dialog for MooaToon Launcher
"""
import os
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
    QPushButton, QLineEdit, QFileDialog, QMessageBox, 
    QTabWidget, QWidget, QGroupBox, QCheckBox, QFrame,
    QComboBox, QScrollArea
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont

from core.config import ConfigManager, ProjectConfig, MOOATOON_BRANCHES
from core.p4_client import P4Client


class ProjectEditDialog(QDialog):
    """Dialog for adding/editing a single project"""
    
    def __init__(self, config_manager: ConfigManager, project: ProjectConfig = None, 
                 project_index: int = -1, parent=None):
        super().__init__(parent)
        self.config_manager = config_manager
        self.config = config_manager.config
        self.project = project
        self.project_index = project_index
        self.result_project = None
        self._p4_client = None

        # 스타일시트 로드
        from core.utils import load_stylesheet
        stylesheet = load_stylesheet()
        if stylesheet:
            self.setStyleSheet(stylesheet)

        self._setup_ui()
        
        if project:
            self._load_project(project)
    
    def _setup_ui(self):
        self.setWindowTitle("프로젝트 추가" if not self.project else "프로젝트 수정")
        self.setMinimumSize(550, 620)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)
        
        # Basic Info Group
        basic_group = QGroupBox("기본 정보")
        basic_layout = QVBoxLayout(basic_group)
        basic_layout.setContentsMargins(12, 20, 12, 12)
        basic_layout.setSpacing(6)
        
        # Project Name
        name_label = QLabel("프로젝트 이름")
        basic_layout.addWidget(name_label)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("예: LiveStream")
        basic_layout.addWidget(self.name_edit)
        
        basic_layout.addSpacing(6)
        
        # UProject Path
        uproject_label = QLabel(".uproject 파일 경로")
        basic_layout.addWidget(uproject_label)
        path_row = QHBoxLayout()
        path_row.setSpacing(8)
        self.uproject_edit = QLineEdit()
        self.uproject_edit.setPlaceholderText("예: D:/Projects/LiveStream/LiveStream.uproject")
        path_row.addWidget(self.uproject_edit)
        browse_btn = QPushButton("찾기")
        browse_btn.setStyleSheet("QPushButton { background-color: #3d3d3d; color: #e0e0e0; border: none; border-radius: 4px; padding: 8px 16px; } QPushButton:hover { background-color: #4d4d4d; }")
        browse_btn.setFixedWidth(60)
        browse_btn.setFixedHeight(36)
        browse_btn.clicked.connect(self._browse_uproject)
        path_row.addWidget(browse_btn)
        basic_layout.addLayout(path_row)
        
        basic_layout.addSpacing(6)
        
        # Engine Version
        engine_label = QLabel("엔진 버전")
        basic_layout.addWidget(engine_label)
        self.engine_combo = QComboBox()
        self.engine_combo.addItem("선택 안 함", "")
        if self.config:
            for branch in self.config.mooatoon.installed_branches:
                self.engine_combo.addItem(f"UE {branch}", branch)
        basic_layout.addWidget(self.engine_combo)
        
        layout.addWidget(basic_group)
        
        # Perforce Group
        p4_group = QGroupBox("Perforce 설정")
        p4_layout = QVBoxLayout(p4_group)
        p4_layout.setContentsMargins(12, 20, 12, 12)
        p4_layout.setSpacing(6)
        
        # Workspace
        ws_label = QLabel("워크스페이스")
        p4_layout.addWidget(ws_label)
        ws_row = QHBoxLayout()
        ws_row.setSpacing(8)
        self.workspace_combo = QComboBox()
        self.workspace_combo.addItem("선택 안 함", "")
        self._load_workspaces()
        ws_row.addWidget(self.workspace_combo)
        refresh_btn = QPushButton("새로고침")
        refresh_btn.setStyleSheet("QPushButton { background-color: #3d3d3d; color: #e0e0e0; border: none; border-radius: 4px; padding: 8px 16px; } QPushButton:hover { background-color: #4d4d4d; }")
        refresh_btn.setFixedWidth(100)
        refresh_btn.setFixedHeight(36)
        refresh_btn.clicked.connect(self._load_workspaces)
        ws_row.addWidget(refresh_btn)
        p4_layout.addLayout(ws_row)
        
        p4_layout.addSpacing(6)
        
        # Depot path
        depot_label = QLabel("Depot 경로 (선택사항)")
        p4_layout.addWidget(depot_label)
        self.depot_edit = QLineEdit()
        self.depot_edit.setPlaceholderText("예: //SKINZ/LiveStream/...")
        p4_layout.addWidget(self.depot_edit)
        
        layout.addWidget(p4_group)
        
        # Thumbnail
        thumb_group = QGroupBox("썸네일 (선택사항)")
        thumb_layout = QHBoxLayout(thumb_group)
        thumb_layout.setContentsMargins(12, 20, 12, 12)
        thumb_layout.setSpacing(8)
        self.thumb_edit = QLineEdit()
        self.thumb_edit.setPlaceholderText("이미지 파일 경로")
        thumb_layout.addWidget(self.thumb_edit)
        thumb_btn = QPushButton("찾기")
        thumb_btn.setStyleSheet("QPushButton { background-color: #3d3d3d; color: #e0e0e0; border: none; border-radius: 4px; padding: 8px 16px; } QPushButton:hover { background-color: #4d4d4d; }")
        thumb_btn.setFixedWidth(60)
        thumb_btn.setFixedHeight(36)
        thumb_btn.clicked.connect(self._browse_thumbnail)
        thumb_layout.addWidget(thumb_btn)
        layout.addWidget(thumb_group)
        
        layout.addStretch()
        
        # Buttons
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        cancel_btn = QPushButton("취소")
        cancel_btn.setStyleSheet("QPushButton { background-color: #3d3d3d; color: #e0e0e0; border: none; border-radius: 4px; padding: 8px 16px; } QPushButton:hover { background-color: #4d4d4d; }")
        cancel_btn.setFixedHeight(36)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        save_btn = QPushButton("저장")
        save_btn.setFixedHeight(36)
        save_btn.clicked.connect(self._save)
        btn_layout.addWidget(save_btn)
        layout.addLayout(btn_layout)
    
    def _get_p4_client(self) -> P4Client:
        if self._p4_client is None and self.config:
            self._p4_client = P4Client(port=self.config.p4.port, user=self.config.p4.user)
        return self._p4_client
    
    def _load_workspaces(self):
        self.workspace_combo.clear()
        self.workspace_combo.addItem("선택 안 함", "")
        p4 = self._get_p4_client()
        if p4 and p4.is_p4_available():
            for ws in p4.get_workspaces():
                self.workspace_combo.addItem(ws.name, ws.name)
    
    def _load_project(self, project: ProjectConfig):
        self.name_edit.setText(project.name)
        self.uproject_edit.setText(project.uproject)
        self.thumb_edit.setText(project.thumbnail)
        self.depot_edit.setText(project.p4_depot)
        idx = self.engine_combo.findData(project.engine_branch)
        if idx >= 0: self.engine_combo.setCurrentIndex(idx)
        idx = self.workspace_combo.findData(project.p4_workspace)
        if idx >= 0: self.workspace_combo.setCurrentIndex(idx)
    
    def _browse_uproject(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "프로젝트 파일 선택", "", "Unreal Project (*.uproject)")
        if file_path:
            self.uproject_edit.setText(file_path)
            if not self.name_edit.text():
                self.name_edit.setText(os.path.splitext(os.path.basename(file_path))[0])
    
    def _browse_thumbnail(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "썸네일 이미지 선택", "", "Images (*.png *.jpg *.jpeg *.bmp)")
        if file_path: self.thumb_edit.setText(file_path)
    
    def _save(self):
        name = self.name_edit.text().strip()
        uproject = self.uproject_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "입력 오류", "프로젝트 이름을 입력해주세요.")
            return
        if not uproject or not uproject.endswith('.uproject'):
            QMessageBox.warning(self, "입력 오류", ".uproject 파일을 선택해주세요.")
            return
        self.result_project = ProjectConfig(
            name=name, uproject=uproject,
            engine_branch=self.engine_combo.currentData() or "",
            p4_workspace=self.workspace_combo.currentData() or "",
            p4_depot=self.depot_edit.text().strip(),
            thumbnail=self.thumb_edit.text().strip()
        )
        self.accept()


class ProjectListItem(QFrame):
    edit_requested = Signal(int)
    delete_requested = Signal(int)
    
    def __init__(self, index: int, project: ProjectConfig, parent=None):
        super().__init__(parent)
        self.index = index
        self.project = project
        self._setup_ui()
    
    def _setup_ui(self):
        self.setStyleSheet("ProjectListItem { background-color: #2d2d2d; border-radius: 8px; } ProjectListItem:hover { background-color: #353535; }")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        
        info_layout = QVBoxLayout()
        info_layout.setSpacing(2)
        
        header_row = QHBoxLayout()
        name_label = QLabel(self.project.name)
        name_label.setFont(QFont("Segoe UI", 12, QFont.Bold))
        name_label.setStyleSheet("color: #ffffff;")
        header_row.addWidget(name_label)
        if self.project.engine_branch:
            badge = QLabel(f"UE {self.project.engine_branch}")
            badge.setStyleSheet("color: #4caf50; background-color: #1e3a1e; border-radius: 4px; padding: 2px 6px; font-size: 10px;")
            header_row.addWidget(badge)
        header_row.addStretch()
        info_layout.addLayout(header_row)
        
        path_label = QLabel(self.project.uproject)
        path_label.setStyleSheet("color: #808080; font-size: 11px;")
        info_layout.addWidget(path_label)
        
        if self.project.p4_workspace:
            p4_label = QLabel(f"P4: {self.project.p4_workspace}")
            p4_label.setStyleSheet("color: #0078d4; font-size: 10px;")
            info_layout.addWidget(p4_label)
        
        layout.addLayout(info_layout, 1)
        
        edit_btn = QPushButton("수정")
        edit_btn.setFixedSize(70, 32)
        edit_btn.setStyleSheet("QPushButton { background-color: #3d3d3d; color: #e0e0e0; border: none; border-radius: 4px; } QPushButton:hover { background-color: #4d4d4d; }")
        edit_btn.clicked.connect(lambda: self.edit_requested.emit(self.index))
        layout.addWidget(edit_btn)
        
        delete_btn = QPushButton("삭제")
        delete_btn.setFixedSize(70, 32)
        delete_btn.setStyleSheet("QPushButton { background-color: #3d3d3d; color: #f44336; border: none; border-radius: 4px; } QPushButton:hover { background-color: #4d4d4d; }")
        delete_btn.clicked.connect(lambda: self.delete_requested.emit(self.index))
        layout.addWidget(delete_btn)


class SettingsDialog(QDialog):
    settings_changed = Signal()
    
    def __init__(self, config_manager: ConfigManager, parent=None):
        super().__init__(parent)
        self.config_manager = config_manager
        self.config = config_manager.config
        self._setup_ui()
        self._load_settings()
        # ★ 스타일시트 강제 적용
        from core.utils import load_stylesheet
        stylesheet = load_stylesheet()
        if stylesheet:
            self.setStyleSheet(stylesheet)
    
    def _setup_ui(self):
        self.setWindowTitle("설정")
        self.setFixedSize(650, 550)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        self.tabs = QTabWidget()
        self.tabs.addTab(self._create_projects_tab(), "프로젝트")
        self.tabs.addTab(self._create_engine_tab(), "엔진")
        self.tabs.addTab(self._create_p4_tab(), "Perforce")
        layout.addWidget(self.tabs)
    
    def _create_projects_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        
        header = QHBoxLayout()
        label = QLabel("프로젝트 목록")
        label.setFont(QFont("Segoe UI", 14, QFont.Bold))
        header.addWidget(label)
        header.addStretch()
        add_btn = QPushButton("+ 프로젝트 추가")
        add_btn.setStyleSheet("QPushButton { background-color: #0078d4; color: white; } QPushButton:hover { background-color: #1084d8; }")
        add_btn.clicked.connect(self._add_project)
        header.addWidget(add_btn)
        layout.addLayout(header)
        
        self.project_list_container = QWidget()
        self.project_list_layout = QVBoxLayout(self.project_list_container)
        self.project_list_layout.setContentsMargins(0, 0, 0, 0)
        self.project_list_layout.setSpacing(8)
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.project_list_container)
        scroll.setStyleSheet("QScrollArea { border: none; background-color: transparent; }")
        layout.addWidget(scroll, 1)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        cancel_btn = QPushButton("취소")
        cancel_btn.setStyleSheet("QPushButton { background-color: #3d3d3d; color: #e0e0e0; border: none; border-radius: 4px; padding: 8px 16px; } QPushButton:hover { background-color: #4d4d4d; }")
        cancel_btn.setFixedHeight(36)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout)
        
        return tab
    
    def _create_engine_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        
        # 헤더
        header = QHBoxLayout()
        label = QLabel("설치된 엔진")
        label.setFont(QFont("Segoe UI", 14, QFont.Bold))
        header.addWidget(label)
        header.addStretch()
        
        # 추가/삭제 버튼
        self.add_engine_btn = QPushButton("+ 엔진 추가")
        self.add_engine_btn.setStyleSheet("QPushButton { background-color: #0078d4; color: white; } QPushButton:hover { background-color: #1084d8; }")
        self.add_engine_btn.clicked.connect(self._add_engine)
        header.addWidget(self.add_engine_btn)
        
        self.remove_engine_btn = QPushButton("선택 삭제")
        self.remove_engine_btn.setStyleSheet("QPushButton { background-color: #3d3d3d; color: #e0e0e0; border: none; border-radius: 4px; padding: 8px 16px; } QPushButton:hover { background-color: #4d4d4d; }QPushButton:disabled { background-color: #4a4a4a; color: #808080;}")
        self.remove_engine_btn.setEnabled(False)
        self.remove_engine_btn.clicked.connect(self._remove_engine)
        header.addWidget(self.remove_engine_btn)
        
        layout.addLayout(header)
        
        # Engine Path
        path_group = QGroupBox("MooaToon 엔진")
        path_layout = QVBoxLayout(path_group)
        path_layout.setContentsMargins(12, 12, 12, 12)
        path_layout.setSpacing(8)
        
        self.versions_container = QVBoxLayout()
        self.versions_container.setSpacing(6)
        path_layout.addLayout(self.versions_container)
        
        # Placeholder for versions list
        self.no_version_label = QLabel("설치된 엔진이 없습니다")
        self.no_version_label.setStyleSheet("color: #808080; font-size: 12px;")
        path_layout.addWidget(self.no_version_label)
        
        layout.addWidget(path_group)
        
        # Git Remote
        git_group = QGroupBox("Git 설정")
        git_layout = QVBoxLayout(git_group)
        git_layout.setContentsMargins(12, 12, 12, 12)
        git_layout.setSpacing(8)
        git_label = QLabel("Git Remote URL")
        git_layout.addWidget(git_label)
        self.git_remote_edit = QLineEdit()
        self.git_remote_edit.setPlaceholderText("https://github.com/JasonMa0012/MooaToon.git")
        git_layout.addWidget(self.git_remote_edit)
        layout.addWidget(git_group)
        
        # Developer Mode
        self.dev_mode_check = QCheckBox("개발자 모드 활성화")
        self.dev_mode_check.setToolTip("Git 태그 확인 및 소스 엔진 관리 기능을 사용합니다")
        layout.addWidget(self.dev_mode_check)
        layout.addStretch()

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        cancel_btn = QPushButton("취소")
        cancel_btn.setStyleSheet("QPushButton { background-color: #3d3d3d; color: #e0e0e0; border: none; border-radius: 4px; padding: 8px 16px; } QPushButton:hover { background-color: #4d4d4d; }")
        cancel_btn.setFixedHeight(36)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        save_btn = QPushButton("설정 저장")
        save_btn.setFixedHeight(36)
        save_btn.clicked.connect(self._save_engine_settings)
        btn_layout.addWidget(save_btn)
        layout.addLayout(btn_layout)
        
        return tab
    
    def _create_p4_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        
        p4_group = QGroupBox("Perforce 연결")
        p4_layout = QVBoxLayout(p4_group)
        p4_layout.setSpacing(12)
        
        port_label = QLabel("서버 주소")
        self.p4_port_edit = QLineEdit()
        self.p4_port_edit.setPlaceholderText("예: ssl:perforce.company.com:1666")
        p4_layout.addWidget(port_label)
        p4_layout.addWidget(self.p4_port_edit)
        
        user_label = QLabel("사용자")
        self.p4_user_edit = QLineEdit()
        self.p4_user_edit.setPlaceholderText("Perforce User Name")
        p4_layout.addWidget(user_label)
        p4_layout.addWidget(self.p4_user_edit)
        
        p4_connection_btn = QPushButton("Perforce Connect")
        p4_connection_btn.setStyleSheet("QPushButton { background-color: #3d3d3d; color: #e0e0e0; border: none; border-radius: 4px; padding: 8px 16px; } QPushButton:hover { background-color: #4d4d4d; }QPushButton:disabled { background-color: #4a4a4a; color: #808080;}")
        p4_connection_btn.clicked.connect(self._p4_connection)
        p4_layout.addWidget(p4_connection_btn)
        
        layout.addWidget(p4_group)
        layout.addStretch()
        
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        cancel_btn = QPushButton("취소")
        cancel_btn.setStyleSheet("QPushButton { background-color: #3d3d3d; color: #e0e0e0; border: none; border-radius: 4px; padding: 8px 16px; } QPushButton:hover { background-color: #4d4d4d; }")
        cancel_btn.setFixedHeight(36)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        save_btn = QPushButton("설정 저장")
        save_btn.setFixedHeight(36)
        save_btn.clicked.connect(self._save_p4_settings)
        btn_layout.addWidget(save_btn)
        layout.addLayout(btn_layout)
        
        return tab
    
    def _load_settings(self):
        if not self.config: return
        # self.engine_root_edit.setText(self.config.mooatoon.local_root)
        self.git_remote_edit.setText(self.config.mooatoon.git_remote)
        self.dev_mode_check.setChecked(self.config.developer_mode)
        self.p4_port_edit.setText(self.config.p4.port)
        self.p4_user_edit.setText(self.config.p4.user)
        self._update_installed_versions()
        self._refresh_project_list()
    
    def _update_installed_versions(self):
        """Update the installed versions list display"""
        # Clear existing version items
        while self.versions_container.count():
            item = self.versions_container.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        if not self.config:
            return
        
        installed = self.config.mooatoon.installed_branches
        local_root = self.config.mooatoon.local_root
        
        if installed:
            self.no_version_label.setVisible(False)
            
            for branch in installed:
                branch_path = self.config.mooatoon.get_branch_path(branch)
                
                # Create version info widget
                version_frame = QFrame()
                version_frame.setStyleSheet("""
                    QFrame {
                        background-color: #2a2a2a;
                        border: 1px solid #3d3d3d;
                        border-radius: 4px;
                    }
                """)
                version_layout = QHBoxLayout(version_frame)
                version_layout.setContentsMargins(10, 8, 10, 8)
                version_layout.setSpacing(8)
                
                # Checkbox for selection
                checkbox = QCheckBox()
                checkbox.setFixedWidth(22)
                checkbox.setProperty("branch", branch)
                checkbox.stateChanged.connect(self._on_engine_selection_changed)
                version_layout.addWidget(checkbox)
                
                # Version badge
                badge = QLabel(f"UE {branch}")
                badge.setStyleSheet("""
                    color: #4caf50;
                    background-color: #1e3a1e;
                    border-radius: 4px;
                    padding: 4px 8px;
                    font-size: 12px;
                    font-weight: bold;
                """)
                badge.setFixedWidth(60)
                version_layout.addWidget(badge)
                
                # Path (editable)
                path_edit = QLineEdit(branch_path)
                path_edit.setStyleSheet("""
                    QLineEdit {
                        background-color: #252525;
                        border: 1px solid #3d3d3d;
                        border-radius: 3px;
                        padding: 4px 8px;
                        color: #a0a0a0;
                        font-size: 11px;
                    }
                """)
                path_edit.setProperty("branch", branch)
                path_edit.editingFinished.connect(lambda pe=path_edit: self._on_branch_path_changed(pe))
                version_layout.addWidget(path_edit, 1)
                
                # Browse button
                browse_btn = QPushButton("변경")
                browse_btn.setMinimumSize(50, 28)
                browse_btn.setStyleSheet("""
                    QPushButton {
                        background-color: #3d3d3d;
                        color: #e0e0e0;
                        border: none;
                        border-radius: 3px;
                        font-size: 11px;
                    }
                    QPushButton:hover {
                        background-color: #4d4d4d;
                    }
                """)
                browse_btn.clicked.connect(lambda checked, b=branch, pe=path_edit: self._browse_branch_path(b, pe))
                version_layout.addWidget(browse_btn)
                
                self.versions_container.addWidget(version_frame)
        else:
            self.no_version_label.setVisible(True)
    
    
    def _on_engine_selection_changed(self):
        """엔진 선택 변경 시 삭제 버튼 활성화 여부 업데이트"""
        has_selection = False
        for i in range(self.versions_container.count()):
            frame = self.versions_container.itemAt(i).widget()
            if frame:
                checkbox = frame.findChild(QCheckBox)
                if checkbox and checkbox.isChecked():
                    has_selection = True
                    break
        self.remove_engine_btn.setEnabled(has_selection)
    
    def _add_engine(self):
        """엔진 추가 다이얼로그 열기"""
        from ui.engine_installer_dialog import EngineInstallerDialog
        
        dialog = EngineInstallerDialog(self.config_manager, self)
        dialog.installation_finished.connect(self._on_installation_finished)
        dialog.exec()
    
    def _on_installation_finished(self, success: bool):
        """설치 완료 시 목록 갱신"""
        if success:
            # config 파일 리로드 (디스크에서)
            self.config = self.config_manager.load()
            
            # 디버그 로그
            if self.config:
                installed = self.config.mooatoon.installed_branches
                print(f"[DEBUG] 설치 완료 후 installed_branches: {installed}")
            
            # 전체 UI 새로고침
            self._update_installed_versions()
            self._refresh_project_list()
            self.settings_changed.emit()
    
    def _remove_engine(self):
        """선택된 엔진 삭제"""
        # 선택된 엔진들 수집
        selected_branches = []
        for i in range(self.versions_container.count()):
            frame = self.versions_container.itemAt(i).widget()
            if frame:
                checkbox = frame.findChild(QCheckBox)
                if checkbox and checkbox.isChecked():
                    branch = checkbox.property("branch")
                    if branch:
                        selected_branches.append(branch)
        
        if not selected_branches:
            return
        
        # 각 엔진에 대해 삭제 가능 여부 확인
        cannot_remove = []
        for branch in selected_branches:
            can_remove, using_projects = self.config_manager.can_remove_engine(branch)
            if not can_remove:
                cannot_remove.append((branch, using_projects))
        
        # 삭제 불가능한 엔진이 있으면 경고
        if cannot_remove:
            message = "다음 엔진은 프로젝트가 사용 중이어서 삭제할 수 없습니다:\n\n"
            for branch, projects in cannot_remove:
                project_list = ", ".join(projects)
                message += f"• MooaToon {branch}: {project_list}\n"
            message += "\n엔진을 삭제하려면 먼저 프로젝트의 엔진 버전을 변경해주세요."
            QMessageBox.warning(self, "삭제 불가", message)
            return
        
        # 삭제 확인
        if len(selected_branches) == 1:
            message = f"MooaToon {selected_branches[0]}을(를) 삭제하시겠습니까?"
        else:
            branch_list = ", ".join(selected_branches)
            message = f"선택한 {len(selected_branches)}개 엔진을 삭제하시겠습니까?\n({branch_list})"
        
        message += "\n\n※ config에서만 제거됩니다. 실제 폴더는 유지됩니다."
        
        reply = QMessageBox.question(
            self, "확인", message,
            QMessageBox.Yes | QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            success_count = 0
            for branch in selected_branches:
                if self.config_manager.remove_engine(branch):
                    success_count += 1
            
            # UI 즉시 갱신
            self._update_installed_versions()
            self._refresh_project_list()  # 프로젝트 목록도 갱신
            self.settings_changed.emit()
            
            if success_count == len(selected_branches):
                QMessageBox.information(
                    self, "완료",
                    f"{success_count}개 엔진이 제거되었습니다."
                )
            else:
                QMessageBox.warning(
                    self, "부분 완료",
                    f"{success_count}/{len(selected_branches)}개 엔진이 제거되었습니다."
                )
    
    def _on_branch_path_changed(self, path_edit: QLineEdit):
        """Handle branch path edit"""
        branch = path_edit.property("branch")
        new_path = path_edit.text().strip()
        
        if self.config and branch:
            self.config.mooatoon.set_branch_path(branch, new_path)
            self.config_manager.save()
    
    def _browse_branch_path(self, branch: str, path_edit: QLineEdit):
        """Browse for a specific branch path"""
        current_path = path_edit.text() or self.config.mooatoon.local_root or "C:\\"
        path = QFileDialog.getExistingDirectory(self, f"UE {branch} 엔진 경로 선택", current_path)
        if path:
            path_edit.setText(path)
            if self.config:
                self.config.mooatoon.set_branch_path(branch, path)
                self.config_manager.save()
                self.config_manager.update_installed_branches()
    
    def _browse_engine_path(self):
        path = QFileDialog.getExistingDirectory(self, "MooaToon 엔진 경로 선택", self.engine_root_edit.text() or "C:\\")
        if path: 
            self.engine_root_edit.setText(path)
            # Update config and refresh
            if self.config:
                self.config.mooatoon.local_root = path
                self.config_manager.update_installed_branches()
                self._update_installed_versions()
    
    def _refresh_project_list(self):
        while self.project_list_layout.count():
            item = self.project_list_layout.takeAt(0)
            if item.widget(): item.widget().deleteLater()
        if self.config:
            for i, project in enumerate(self.config.projects):
                item = ProjectListItem(i, project)
                item.edit_requested.connect(self._edit_project)
                item.delete_requested.connect(self._delete_project)
                self.project_list_layout.addWidget(item)
        self.project_list_layout.addStretch()
    
    def _add_project(self):
        # ★ config 최신 상태로 리로드
        self.config = self.config_manager.load()
        dialog = ProjectEditDialog(self.config_manager, parent=self)
        if dialog.exec() == QDialog.Accepted and dialog.result_project:
            self.config.projects.append(dialog.result_project)
            self.config_manager.save()
            self._refresh_project_list()
            self.settings_changed.emit()
    
    def _edit_project(self, index: int):
        # ★ config 최신 상태로 리로드
        self.config = self.config_manager.load()
        if not self.config or index >= len(self.config.projects): return
        dialog = ProjectEditDialog(self.config_manager, self.config.projects[index], index, self)
        if dialog.exec() == QDialog.Accepted and dialog.result_project:
            self.config.projects[index] = dialog.result_project
            self.config_manager.save()
            self._refresh_project_list()
            self.settings_changed.emit()
    
    def _delete_project(self, index: int):
        if not self.config or index >= len(self.config.projects): return
        project = self.config.projects[index]
        reply = QMessageBox.question(self, "프로젝트 삭제", f"'{project.name}' 프로젝트를 삭제하시겠습니까?", QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.config.projects.pop(index)
            self.config_manager.save()
            self._refresh_project_list()
            self.settings_changed.emit()
    
    def _save_engine_settings(self):
        if not self.config: return
        # self.config.mooatoon.local_root = self.engine_root_edit.text().strip()
        self.config.mooatoon.git_remote = self.git_remote_edit.text().strip()
        self.config.developer_mode = self.dev_mode_check.isChecked()
        self.config_manager.save()
        #self.config_manager.update_installed_branches()
        self._update_installed_versions()
        self.settings_changed.emit()
        QMessageBox.information(self, "저장 완료", "엔진 설정이 저장되었습니다.")
    
    def _save_p4_settings(self):
        if not self.config: return
        self.config.p4.port = self.p4_port_edit.text().strip()
        self.config.p4.user = self.p4_user_edit.text().strip()
        self.config_manager.save()
        self.settings_changed.emit()
        QMessageBox.information(self, "저장 완료", "Perforce 설정이 저장되었습니다.")
    
    def _p4_connection(self):
        p4 = P4Client(port=self.p4_port_edit.text().strip(), user=self.p4_user_edit.text().strip())
        if not p4.is_p4_available():
            QMessageBox.warning(self, "연결 실패", "P4 클라이언트가 설치되어 있지 않습니다.")
            return
        success, msg = p4.test_connection()
        if success:
            QMessageBox.information(self, "연결 성공", "Perforce 서버에 연결되었습니다.")
        else:
            QMessageBox.warning(self, "연결 실패", msg)
