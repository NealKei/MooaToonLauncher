"""
Main Window for MooaToon Launcher
"""
import os
import subprocess
from pathlib import Path
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QScrollArea, QFrame,
    QGridLayout, QMessageBox, QSizePolicy,
    QProgressDialog
)
from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtGui import QFont

from core.config import ConfigManager, LauncherConfig, MOOATOON_BRANCHES
from core.git_client import GitClient
from core.p4_client import P4Client
from ui.project_card import ProjectCard
from ui.settings_dialog import SettingsDialog
from ui.dev_panel import DevPanel
from i18n import tr

class SyncWorker(QThread):
    """Background worker for P4 sync"""
    finished = Signal(bool, str)  # success, message
    
    def __init__(self, p4_client: P4Client, workspace: str, project_path: str = None):
        super().__init__()
        self.p4_client = p4_client
        self.workspace = workspace
        self.project_path = project_path
    
    def run(self):
        try:
            print("=" * 60)
            print("🔍 [SyncWorker] run() 시작")
            print(f"workspace: {self.workspace}")
            print(f"project_path: {self.project_path}")
            # 프로젝트 경로를 전달
            if self.project_path:
                # .uproject의 부모 디렉토리
                from pathlib import Path
                project_dir = Path(self.project_path).parent
                success, msg = self.p4_client.sync(self.workspace, str(project_dir))
            else:
                # 워크스페이스 전체
                success, msg = self.p4_client.sync(self.workspace)
            
            self.finished.emit(success, msg)
        except Exception as e:
            self.finished.emit(False, str(e))

