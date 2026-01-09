"""
MooaToon Engine Installer Dialog
독립 설치 다이얼로그 - 비모달, QProcess 기반
"""

import os
import sys
from pathlib import Path
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGroupBox,
    QCheckBox, QLineEdit, QPushButton, QTextEdit,
    QProgressBar, QLabel, QFileDialog, QMessageBox
)
from PySide6.QtCore import Qt, Signal, QProcess
from core.config import ConfigManager, MOOATOON_BRANCHES
from i18n import tr


class EngineInstallerDialog(QDialog):
    """엔진 설치 독립 다이얼로그"""
    
    installation_finished = Signal(bool)  # success
    
    def __init__(self, config_manager: ConfigManager, parent=None):
        super().__init__(parent)
        self.config_manager = config_manager
        self.process = None
        self.current_branch = None
        self.install_queue = []

        # ★ 스타일시트 강제 적용
        from core.utils import load_stylesheet
        stylesheet = load_stylesheet()
        if stylesheet:
            self.setStyleSheet(stylesheet)
        
        self.setWindowTitle(tr("engine_installer.dialog_title"))
        self.setModal(False)  # 비모달
        self.setMinimumSize(600, 500)
        
        self._init_ui()
        self._load_installed_engines()
    
    def _init_ui(self):
        """UI 초기화"""
        layout = QVBoxLayout(self)
        
        # 브랜치 선택
        branch_group = self._create_branch_selection()
        layout.addWidget(branch_group)
        
        # 경로 설정
        path_group = self._create_path_settings()
        layout.addWidget(path_group)
        
        # 진행 상황
        progress_group = self._create_progress_display()
        layout.addWidget(progress_group)
        
        # 버튼
        button_layout = self._create_buttons()
        layout.addLayout(button_layout)
    
    def _create_branch_selection(self) -> QGroupBox:
        """브랜치 선택 UI"""
        group = QGroupBox(tr("engine_installer.group_branch"))
        layout = QVBoxLayout()

        self.branch_checkboxes = {}
        for branch in MOOATOON_BRANCHES:
            checkbox = QCheckBox(tr("engine_installer.branch_checkbox", branch=branch))
            checkbox.stateChanged.connect(self._on_branch_changed)
            self.branch_checkboxes[branch] = checkbox
            layout.addWidget(checkbox)

        group.setLayout(layout)
        return group
    
    def _create_path_settings(self) -> QGroupBox:
        """경로 설정 UI"""
        group = QGroupBox(tr("engine_installer.group_path"))
        layout = QVBoxLayout()

        # 기본 경로
        default_layout = QHBoxLayout()
        default_layout.addWidget(QLabel(tr("engine_installer.path_default_label")))
        self.default_path_edit = QLineEdit()
        self.default_path_edit.setReadOnly(True)
        default_layout.addWidget(self.default_path_edit)

        browse_btn = QPushButton(tr("engine_installer.path_browse"))
        browse_btn.setStyleSheet("QPushButton { background-color: #3d3d3d; color: #e0e0e0; border: none; border-radius: 4px; padding: 8px 16px; } QPushButton:hover { background-color: #4d4d4d; }")
        browse_btn.clicked.connect(self._browse_default_path)
        default_layout.addWidget(browse_btn)
        layout.addLayout(default_layout)
        
        # 미리보기
        self.path_preview = QLabel()
        self.path_preview.setWordWrap(True)
        self.path_preview.setStyleSheet("QLabel { color: #666; font-size: 11px; }")
        layout.addWidget(self.path_preview)
        
        group.setLayout(layout)
        return group
    
    def _create_progress_display(self) -> QGroupBox:
        """진행 상황 표시 UI"""
        group = QGroupBox(tr("engine_installer.group_progress"))
        layout = QVBoxLayout()

        # 현재 작업
        self.status_label = QLabel(tr("engine_installer.progress_waiting"))
        layout.addWidget(self.status_label)
        
        # 진행률
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)  # 무한 진행
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)
        
        # 로그
        self.log_display = QTextEdit()
        self.log_display.setReadOnly(True)
        self.log_display.setMaximumHeight(200)
        layout.addWidget(self.log_display)
        
        group.setLayout(layout)
        return group
    
    def _create_buttons(self) -> QHBoxLayout:
        """버튼 생성"""
        layout = QHBoxLayout()
        layout.addStretch()

        self.install_btn = QPushButton(tr("engine_installer.button_install"))
        self.install_btn.clicked.connect(self._start_installation)
        layout.addWidget(self.install_btn)

        self.cancel_btn = QPushButton(tr("engine_installer.button_cancel"))
        self.cancel_btn.setStyleSheet("QPushButton { background-color: #3d3d3d; color: #e0e0e0; border: none; border-radius: 4px; padding: 8px 16px; } QPushButton:hover { background-color: #4d4d4d; }")
        self.cancel_btn.clicked.connect(self._cancel_installation)
        layout.addWidget(self.cancel_btn)

        self.close_btn = QPushButton(tr("engine_installer.button_close"))
        self.close_btn.setStyleSheet("QPushButton { background-color: #3d3d3d; color: #e0e0e0; border: none; border-radius: 4px; padding: 8px 16px; } QPushButton:hover { background-color: #4d4d4d; }")
        self.close_btn.clicked.connect(self.accept)
        layout.addWidget(self.close_btn)

        return layout
    
    def _load_installed_engines(self):
        """이미 설치된 엔진 체크박스 비활성화"""
        if not self.config_manager.config:
            return
        
        installed = self.config_manager.config.mooatoon.installed_branches
        for branch, checkbox in self.branch_checkboxes.items():
            if branch in installed:
                checkbox.setEnabled(False)
                checkbox.setChecked(True)
                checkbox.setText(tr("engine_installer.branch_installed", branch=branch))
        
        # 기본 경로 로드
        default_root = self.config_manager.config.mooatoon.local_root
        self.default_path_edit.setText(default_root)
        self._update_path_preview()
    
    def _on_branch_changed(self):
        """브랜치 선택 변경 시"""
        self._update_path_preview()
        
        # 설치 버튼 활성화 여부
        has_selection = any(
            cb.isChecked() and cb.isEnabled() 
            for cb in self.branch_checkboxes.values()
        )
        self.install_btn.setEnabled(has_selection and not self.process)
    
    def _update_path_preview(self):
        """경로 미리보기 업데이트"""
        default_root = self.default_path_edit.text()
        if not default_root:
            self.path_preview.setText(tr("engine_installer.path_preview_set_default"))
            return

        selected = [
            branch for branch, cb in self.branch_checkboxes.items()
            if cb.isChecked() and cb.isEnabled()
        ]

        if not selected:
            self.path_preview.setText(tr("engine_installer.path_preview_select_branch"))
            return
        
        preview_text = tr("engine_installer.path_preview_header")
        for branch in selected:
            path = os.path.join(default_root, branch)
            preview_text += f"  • {branch}: {path}\n"

        self.path_preview.setText(preview_text)
    
    def _browse_default_path(self):
        """기본 경로 선택"""
        current = self.default_path_edit.text()
        path = QFileDialog.getExistingDirectory(
            self, "MooaToon 설치 폴더 선택", current
        )
        if path:
            self.default_path_edit.setText(path)
            self._update_path_preview()
    
    def _start_installation(self):
        """설치 시작"""
        # 선택된 브랜치 수집
        selected = [
            branch for branch, cb in self.branch_checkboxes.items()
            if cb.isChecked() and cb.isEnabled()
        ]
        
        if not selected:
            QMessageBox.warning(self, tr("common.warning"), tr("common.select_branch"))
            return

        default_root = self.default_path_edit.text()
        if not default_root:
            QMessageBox.warning(self, tr("common.warning"), tr("common.set_install_path"))
            return
        
        # 경로 유효성 검사
        if not os.path.exists(default_root):
            reply = QMessageBox.question(
                self, tr("common.ok"),
                tr("common.path_not_exist", path=default_root),
                QMessageBox.Yes | QMessageBox.No
            )
            if reply == QMessageBox.Yes:
                try:
                    os.makedirs(default_root)
                except Exception as e:
                    QMessageBox.critical(self, tr("common.error"), tr("common.path_create_failed", error=str(e)))
                    return
            else:
                return
        
        # 각 브랜치별로 이미 설치되어 있는지 확인
        already_installed = []
        need_install = []
        
        for branch in selected:
            if self.config_manager.check_engine_installed(branch, default_root):
                already_installed.append(branch)
            else:
                need_install.append(branch)
        
        # 이미 설치된 것만 있는 경우
        if already_installed and not need_install:
            branches_text = ""
            for branch in already_installed:
                branch_path = os.path.join(default_root, branch)
                branches_text += f"• MooaToon {branch}\n  {branch_path}\n"

            reply = QMessageBox.question(
                self, tr("common.already_installed_title"),
                tr("common.already_installed_message", branches=branches_text),
                QMessageBox.Yes | QMessageBox.No
            )
            
            if reply == QMessageBox.Yes:
                # config 업데이트 (local_root)
                if self.config_manager.config:
                    self.config_manager.config.mooatoon.local_root = default_root
                    self.config_manager.save()
                
                # config에 등록만
                success_count = 0
                for branch in already_installed:
                    branch_path = os.path.join(default_root, branch)
                    if self.config_manager.add_engine(branch, branch_path):
                        success_count += 1
                
                if success_count > 0:
                    QMessageBox.information(
                        self, tr("common.installation_complete"),
                        tr("common.engines_registered", count=success_count)
                    )
                    self.installation_finished.emit(True)
                    self.accept()
            return
        
        # 일부는 설치됨, 일부는 설치 필요
        if already_installed:
            installed_text = ""
            for branch in already_installed:
                installed_text += f"• MooaToon {branch}\n"

            to_install_text = ""
            if need_install:
                for branch in need_install:
                    to_install_text += f"• MooaToon {branch}\n"

            reply = QMessageBox.question(
                self, tr("common.installation_confirm"),
                tr("common.partial_installed_message", installed=installed_text, to_install=to_install_text),
                QMessageBox.Yes | QMessageBox.No
            )
            
            if reply != QMessageBox.Yes:
                return
            
            # 이미 설치된 것은 config에 등록
            if self.config_manager.config:
                self.config_manager.config.mooatoon.local_root = default_root
                self.config_manager.save()
            
            for branch in already_installed:
                branch_path = os.path.join(default_root, branch)
                self.config_manager.add_engine(branch, branch_path)
        
        # 설치가 필요한 브랜치만 큐에 추가
        self.install_queue = need_install.copy()
        
        if not self.install_queue:
            # 모두 이미 설치됨
            self.installation_finished.emit(True)
            self.accept()
            return
        
        # config 업데이트 (local_root)
        if self.config_manager.config:
            self.config_manager.config.mooatoon.local_root = default_root
            self.config_manager.save()
        
        # UI 상태 변경
        self.install_btn.setEnabled(False)
        self.close_btn.setEnabled(False)
        for checkbox in self.branch_checkboxes.values():
            checkbox.setEnabled(False)
        
        # 로그 초기화
        self.log_display.clear()
        self.progress_bar.setVisible(True)
        
        # 첫 번째 브랜치 설치 시작
        self._install_next_branch()
    
    def _install_next_branch(self):
        """큐에서 다음 브랜치 설치"""
        if not self.install_queue:
            # 모든 설치 완료
            self._installation_complete()
            return
        
        self.current_branch = self.install_queue.pop(0)
        branch_path = os.path.join(
            self.default_path_edit.text(),
            self.current_branch
        )
        
        self.status_label.setText(tr("engine_installer.progress_installing", branch=self.current_branch))
        self._append_log(f"\n{'='*50}")
        self._append_log(tr("engine_installer.log_install_start", branch=self.current_branch))
        self._append_log(tr("engine_installer.log_install_path", path=branch_path))
        self._append_log(f"{'='*50}\n")
        
        # Git clone
        self._run_git_clone(branch_path)
    
    def _run_git_clone(self, branch_path: str):
        """Git clone 실행 (스마트 체크 포함)"""
        import shutil
        import stat
        import os
        
        if not self.config_manager.config:
            self._append_log("❌ 설정을 불러올 수 없습니다.")
            self._install_next_branch()
            return
        
        # ★ Git 설치 확인
        from core.utils import check_git_installed
        git_installed, git_info = check_git_installed()
        
        if not git_installed:
            self._append_log("❌ Git이 설치되어 있지 않습니다!")
            self._append_log(f"   상세: {git_info}")
            self._append_log("   다운로드: https://git-scm.com/download/win")
            
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.critical(
                self,
                tr("common.git_not_installed_title"),
                tr("common.git_not_installed_message")
            )
            
            self._installation_complete_with_error()
            return
        
        git_remote = self.config_manager.config.mooatoon.git_remote
        
        if not git_remote:
            self._append_log("❌ Git 저장소 URL이 설정되지 않았습니다.")
            self._install_next_branch()
            return
        
        path = Path(branch_path)
        
        # 1. 폴더가 비어있는지 확인
        if not path.exists():
            self._append_log(f"📁 폴더 생성: {branch_path}")
            path.mkdir(parents=True, exist_ok=True)
            self._start_git_clone(branch_path, git_remote)
            return
        
        # 폴더 내용 확인
        contents = list(path.iterdir())
        
        if not contents:
            # 빈 폴더 → clone 실행
            self._append_log(f"📁 빈 폴더 확인 → Git clone 실행")
            self._start_git_clone(branch_path, git_remote)
            return
        
        # 2. 폴더가 비어있지 않음 → Git 저장소 상태 확인
        self._append_log(f"📁 기존 폴더 발견 → Git 상태 확인 중...")
        
        git_complete, file_count = self._check_git_repository_complete(branch_path)
        
        if git_complete:
            # 온전함 → skip
            self._run_setup_bat(branch_path)
        else:
            # 불완전 → Git으로 정리 시도
            self._append_log(f"⚠️ Git 저장소 불완전 → 정리 후 재설치")
            
            # 방법 1: Git clean으로 정리
            if self._try_git_clean(branch_path):
                self._append_log(f"✓ Git clean 완료 → Clone 재시도")
                self._start_git_clone(branch_path, git_remote)
            else:
                # 방법 2: 정리 실패 시 폴더 삭제
                try:
                    self._append_log(f"🗑️ 폴더 강제 삭제 중...")
                    self._remove_readonly_and_delete(Path(branch_path))
                    self._append_log(f"✓ 삭제 완료")
                    
                    Path(branch_path).mkdir(parents=True, exist_ok=True)
                    self._start_git_clone(branch_path, git_remote)
                    
                except Exception as e:
                    self._append_log(f"❌ 폴더 삭제 실패: {e}")
                    self._install_next_branch()

    def _installation_complete_with_error(self):
        """설치 실패로 종료"""
        self.status_label.setText(tr("engine_installer.progress_install_failed"))
        self.progress_bar.setVisible(False)
        
        self.close_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        self.install_btn.setEnabled(True)
        
        for checkbox in self.branch_checkboxes.values():
            checkbox.setEnabled(True)
        
        self.installation_finished.emit(False)

    def _try_git_clean(self, branch_path: str) -> bool:
        """Git clean으로 작업 디렉토리 정리"""
        import subprocess
        from pathlib import Path
        
        path = Path(branch_path)
        
        if not (path / ".git").exists():
            return False
        
        try:
            # Git clean -fdx (모든 추적 안되는 파일 삭제)
            result = subprocess.run(
                ["git", "clean", "-fdx"],
                cwd=str(path),
                capture_output=True,
                text=True,
                timeout=30,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            )
            
            if result.returncode == 0:
                # Git reset --hard로 추적 파일 복원
                subprocess.run(
                    ["git", "reset", "--hard", "HEAD"],
                    cwd=str(path),
                    capture_output=True,
                    timeout=10,
                    creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
                )
                return True
            
        except Exception as e:
            self._append_log(f"  ⚠️ Git clean 실패: {e}")
        
        return False


    def _remove_readonly_and_delete(self, path: Path):
        """
        읽기 전용 속성을 제거하고 폴더 삭제 (Windows 안전 삭제)
        """
        import shutil
        import stat
        import os
        
        def remove_readonly(func, path, excinfo):
            """읽기 전용 파일 삭제 에러 핸들러"""
            try:
                # 읽기 전용 속성 제거
                os.chmod(path, stat.S_IWRITE)
                # 다시 삭제 시도
                func(path)
            except Exception as e:
                self._append_log(f"  ⚠️ 파일 삭제 실패: {path} - {e}")
        
        # shutil.rmtree에 에러 핸들러 전달
        shutil.rmtree(path, onerror=remove_readonly)


    def _check_git_repository_complete(self, branch_path: str) -> tuple[bool, int]:
        """
        Git 저장소가 온전한지 확인 (병렬 검사)
        
        Returns:
            (완전한지여부, 파일개수)
        """
        import subprocess
        from pathlib import Path
        from concurrent.futures import ThreadPoolExecutor, as_completed
        
        path = Path(branch_path)
        
        if not (path / ".git").exists():
            self._append_log("  ⚠️ .git 폴더 없음")
            return False, 0
        
        try:
            # 1. HEAD commit 확인
            result = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=str(path),
                capture_output=True,
                text=True,
                timeout=10,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            )
            
            if result.returncode != 0:
                self._append_log("  ⚠️ HEAD commit 없음")
                return False, 0
            
            commit_hash = result.stdout.strip()[:8]
            
            # 2. Git 추적 파일 목록
            result = subprocess.run(
                ["git", "ls-files"],
                cwd=str(path),
                capture_output=True,
                text=True,
                timeout=30,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            )
            
            if result.returncode != 0:
                self._append_log("  ⚠️ git ls-files 실패")
                return False, 0
            
            tracked_files = [line.strip() for line in result.stdout.strip().split('\n') if line.strip()]
            total_files = len(tracked_files)
            
            if total_files < 100:
                self._append_log(f"  ⚠️ 파일이 너무 적음 ({total_files}개)")
                return False, total_files
            
            # 3. 병렬로 파일 존재 확인
            self._append_log(f"  🔍 파일 존재 검사 중... (총 {total_files}개)")
            
            def check_file(file_path):
                return (path / file_path).exists()
            
            missing_files = []
            checked = 0
            
            # 최대 10개 스레드로 병렬 검사
            with ThreadPoolExecutor(max_workers=10) as executor:
                futures = {executor.submit(check_file, f): f for f in tracked_files}
                
                for future in as_completed(futures):
                    file_path = futures[future]
                    checked += 1
                    
                    try:
                        if not future.result():
                            missing_files.append(file_path)
                            
                            # 누락 10개 이상이면 조기 종료
                            if len(missing_files) > 10:
                                executor.shutdown(wait=False, cancel_futures=True)
                                self._append_log(f"  ⚠️ 누락 파일 10개 초과 → 검사 중단")
                                break
                        
                        # 진행 상황 표시 (10%마다)
                        if checked % max(1, total_files // 10) == 0:
                            progress = (checked / total_files) * 100
                            self._append_log(f"  ... {progress:.0f}% ({checked}/{total_files})")
                            
                    except Exception:
                        missing_files.append(file_path)
            
            # 4. 결과 판단
            if missing_files:
                self._append_log(f"  ⚠️ 누락된 파일: {len(missing_files)}개")
                for file in missing_files[:5]:
                    self._append_log(f"    - {file}")
                if len(missing_files) > 5:
                    self._append_log(f"    ... 외 {len(missing_files) - 5}개")
                return False, total_files
            
            self._append_log(f"  ✅ Commit: {commit_hash}, 파일: {total_files}개 (모두 존재)")
            return True, total_files
            
        except Exception as e:
            self._append_log(f"  ⚠️ Git 확인 오류: {e}")
            return False, 0


    def _start_git_clone(self, branch_path: str, git_remote: str):
        """실제 Git clone 실행"""
        # QProcess 설정
        self.process = QProcess(self)
        self.process.readyReadStandardOutput.connect(self._on_stdout)
        self.process.readyReadStandardError.connect(self._on_stderr)
        self.process.finished.connect(self._on_clone_finished)
        
        # Git clone 명령
        self.process.setWorkingDirectory(os.path.dirname(branch_path))
        args = [
            "clone",
            "--branch", self.current_branch,
            "--depth", "1",
            git_remote,
            branch_path
        ]
        
        self._append_log(f"$ git {' '.join(args)}\n")
        self.process.start("git", args)
    
    def _on_clone_finished(self, exit_code: int):
        """Git clone 완료"""
        branch_path = os.path.join(
            self.default_path_edit.text(),
            self.current_branch
        )
        
        if exit_code != 0:
            self._append_log(f"\n❌ Git clone 실패 (exit code: {exit_code})")
            
            # ★ 네트워크 에러 상세 안내
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(
                self,
                tr("common.git_clone_failed"),
                tr("common.git_clone_failed_message", branch=self.current_branch)
            )
            
            self._install_next_branch()
            return
        
        # Git clone 완료 확인
        is_complete, file_count = self._check_git_repository_complete(branch_path)
        
        if not is_complete:
            self._append_log(f"\n❌ Git clone 불완전 - 파일이 부족합니다")
            self._install_next_branch()
            return
        
        self._append_log(f"\n✅ Git clone 완료 (파일 {file_count}개)")
        
        # Setup.bat 실행
        self._run_setup_bat(branch_path)

    def _is_git_clone_complete(self, branch_path: str) -> bool:
        """Git clone이 완료되었는지 확인"""
        import subprocess
        from pathlib import Path
        
        path = Path(branch_path)
        
        # 1. .git 폴더 존재
        if not (path / ".git").exists():
            self._append_log("  ⚠️ .git 폴더 없음")
            return False
        
        try:
            # 2. HEAD commit 확인
            result = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=str(path),
                capture_output=True,
                text=True,
                timeout=10,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            )
            
            if result.returncode != 0 or not result.stdout.strip():
                self._append_log("  ⚠️ HEAD commit 없음")
                return False
            
            commit_hash = result.stdout.strip()[:8]
            
            # 3. 추적 파일 개수 확인
            result = subprocess.run(
                ["git", "ls-files"],
                cwd=str(path),
                capture_output=True,
                text=True,
                timeout=30,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            )
            
            if result.returncode != 0:
                self._append_log("  ⚠️ git ls-files 실행 실패")
                return False
            
            file_count = len([line for line in result.stdout.strip().split('\n') if line])
            
            self._append_log(f"  ✓ Commit: {commit_hash}, 파일: {file_count}개")
            
            # MooaToon은 최소 100개 이상
            if file_count < 100:
                self._append_log(f"  ⚠️ 파일이 너무 적음 (최소 100개 필요)")
                return False
            
            return True
            
        except subprocess.TimeoutExpired:
            self._append_log("  ⚠️ Git 명령 시간 초과")
            return False
        except Exception as e:
            self._append_log(f"  ⚠️ Git 확인 오류: {e}")
            return False
    
    def _run_setup_bat(self, branch_path: str):
        """Setup.bat 실행"""
        setup_bat = os.path.join(branch_path, "_0_0_Install_Latest_MooaToon_Precompiled_And_Override_All_Modified_Files.bat")
        
        if not os.path.exists(setup_bat):
            self._append_log(f"❌ 배치 파일을 찾을 수 없습니다: {setup_bat}")
            self._install_next_branch()
            return
        
        self._append_log(f"\n{'='*50}")
        self._append_log(f"MooaToon 설치 배치 파일 실행 중...")
        self._append_log(tr("engine_installer.log_install_path", path=setup_bat))
        self._append_log(f"{'='*50}\n")
        
        # ★ QProcess가 없으면 새로 생성
        if self.process is None:
            self.process = QProcess(self)
            self.process.readyReadStandardOutput.connect(self._on_stdout)
            self.process.readyReadStandardError.connect(self._on_stderr)
        else:
            # 기존 연결 해제
            try:
                self.process.finished.disconnect()
            except:
                pass
        
        # Setup.bat 완료 시그널 연결
        self.process.finished.connect(self._on_setup_finished)
        
        self.process.setWorkingDirectory(branch_path)
        
        # ★ 채널 모드 설정 (stderr도 stdout으로)
        self.process.setProcessChannelMode(QProcess.MergedChannels)
        
        # ★ 자동 Yes 응답 (사용자 입력 대기 방지)
        batch_name = "_0_0_Install_Latest_MooaToon_Precompiled_And_Override_All_Modified_Files.bat"
        
        # echo Y 사용
        self.process.start("cmd.exe", ["/c", f"echo Y | {batch_name}"])
        
        # 프로세스 시작 확인
        if not self.process.waitForStarted(5000):
            self._append_log(f"❌ 배치 파일 실행 실패: {self.process.errorString()}")
            self._install_next_branch()
            return
        
        self._append_log(f"✓ 프로세스 시작됨 (PID: {self.process.processId()})")
        self._append_log(f"⏳ 엔진 설치 중... (완료까지 오래 걸릴 수 있습니다)\n")
    
    def _on_setup_finished(self, exit_code: int):
        """Setup.bat 완료"""
        branch_path = os.path.join(
            self.default_path_edit.text(),
            self.current_branch
        )
        
        # UnrealEditor.exe 존재 여부로 설치 성공 판단
        is_installed = self.config_manager.check_engine_installed(
            self.current_branch,
            self.default_path_edit.text()
        )
        
        if is_installed:
            self._append_log("\n✅ 엔진 설치 완료 (UnrealEditor.exe 확인됨)")
            
            # config에 등록
            if self.config_manager.config:
                installed = self.config_manager.config.mooatoon.installed_branches
                if self.current_branch not in installed:
                    installed.append(self.current_branch)
                    self.config_manager.save()
                    self._append_log(f"✓ Config에 {self.current_branch} 등록됨")
        else:
            if exit_code != 0:
                self._append_log(f"\n❌ Setup.bat 실패 (exit code: {exit_code})")
            else:
                self._append_log(f"\n⚠️ Setup.bat은 완료되었으나 UnrealEditor.exe를 찾을 수 없습니다")
            expected_path = f"{branch_path}/MooaToon-Engine-Precompiled/Windows/Engine/Binaries/Win64/UnrealEditor.exe"
            self._append_log(tr("engine_installer.log_expected_path", path=expected_path))
        
        # 다음 브랜치 설치
        self.process = None
        self._install_next_branch()
    
    def _installation_complete(self):
        """모든 설치 완료"""
        self.status_label.setText(tr("engine_installer.progress_all_complete"))
        self.progress_bar.setVisible(False)
        self._append_log(f"\n{'='*50}")
        self._append_log(tr("engine_installer.log_install_complete"))

        # 최종 installed_branches 확인 로그
        if self.config_manager.config:
            final_list = self.config_manager.config.mooatoon.installed_branches
            engines = ', '.join(final_list) if final_list else tr("engine_installer.log_no_engines")
            self._append_log(tr("engine_installer.log_registered_engines", engines=engines))

        self._append_log(f"{'='*50}\n")
        
        # UI 복구
        self.close_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        
        # config 저장 확인
        if self.config_manager.config:
            self.config_manager.save()
        
        # 시그널 발송 (UI 갱신 트리거)
        self.installation_finished.emit(True)

        QMessageBox.information(
            self, tr("common.installation_complete"),
            tr("common.installation_complete_message")
        )
    
    def _cancel_installation(self):
        """설치 취소"""
        if not self.process:
            self.reject()
            return
        
        reply = QMessageBox.question(
            self, tr("common.ok"),
            tr("common.cancel_installation"),
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            if self.process:
                self.process.kill()
                self.process = None
            self.install_queue.clear()
            self._append_log(f"\n❌ {tr('engine_installer.log_user_cancelled')}")
            self.status_label.setText(tr("engine_installer.progress_cancelled"))
            self.progress_bar.setVisible(False)
            self.close_btn.setEnabled(True)
    
    def _on_stdout(self):
        """표준 출력 처리"""
        if self.process:
            data = self.process.readAllStandardOutput()
            text = bytes(data).decode("cp949", errors="ignore")  # Windows 한글
            self._append_log(text)
    
    def _on_stderr(self):
        """표준 에러 처리"""
        if self.process:
            data = self.process.readAllStandardError()
            text = bytes(data).decode("cp949", errors="ignore")
            self._append_log(text)
    
    def _append_log(self, text: str):
        """로그 추가"""
        self.log_display.append(text)
        # 자동 스크롤
        scrollbar = self.log_display.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
    
    def closeEvent(self, event):
        """닫기 이벤트"""
        if self.process and self.process.state() == QProcess.Running:
            reply = QMessageBox.question(
                self, tr("common.ok"),
                tr("common.installation_in_progress"),
                QMessageBox.Yes | QMessageBox.No
            )

            if reply == QMessageBox.No:
                event.ignore()
                return

        event.accept()
