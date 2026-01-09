"""
MooaToon Launcher - Main Entry Point

A launcher application for managing MooaToon custom Unreal Engine
and project execution with Perforce integration.
"""
import sys
import logging
from pathlib import Path

from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtGui import QIcon

from core.config import ConfigManager
from ui.main_window import MainWindow
from ui.setup_dialog import SetupDialog
from i18n import init_i18n, tr

from ui.main_window import MainWindow
from core.utils import (
    get_resource_path,
    check_git_installed,
    check_p4_installed,
    apply_stylesheet
)

def setup_logging():
    """setup Log File and Logging Configuration"""
    log_dir = Path.home() /"Document" / "MooaToonLauncher" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    
    log_file = log_dir / "launcher.log"
    
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s [%(levelname)s] %(message)s',
        handlers=[
            logging.FileHandler(log_file, encoding='utf-8'),
            logging.StreamHandler()
        ]
    )
    
    logging.info("="*50)
    logging.info(tr("logging.launcher_start"))
    logging.info(tr("logging.log_file", log_file=log_file))
    logging.info("="*50)

def check_dependencies():
    """Check for required and optional dependencies"""
    issues = []
    warnings = []
    
    # Check Git (required)
    git_installed, git_info = check_git_installed()
    if git_installed:
        logging.info(tr("logging.git_check", git_info=git_info))
    else:
        logging.warning(tr("logging.git_not_installed", git_info=git_info))
        issues.append(("Git", git_info, "https://git-scm.com/download/win", True))

    # Check P4 (optional)
    p4_installed, p4_info = check_p4_installed()
    if p4_installed:
        logging.info(tr("logging.p4_check", p4_info=p4_info))
    else:
        logging.info(tr("logging.p4_not_installed", p4_info=p4_info))
        warnings.append(("Perforce (p4)", p4_info, "https://www.perforce.com/downloads/helix-command-line-client-p4", False))
    
    return issues, warnings

def show_dependency_dialog(issues, warnings):
    """show dependency dialog if there are issues or warnings"""
    if not issues and not warnings:
        return True
    
    message = ""

    # dependency required (Git)
    if issues:
        message += tr("dialog.dependency_required_message")
        for name, info, url, required in issues:
            message += f"• {name}\n"
            message += f"  {info}\n"
            message += f"  {url}\n\n"

        message += tr("dialog.dependency_git_required")

    # optional programs (P4)
    if warnings:
        if issues:
            message += "-" * 40 + "\n\n"
        message += tr("dialog.dependency_optional_message")
        for name, info, url, required in warnings:
            message += f"• {name}\n"
            message += f"  {tr('dialog.dependency_p4_info')}"
            message += f"  {url}\n\n"

    if issues:
        message += tr("dialog.dependency_continue")
        reply = QMessageBox.warning(
            None,
            tr("dialog.dependency_required_title"),
            message,
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        return reply == QMessageBox.Yes
    else:
        # just Warning (P4)
        QMessageBox.information(
            None,
            tr("dialog.dependency_optional_title"),
            message
        )
        return True

def setup_application(argv : list[str]) -> QApplication:
    """Setup and configure QApplication"""
    # Enable high DPI scaling
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    
    app = QApplication(argv)
    app.setApplicationName("MooaToon Launcher")
    app.setApplicationVersion("1.0.0")
    app.setOrganizationName("VirtualHuman Division")
    
    # Set default font
    font = QFont("Segoe UI", 10)
    if not font.exactMatch():
        font = QFont("Malgun Gothic", 10)
    app.setFont(font)
    
    # Load stylesheet
    apply_stylesheet(app)
    
    return app


def main():
    """Main entry point"""
    try:
        app = setup_application(sys.argv)

        # Load configuration first to get language setting
        config_manager = ConfigManager()

        try:
            config = config_manager.load()
        except Exception as e:
            # Initialize i18n with default language for error message
            init_i18n('ko')
            QMessageBox.critical(
                None,
                tr("dialog.config_error_title"),
                tr("dialog.config_error_message", error=str(e))
            )
            return 1

        # Initialize i18n with configured language
        init_i18n(config.language)

        # setup logging (i18n initialization after)
        setup_logging()

        logging.info(tr("logging.config_loaded"))
        logging.info(tr("logging.config_path", config_path=config_manager.config_path))

        # set application icon (applied to all windows)
        icon_path = get_resource_path("resources/MooaToonLogo.ico")
        if icon_path.exists():
            app.setWindowIcon(QIcon(str(icon_path)))
            logging.info(tr("logging.icon_loaded", icon_path=icon_path))
        else:
            logging.warning(tr("logging.icon_not_found", icon_path=icon_path))

        # check dependencies
        issues, warnings = check_dependencies()
        if not show_dependency_dialog(issues, warnings):
            logging.info(tr("logging.user_cancelled"))
            return 0
        # Check if first run or no engine installed
        if config.first_run or not config.is_engine_installed():
            setup_dialog = SetupDialog(config_manager)
            result = setup_dialog.exec()
            
            if result == 0:  # Rejected/Cancelled
                # Check if at least something was set up
                config_manager.load()  # Reload config
                if not config_manager.config.is_engine_installed():
                    # No engine installed, exit
                    return 0
        
        # Create and show main window
        window = MainWindow(config_manager)
        window.show()

        return app.exec()
    
    except Exception as e:
        logging.exception(tr("logging.unexpected_error"))

        log_file = Path.home() /"Document" / "MooaToonLauncher" / "logs" / "launcher.log"
        QMessageBox.critical(
            None,
            tr("dialog.error_title"),
            tr("dialog.error_message", error=str(e), log_file=log_file)
        )
        return 1

if __name__ == "__main__":
    sys.exit(main())
