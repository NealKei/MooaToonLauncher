"""
Developer Mode Panel for MooaToon Launcher
Handles Git operations UI for developers
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QMessageBox, QComboBox,
    QProgressDialog, QApplication
)
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QFont

from core.git_client import GitClient
from i18n import tr


class GitWorker(QThread):
    """Background worker for git operations"""
    finished = Signal(bool, str)
    progress = Signal(str)
    
    def __init__(self, git_client: GitClient, operation: str, **kwargs):
        super().__init__()
        self.git_client = git_client
        self.operation = operation
        self.kwargs = kwargs
    
    def run(self):
        try:
            if self.operation == "clone":
                self.progress.emit(tr("dev_panel.cloning_progress"))
                success, msg = self.git_client.clone()
                self.finished.emit(success, msg)

            elif self.operation == "fetch":
                self.progress.emit(tr("dev_panel.fetching_progress"))
                success, msg = self.git_client.fetch_remote()
                self.finished.emit(success, msg)

            elif self.operation == "checkout":
                tag = self.kwargs.get("tag")
                self.progress.emit(tr("dev_panel.checkout_progress", tag=tag))
                success, msg = self.git_client.checkout_tag(tag)
                self.finished.emit(success, msg)

            elif self.operation == "pull":
                self.progress.emit(tr("dev_panel.pull_progress"))
                success, msg = self.git_client.pull()
                self.finished.emit(success, msg)

            elif self.operation == "check_update":
                self.progress.emit(tr("dev_panel.check_update_progress"))
                has_update, latest_tag, msg = self.git_client.check_for_updates()
                self.finished.emit(has_update, f"{latest_tag}|{msg}" if latest_tag else msg)

        except Exception as e:
            self.finished.emit(False, str(e))


class DevPanel(QFrame):
    """Developer mode panel with Git controls"""
    
    status_changed = Signal()
    
    def __init__(self, git_client: GitClient, parent=None):
        super().__init__(parent)
        self.git_client = git_client
        self.worker = None
        self._latest_tag = None
        self._setup_ui()
        self._check_repo_state()
    
    def _setup_ui(self):
        self.setStyleSheet("""
            DevPanel {
                background-color: #252525;
                border: 1px solid #3d3d3d;
                border-radius: 8px;
            }
        """)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        
        # Header
        header_layout = QHBoxLayout()

        title = QLabel(tr("dev_panel.title"))
        title.setFont(QFont("Segoe UI", 14, QFont.Bold))
        title.setStyleSheet("color: #ffb300;")
        header_layout.addWidget(title)

        header_layout.addStretch()

        # Refresh button
        refresh_btn = QPushButton(tr("dev_panel.refresh"))
        refresh_btn.setMinimumSize(80, 32)
        refresh_btn.setStyleSheet("""
            QPushButton {
                background-color: #3d3d3d;
                color: #e0e0e0;
                border: none;
                border-radius: 4px;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #4d4d4d;
            }
        """)
        refresh_btn.clicked.connect(self._refresh_status)
        header_layout.addWidget(refresh_btn)
        
        layout.addLayout(header_layout)
        
        # Git Status Section
        status_frame = QFrame()
        status_frame.setStyleSheet("""
            QFrame {
                background-color: #2d2d2d;
                border-radius: 6px;
                padding: 8px;
            }
        """)
        status_layout = QVBoxLayout(status_frame)
        status_layout.setContentsMargins(12, 12, 12, 12)
        status_layout.setSpacing(8)
        
        # Status labels
        self.git_status_label = QLabel(tr("dev_panel.git_status_checking"))
        self.git_status_label.setStyleSheet("color: #a0a0a0; font-size: 13px;")
        status_layout.addWidget(self.git_status_label)

        self.current_version_label = QLabel(tr("dev_panel.current_version_label", version="-"))
        self.current_version_label.setStyleSheet("color: #e0e0e0; font-size: 13px;")
        status_layout.addWidget(self.current_version_label)

        self.branch_label = QLabel(tr("dev_panel.branch_label", branch="-"))
        self.branch_label.setStyleSheet("color: #a0a0a0; font-size: 13px;")
        status_layout.addWidget(self.branch_label)
        
        layout.addWidget(status_frame)
        
        # Tag Selection
        tag_layout = QHBoxLayout()

        tag_label = QLabel(tr("dev_panel.tag_select_label"))
        tag_label.setStyleSheet("color: #e0e0e0; font-size: 13px;")
        tag_layout.addWidget(tag_label)
        
        self.tag_combo = QComboBox()
        self.tag_combo.setMinimumWidth(200)
        self.tag_combo.setStyleSheet("""
            QComboBox {
                background-color: #2d2d2d;
                border: 1px solid #3d3d3d;
                border-radius: 4px;
                padding: 8px;
                color: #e0e0e0;
                font-size: 13px;
            }
            QComboBox:hover {
                border-color: #5d5d5d;
            }
            QComboBox::drop-down {
                border: none;
                width: 24px;
            }
            QComboBox QAbstractItemView {
                background-color: #2d2d2d;
                border: 1px solid #3d3d3d;
                selection-background-color: #0078d4;
                color: #e0e0e0;
            }
        """)
        tag_layout.addWidget(self.tag_combo, 1)
        
        layout.addLayout(tag_layout)
        
        # Action Buttons
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)

        self.check_update_btn = QPushButton(tr("dev_panel.button_check_update"))
        self.check_update_btn.setMinimumHeight(36)
        self.check_update_btn.setStyleSheet("""
            QPushButton {
                background-color: #3d3d3d;
                color: #e0e0e0;
                border: none;
                border-radius: 6px;
                font-size: 13px;
                padding: 0 16px;
            }
            QPushButton:hover {
                background-color: #4d4d4d;
            }
            QPushButton:disabled {
                background-color: #2d2d2d;
                color: #606060;
            }
        """)
        self.check_update_btn.clicked.connect(self._check_update)
        btn_layout.addWidget(self.check_update_btn)

        self.checkout_btn = QPushButton(tr("dev_panel.button_switch_tag"))
        self.checkout_btn.setMinimumHeight(36)
        self.checkout_btn.setStyleSheet("""
            QPushButton {
                background-color: #0078d4;
                color: white;
                border: none;
                border-radius: 6px;
                font-size: 13px;
                padding: 0 16px;
            }
            QPushButton:hover {
                background-color: #1084d8;
            }
            QPushButton:disabled {
                background-color: #2d2d2d;
                color: #606060;
            }
        """)
        self.checkout_btn.clicked.connect(self._checkout_tag)
        btn_layout.addWidget(self.checkout_btn)

        self.pull_btn = QPushButton(tr("dev_panel.button_pull"))
        self.pull_btn.setMinimumHeight(36)
        self.pull_btn.setStyleSheet("""
            QPushButton {
                background-color: #107c10;
                color: white;
                border: none;
                border-radius: 6px;
                font-size: 13px;
                padding: 0 16px;
            }
            QPushButton:hover {
                background-color: #0e8c0e;
            }
            QPushButton:disabled {
                background-color: #2d2d2d;
                color: #606060;
            }
        """)
        self.pull_btn.clicked.connect(self._pull)
        btn_layout.addWidget(self.pull_btn)
        
        layout.addLayout(btn_layout)
        
        # Update available notification
        self.update_notification = QFrame()
        self.update_notification.setStyleSheet("""
            QFrame {
                background-color: #3d3d00;
                border: 1px solid #ffb300;
                border-radius: 6px;
            }
        """)
        self.update_notification.setVisible(False)
        
        notif_layout = QHBoxLayout(self.update_notification)
        notif_layout.setContentsMargins(12, 8, 12, 8)

        self.update_label = QLabel(tr("dev_panel.update_available"))
        self.update_label.setStyleSheet("color: #ffb300; font-size: 13px;")
        notif_layout.addWidget(self.update_label)

        notif_layout.addStretch()

        update_now_btn = QPushButton(tr("dev_panel.button_update_now"))
        update_now_btn.setStyleSheet("""
            QPushButton {
                background-color: #ffb300;
                color: #1e1e1e;
                border: none;
                border-radius: 4px;
                font-size: 12px;
                padding: 6px 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #ffc107;
            }
        """)
        update_now_btn.clicked.connect(self._update_to_latest)
        notif_layout.addWidget(update_now_btn)
        
        layout.addWidget(self.update_notification)
        
        # Clone needed panel (initially hidden)
        self.clone_panel = QFrame()
        self.clone_panel.setStyleSheet("""
            QFrame {
                background-color: #2d2d2d;
                border: 1px solid #ff9800;
                border-radius: 6px;
            }
        """)
        self.clone_panel.setVisible(False)
        
        clone_layout = QVBoxLayout(self.clone_panel)
        clone_layout.setContentsMargins(16, 16, 16, 16)
        clone_layout.setSpacing(12)

        clone_info = QLabel(tr("dev_panel.no_repo_message"))
        clone_info.setStyleSheet("color: #ff9800; font-size: 13px;")
        clone_info.setAlignment(Qt.AlignCenter)
        clone_layout.addWidget(clone_info)
        
        self.clone_path_label = QLabel("")
        self.clone_path_label.setStyleSheet("color: #a0a0a0; font-size: 12px;")
        self.clone_path_label.setAlignment(Qt.AlignCenter)
        self.clone_path_label.setWordWrap(True)
        clone_layout.addWidget(self.clone_path_label)

        self.clone_btn = QPushButton(tr("dev_panel.button_clone"))
        self.clone_btn.setMinimumHeight(40)
        self.clone_btn.setStyleSheet("""
            QPushButton {
                background-color: #ff9800;
                color: #1e1e1e;
                border: none;
                border-radius: 6px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #ffa726;
            }
            QPushButton:disabled {
                background-color: #5d5d5d;
                color: #909090;
            }
        """)
        self.clone_btn.clicked.connect(self._clone_repo)
        clone_layout.addWidget(self.clone_btn)
        
        layout.addWidget(self.clone_panel)
    
    def _check_repo_state(self):
        """Check if repo exists and show appropriate UI"""
        if not self.git_client.is_git_available():
            self._show_git_not_found()
            return
        
        if self.git_client.is_repo_initialized():
            # Repo exists, show normal UI
            self.clone_panel.setVisible(False)
            self._refresh_status()
        else:
            # Repo doesn't exist, show clone UI
            self._show_clone_needed()
    
    def _show_git_not_found(self):
        """Show git not found error"""
        self.git_status_label.setText(tr("dev_panel.git_status_not_installed"))
        self.git_status_label.setStyleSheet("color: #f44336; font-size: 13px;")
        self._set_buttons_enabled(False)
        self.clone_panel.setVisible(False)
    
    def _show_clone_needed(self):
        """Show clone needed UI"""
        self.git_status_label.setText(tr("dev_panel.git_status_no_repo"))
        self.git_status_label.setStyleSheet("color: #ff9800; font-size: 13px;")
        self.current_version_label.setText(tr("dev_panel.current_version_label", version="-"))
        self.branch_label.setText(tr("dev_panel.branch_label", branch="-"))
        self._set_buttons_enabled(False)
        
        # Update clone panel info
        self.clone_path_label.setText(
            f"Remote: {self.git_client.remote_url}\n"
            f"Local: {self.git_client.local_path}"
        )
        self.clone_panel.setVisible(True)
    
    def _clone_repo(self):
        """Clone the repository"""
        reply = QMessageBox.question(
            self,
            tr("dev_panel.clone_dialog_title"),
            tr("dev_panel.clone_dialog_message", path=self.git_client.local_path),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply != QMessageBox.Yes:
            return

        self.clone_btn.setEnabled(False)
        self.clone_btn.setText(tr("dev_panel.cloning_button_text"))

        self.worker = GitWorker(self.git_client, "clone")
        self.worker.finished.connect(self._on_clone_finished)
        self.worker.start()
    
    def _on_clone_finished(self, success: bool, msg: str):
        """Handle clone result"""
        self.clone_btn.setEnabled(True)
        self.clone_btn.setText(tr("dev_panel.button_clone"))

        if success:
            QMessageBox.information(self, tr("dev_panel.clone_success_title"), msg)
            self._check_repo_state()  # Refresh UI state
            self.status_changed.emit()
        else:
            QMessageBox.critical(self, tr("dev_panel.clone_failed_title"), msg)
    
    def _refresh_status(self):
        """Refresh git status display"""
        status = self.git_client.get_status()

        if status["error"]:
            self.git_status_label.setText(tr("dev_panel.git_status_error", error=status['error']))
            self.git_status_label.setStyleSheet("color: #f44336; font-size: 13px;")
            self._set_buttons_enabled(False)
            return

        self.git_status_label.setText(tr("dev_panel.git_status_connected"))
        self.git_status_label.setStyleSheet("color: #4caf50; font-size: 13px;")

        # Current version
        if status["current_tag"]:
            self.current_version_label.setText(tr("dev_panel.current_version_label", version=status['current_tag']))
        elif status["current_commit"]:
            self.current_version_label.setText(tr("dev_panel.current_commit_label", commit=status['current_commit']))
        else:
            self.current_version_label.setText(tr("dev_panel.current_version_unknown"))

        # Branch
        if status["current_branch"]:
            branch_text = status["current_branch"]
            if status["current_branch"] == "HEAD":
                branch_text = tr("dev_panel.branch_detached")
            self.branch_label.setText(tr("dev_panel.branch_label", branch=branch_text))
        
        # Load tags
        self._load_tags()
        self._set_buttons_enabled(True)
    
    def _load_tags(self):
        """Load available tags into combo box"""
        self.tag_combo.clear()
        tags = self.git_client.get_local_tags()

        if tags:
            self.tag_combo.addItems(tags)

            # Select current tag if exists
            current_tag = self.git_client.get_current_tag()
            if current_tag and current_tag in tags:
                self.tag_combo.setCurrentText(current_tag)
        else:
            self.tag_combo.addItem(tr("dev_panel.no_tags"))
    
    def _set_buttons_enabled(self, enabled: bool):
        """Enable/disable action buttons"""
        self.check_update_btn.setEnabled(enabled)
        self.checkout_btn.setEnabled(enabled)
        self.pull_btn.setEnabled(enabled)
        self.tag_combo.setEnabled(enabled)
    
    def _check_update(self):
        """Check for updates from remote"""
        self._set_buttons_enabled(False)
        
        self.worker = GitWorker(self.git_client, "check_update")
        self.worker.finished.connect(self._on_check_update_finished)
        self.worker.start()
    
    def _on_check_update_finished(self, has_update: bool, result: str):
        """Handle check update result"""
        self._set_buttons_enabled(True)
        self._load_tags()  # Refresh tags after fetch

        if "|" in result:
            latest_tag, msg = result.split("|", 1)
            if has_update:
                self.update_notification.setVisible(True)
                self.update_label.setText(tr("dev_panel.new_version_available", version=latest_tag))
                self._latest_tag = latest_tag
            else:
                self.update_notification.setVisible(False)
                QMessageBox.information(self, tr("dev_panel.check_update_title"), msg)
        else:
            QMessageBox.warning(self, tr("dev_panel.check_update_title"), result)
    
    def _checkout_tag(self):
        """Checkout selected tag"""
        tag = self.tag_combo.currentText()
        if not tag or tag == tr("dev_panel.no_tags"):
            QMessageBox.warning(self, tr("dev_panel.tag_select_title"), tr("dev_panel.tag_select_warning"))
            return

        reply = QMessageBox.question(
            self,
            tr("dev_panel.checkout_title"),
            tr("dev_panel.checkout_message", tag=tag),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply != QMessageBox.Yes:
            return

        self._set_buttons_enabled(False)

        self.worker = GitWorker(self.git_client, "checkout", tag=tag)
        self.worker.finished.connect(self._on_checkout_finished)
        self.worker.start()
    
    def _on_checkout_finished(self, success: bool, msg: str):
        """Handle checkout result"""
        self._set_buttons_enabled(True)
        self._refresh_status()

        if success:
            self.update_notification.setVisible(False)
            QMessageBox.information(self, tr("dev_panel.checkout_title"), msg)
            self.status_changed.emit()
        else:
            QMessageBox.critical(self, tr("dev_panel.checkout_failed_title"), msg)
    
    def _pull(self):
        """Pull latest changes"""
        reply = QMessageBox.question(
            self,
            tr("dev_panel.pull_title"),
            tr("dev_panel.pull_message"),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply != QMessageBox.Yes:
            return

        self._set_buttons_enabled(False)

        self.worker = GitWorker(self.git_client, "pull")
        self.worker.finished.connect(self._on_pull_finished)
        self.worker.start()
    
    def _on_pull_finished(self, success: bool, msg: str):
        """Handle pull result"""
        self._set_buttons_enabled(True)
        self._refresh_status()

        if success:
            QMessageBox.information(self, tr("dev_panel.pull_title"), msg)
            self.status_changed.emit()
        else:
            QMessageBox.critical(self, tr("dev_panel.pull_failed_title"), msg)
    
    def _update_to_latest(self):
        """Update to the latest tag"""
        if hasattr(self, '_latest_tag') and self._latest_tag:
            self.tag_combo.setCurrentText(self._latest_tag)
            self._checkout_tag()