class EngineInfoWidget(QFrame):
    """Widget showing installed engine info"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
        from core.utils import load_stylesheet
        stylesheet = load_stylesheet()
        if stylesheet:
            self.setStyleSheet(stylesheet)
    
    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        
        # Engine icon/label
        engine_label = QLabel("MooaToon")
        engine_label.setFont(QFont("Segoe UI", 12, QFont.Bold))
        engine_label.setStyleSheet("color: #ffffffff;")
        layout.addWidget(engine_label)
        
        # Installed versions
        self.versions_label = QLabel(tr("main_window.engine_version_checking"))
        self.versions_label.setStyleSheet("color: #808080;")
        layout.addWidget(self.versions_label)
        
        layout.addStretch()
    
    def update_versions(self, versions: list):
        """Update displayed versions"""
        if versions:
            self.versions_label.setText(tr("main_window.engine_installed", versions=', '.join(versions)))
            self.versions_label.setStyleSheet("color: #4caf50;")
        else:
            self.versions_label.setText(tr("main_window.engine_not_installed"))
            self.versions_label.setStyleSheet("color: #f44336;")


class MainWindow(QMainWindow):
    """Main application window"""
    
    def __init__(self, config_manager: ConfigManager):
        super().__init__()
        self.config_manager = config_manager
        self.config = config_manager.config
        self.sync_worker = None
        self._pending_launch = None  # (project_index, uproject_path)
        self.success_msg = None

        # 스타일시트 로드
        from core.utils import load_stylesheet
        stylesheet = load_stylesheet()
        if stylesheet:
            self.setStyleSheet(stylesheet)
        
        self._setup_window()
        self._setup_ui()
        self._load_projects()
        self._update_engine_info()
    
    def _setup_window(self):
        """Configure main window properties"""
        self.setWindowTitle("MooaToon Launcher")
        self.setMinimumSize(800, 600)
        self.resize(900, 700)
        
        # Center on screen
        screen = self.screen().geometry()
        x = (screen.width() - self.width()) // 2
        y = (screen.height() - self.height()) // 2
        self.move(x, y)
    
    def _setup_ui(self):
        """Setup main UI layout"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        self.main_layout = QVBoxLayout(central_widget)
        self.main_layout.setContentsMargins(16, 16, 16, 16)
        self.main_layout.setSpacing(16)
        
        # Header
        header = self._create_header()
        self.main_layout.addWidget(header)
        
        # Engine Info Panel
        self.engine_info = EngineInfoWidget()
        self.main_layout.addWidget(self.engine_info)
        
        # Projects Section
        projects_header = QHBoxLayout()
        projects_label = QLabel(tr("main_window.project_section_title"))
        projects_label.setFont(QFont("Segoe UI", 14, QFont.Bold))
        projects_label.setStyleSheet("color: #ffffff; margin-top: 8px;")
        projects_header.addWidget(projects_label)
        projects_header.addStretch()

        add_project_btn = QPushButton(tr("main_window.project_add_button"))
        add_project_btn.setStyleSheet("""
            QPushButton {
                background-color: #0078d4;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 6px 12px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #1084d8;
            }
        """)
        add_project_btn.setCursor(Qt.PointingHandCursor)
        add_project_btn.clicked.connect(self._add_project)
        projects_header.addWidget(add_project_btn)
        
        self.main_layout.addLayout(projects_header)
        
        # Scrollable Project Grid
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll_area.setStyleSheet("QScrollArea { border: none; background-color: transparent; }")
        
        self.projects_container = QWidget()
        self.projects_layout = QGridLayout(self.projects_container)
        self.projects_layout.setSpacing(16)
        self.projects_layout.setContentsMargins(0, 0, 0, 0)
        
        scroll_area.setWidget(self.projects_container)
        self.main_layout.addWidget(scroll_area, 1)
        
        # Developer Mode Panel (hidden by default)
        self.dev_panel = None
        self._setup_dev_panel()
    
    def _setup_dev_panel(self):
        """Setup developer mode panel"""
        if not self.config or not self.config.developer_mode:
            return
        
        # Use first installed branch for dev panel
        installed = self.config.mooatoon.installed_branches
        if not installed:
            return
        
        branch_path = self.config.mooatoon.get_branch_path(installed[0])
        
        git_client = GitClient(
            local_path=branch_path,
            remote_url=self.config.mooatoon.git_remote
        )
        
        self.dev_panel = DevPanel(git_client)
        self.dev_panel.status_changed.connect(self._on_git_status_changed)
        self.main_layout.addWidget(self.dev_panel)
    
    def _create_header(self) -> QWidget:
        """Create header widget"""
        header = QWidget()
        layout = QHBoxLayout(header)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # Title
        title = QLabel("MooaToon Launcher")
        title.setFont(QFont("Segoe UI", 20, QFont.Bold))
        title.setStyleSheet("font-size: 20px; color: #ffffff;")
        layout.addWidget(title)
        
        layout.addStretch()
        
        # Settings button
        settings_btn = QPushButton(tr("main_window.settings_button"))
        settings_btn.setMinimumSize(80, 36)
        settings_btn.setStyleSheet("""
            QPushButton {
                background-color: #3d3d3d;
                color: #e0e0e0;
                border: none;
                border-radius: 6px;
                font-size: 14px;
                padding: 0 12px;
            }
            QPushButton:hover {
                background-color: #4d4d4d;
            }
        """)
        settings_btn.setCursor(Qt.PointingHandCursor)
        settings_btn.clicked.connect(self._open_settings)
        layout.addWidget(settings_btn)
        
        return header
    
    def _update_engine_info(self):
        """Update engine info display"""
        if self.config:
            installed = self.config.mooatoon.installed_branches
            self.engine_info.update_versions(installed)
    
    def _load_projects(self):
        """Load and display project cards"""
        if not self.config:
            return
        
        # Clear existing cards
        while self.projects_layout.count():
            item = self.projects_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        # Add project cards in grid
        columns = 4
        for i, project in enumerate(self.config.projects):
            row = i // columns
            col = i % columns
            
            card = ProjectCard(project, i)
            card.launch_requested.connect(self._on_launch_project)
            card.edit_requested.connect(self._edit_project)
            self.projects_layout.addWidget(card, row, col)
        
        # Add stretch
        self.projects_layout.setRowStretch(len(self.config.projects) // columns + 1, 1)
        self.projects_layout.setColumnStretch(columns, 1)
    
    def _add_project(self):
        """Open dialog to add new project"""
        from ui.settings_dialog import ProjectEditDialog
        dialog = ProjectEditDialog(self.config_manager, parent=self)
        if dialog.exec() and dialog.result_project:
            self.config.projects.append(dialog.result_project)
            self.config_manager.save()
            self._load_projects()
    
    def _edit_project(self, index: int):
        """Open dialog to edit project"""
        if not self.config or index >= len(self.config.projects):
            return
        
        from ui.settings_dialog import ProjectEditDialog
        project = self.config.projects[index]
        dialog = ProjectEditDialog(self.config_manager, project, index, self)
        
        if dialog.exec() and dialog.result_project:
            self.config.projects[index] = dialog.result_project
            self.config_manager.save()
            self._load_projects()
    
    def _open_settings(self):
        """Open settings dialog"""
        dialog = SettingsDialog(self.config_manager, self)
        dialog.settings_changed.connect(self._on_settings_changed)
        dialog.exec()
    
    def _on_settings_changed(self):
        """Handle settings changes"""
        self.config = self.config_manager.config
        self._load_projects()
        self._update_engine_info()
        self._update_dev_panel()
    
    def _update_dev_panel(self):
        """Show/hide developer panel based on settings"""
        if not self.config:
            return
        
        if self.config.developer_mode:
            if self.dev_panel is None:
                installed = self.config.mooatoon.installed_branches
                if installed:
                    branch_path = self.config.mooatoon.get_branch_path(installed[0])
                    git_client = GitClient(
                        local_path=branch_path,
                        remote_url=self.config.mooatoon.git_remote
                    )
                    self.dev_panel = DevPanel(git_client)
                    self.dev_panel.status_changed.connect(self._on_git_status_changed)
                    self.main_layout.addWidget(self.dev_panel)
            else:
                self.dev_panel.setVisible(True)
        else:
            if self.dev_panel is not None:
                self.dev_panel.setVisible(False)
    
    def _on_git_status_changed(self):
        """Handle git status changes from dev panel"""
        pass
    
    def _on_launch_project(self, index: int, with_sync: bool):
        """Handle project launch request"""
        if not self.config or index >= len(self.config.projects):
            return
        
        project = self.config.projects[index]
        
        if not os.path.exists(project.uproject):
            QMessageBox.warning(
                self,
                "실행 오류",
                f"프로젝트 파일을 찾을 수 없습니다:\n{project.uproject}"
            )
            return
        
        if with_sync and project.p4_workspace:
            # Sync first, then launch
            self._sync_and_launch(index, project)
        else:
            # Launch directly
            self._launch_project(project.uproject)
    
    def _sync_and_launch(self, index: int, project):
        """Sync project and then launch"""
        card = self._find_project_card(index)
        if card:
            card.set_syncing(True)
        
        self._pending_launch = (index, project.uproject)
        
        p4_client = P4Client(
            port=self.config.p4.port,
            user=self.config.p4.user
        )
        
        # ✅ Progress Dialog (취소 버튼 있음)
        self.sync_progress = QProgressDialog(
            tr("main_window.sync_progress_title"),
            tr("main_window.sync_progress_cancel"),  # ✅ 취소 버튼 유지
            0, 0,
            self
        )
        self.sync_progress.setWindowTitle(tr("main_window.sync_progress_title"))
        self.sync_progress.setWindowModality(Qt.WindowModal)
        self.sync_progress.setMinimumDuration(0)
        self.sync_progress.show()
        
        self.sync_worker = SyncWorker(p4_client, project.p4_workspace, project.uproject)
        self.sync_worker.finished.connect(self._on_sync_finished)
        
        # ✅ canceled 시그널 연결
        self.sync_progress.canceled.connect(self._on_sync_canceled)
        
        self.sync_worker.start()

    def _on_sync_canceled(self):
        """Handle sync cancellation"""
        print("\n" + "⚠️" * 40)
        print("⚠️ [_on_sync_canceled] 호출됨!")
        print("⚠️" * 40 + "\n")
        
        # ✅ SyncWorker가 실행 중인지 확인 (진짜 취소인지 확인)
        if self.sync_worker and self.sync_worker.isRunning():
            print("🛑 진짜 취소 - Worker 종료")
            self.sync_worker.terminate()
            self.sync_worker.wait()
            
            # 카드 상태 복원
            if self._pending_launch:
                index, _ = self._pending_launch
                card = self._find_project_card(index)
                if card:
                    card.set_syncing(False)
                
                self._pending_launch = None
                print("✅ _pending_launch 초기화")
            
            # Progress Dialog 닫기
            if self.sync_progress:
                self.sync_progress.close()
                self.sync_progress = None
        else:
            print("✅ Worker 이미 종료 - finished에서 처리됨 (무시)")
            # _on_sync_finished에서 처리할 것이므로 아무것도 안 함

    def _on_sync_finished(self, success: bool, message: str):
        """Handle sync completion"""
        print("\n" + "🎉" * 10)
        print("🎉 [_on_sync_finished] 호출됨!")
        print(f"success: {success}")
        print(f"message: {message}")
        print("🎉" * 40 + "\n")
        
        # Progress Dialog 닫기
        if self.sync_progress:
            print("Progress Dialog 처리 중...")
            try:
                self.sync_progress.canceled.disconnect(self._on_sync_canceled)
                print("  ✅ canceled 시그널 연결 해제")
            except RuntimeError:
                print("  ⚠️ canceled 시그널 이미 해제됨")
            
            self.sync_progress.close()
            self.sync_progress = None
            print("✅ Progress Dialog 닫힘")
        
        print(f"🔍 _pending_launch: {self._pending_launch}")
        
        if not self._pending_launch:
            print("⚠️ _pending_launch가 None - 종료")
            return
        
        index, uproject_path = self._pending_launch
        self._pending_launch = None
        
        card = self._find_project_card(index)
        if card:
            card.set_syncing(False)
        
        if success:
            sync_info = self._parse_sync_message(message)

            if sync_info['is_up_to_date']:
                status_msg = tr("dialog.sync_complete_up_to_date")
            else:
                status_msg = tr("dialog.sync_complete_updated", count=sync_info['updated_files'])

            # ✅ 기존 메시지가 있으면 닫기
            if self.success_msg:
                print("기존 success_msg 닫기")
                self.success_msg.close()
                self.success_msg = None

            # ✅ 새 메시지 생성
            self.success_msg = QMessageBox(self)
            self.success_msg.setIcon(QMessageBox.Information)
            self.success_msg.setWindowTitle(tr("dialog.sync_complete_title"))
            self.success_msg.setText(status_msg)
            self.success_msg.setStandardButtons(QMessageBox.NoButton)
            self.success_msg.setWindowModality(Qt.NonModal)
            
            # ✅ 가비지 컬렉션 방지
            self.success_msg.setAttribute(Qt.WA_DeleteOnClose, False)
            
            self.success_msg.show()
            
            print(f"📢 알림 표시: {status_msg}")
            print(f"📢 success_msg 객체: {self.success_msg}")
            
            # ✅ lambda로 명시적 호출
            print("⏰ 1초 후 닫기 타이머 설정")
            QTimer.singleShot(1000, lambda: self._close_success_msg())
            
            print("⏰ 1.2초 후 실행 타이머 설정")
            QTimer.singleShot(1200, lambda: self._launch_project(uproject_path))
            
            print("✅ 타이머 설정 완료")
        else:
            QMessageBox.critical(
                self,
                "Sync 실패",
                f"프로젝트 동기화에 실패했습니다:\n\n{message}"
            )

    def _close_success_msg(self):
        """Close success message if it exists"""
        print("\n" + "🔔" * 40)
        print("🔔 [_close_success_msg] 호출됨!")
        print(f"🔔 self.success_msg: {self.success_msg}")
        print("🔔" * 40 + "\n")
        
        if self.success_msg:
            print("📢 알림 닫기 시도...")
            try:
                # ✅ hide() 먼저 호출 (즉시 숨김)
                self.success_msg.hide()
                print("✅ hide() 호출 완료")
                
                # ✅ 그 다음 close()
                self.success_msg.close()
                print("✅ close() 호출 완료")
                
                # ✅ deleteLater()로 메모리에서 제거 예약
                self.success_msg.deleteLater()
                print("✅ deleteLater() 호출 완료")
                
                self.success_msg = None
                print("✅ success_msg = None 설정 완료")
            except Exception as e:
                print(f"❌ 닫기 실패: {e}")
                import traceback
                traceback.print_exc()
        else:
            print("⚠️ success_msg가 None!")
        
        print("🔔 [_close_success_msg] 종료\n")

    def _launch_project(self, uproject_path: str):
        """Launch a project"""
        print("\n" + "🚀" * 40)
        print(f"🚀 [_launch_project] 시작")
        print(f"  uproject_path: {uproject_path}")
        print(f"  파일 존재: {os.path.exists(uproject_path)}")
        print("🚀" * 40 + "\n")
        
        try:
            if not os.path.exists(uproject_path):
                raise FileNotFoundError(f"파일 없음: {uproject_path}")
            
            if os.name == 'nt':
                print("💻 Windows: os.startfile 호출...")
                os.startfile(uproject_path)
                print("✅ os.startfile 완료!")
            else:
                print("💻 Linux/Mac: xdg-open 호출...")
                subprocess.Popen(['xdg-open', uproject_path])
                print("✅ subprocess.Popen 완료!")
            
            print("🎉 프로젝트 실행 성공!\n")
        
        except Exception as e:
            print(f"❌ 실행 에러: {e}\n")
            import traceback
            traceback.print_exc()
            
            QMessageBox.critical(
                self,
                "실행 오류",
                f"프로젝트 실행 중 오류가 발생했습니다:\n{str(e)}"
            )
        
        print("🏁 [_launch_project] 종료\n")

    def _parse_sync_message(self, message: str) -> dict:
        """Parse P4 sync output to extract useful info"""
        result = {
            'updated_files': 0,
            'is_up_to_date': False
        }
        
        if "이미 최신" in message or "up-to-date" in message.lower():
            result['is_up_to_date'] = True
        else:
            # Count files (rough estimate)
            lines = message.split('\n')
            result['updated_files'] = len([l for l in lines if l.strip() and not l.startswith('=')])
        
        return result
    
    def _show_brief_message(self, title: str, text: str, duration_ms: int = 1500):
        """Show message that auto-closes after duration"""
        print(f"🔍 [_show_brief_message] 시작")
        print(f"  title: {title}")
        print(f"  text: {text}")
        print(f"  duration_ms: {duration_ms}")
        
        try:
            msg = QMessageBox(self)
            msg.setIcon(QMessageBox.Information)
            msg.setWindowTitle(title)
            msg.setText(text)
            msg.setStandardButtons(QMessageBox.NoButton)
            msg.setWindowModality(Qt.NonModal)
            msg.show()
            
            print(f"✅ QMessageBox 표시됨")
            
            # 자동 닫기
            print(f"⏰ QTimer.singleShot 설정 ({duration_ms}ms)...")
            QTimer.singleShot(duration_ms, msg.close)
            print(f"✅ QTimer 설정 완료")
        
        except Exception as e:
            print(f"❌ _show_brief_message 에러: {e}")
            import traceback
            traceback.print_exc()
        
        print(f"🏁 [_show_brief_message] 종료")
    
    def _find_project_card(self, index: int) -> ProjectCard:
        """Find project card by index"""
        for i in range(self.projects_layout.count()):
            item = self.projects_layout.itemAt(i)
            if item and item.widget():
                card = item.widget()
                if isinstance(card, ProjectCard) and card.index == index:
                    return card
        return None