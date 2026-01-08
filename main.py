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

from ui.main_window import MainWindow
from core.utils import (
    get_resource_path, 
    check_git_installed, 
    check_p4_installed,
    apply_stylesheet
)

def setup_logging():
    """로그 파일 설정"""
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
    logging.info("MooaToon Launcher 시작")
    logging.info(f"로그 파일: {log_file}")
    logging.info("="*50)

def check_dependencies():
    """필수 프로그램 설치 확인"""
    issues = []
    warnings = []
    
    # Git 확인
    git_installed, git_info = check_git_installed()
    if git_installed:
        logging.info(f"Git 확인: {git_info}")
    else:
        logging.warning(f"Git 미설치: {git_info}")
        issues.append(("Git", git_info, "https://git-scm.com/download/win", True))
    
    # P4 확인 (선택사항)
    p4_installed, p4_info = check_p4_installed()
    if p4_installed:
        logging.info(f"Perforce 확인: {p4_info}")
    else:
        logging.info(f"Perforce 미설치: {p4_info} (선택사항)")
        warnings.append(("Perforce (p4)", p4_info, "https://www.perforce.com/downloads/helix-command-line-client-p4", False))
    
    return issues, warnings

def show_dependency_dialog(issues, warnings):
    """의존성 문제 다이얼로그 표시"""
    if not issues and not warnings:
        return True
    
    message = ""
    
    # 필수 프로그램 (Git)
    if issues:
        message += "⚠️ 필수 프로그램이 설치되어 있지 않습니다:\n\n"
        for name, info, url, required in issues:
            message += f"• {name}\n"
            message += f"  상태: {info}\n"
            message += f"  다운로드: {url}\n\n"
        
        message += "엔진 설치 기능을 사용하려면 Git을 설치해주세요.\n\n"
    
    # 선택 프로그램 (P4)
    if warnings:
        if issues:
            message += "-" * 40 + "\n\n"
        message += "ℹ️ 선택 프로그램 (필요시 설치):\n\n"
        for name, info, url, required in warnings:
            message += f"• {name}\n"
            message += f"  Perforce 연동 기능을 사용하려면 설치가 필요합니다.\n"
            message += f"  다운로드: {url}\n\n"
    
    if issues:
        message += "계속하시겠습니까?"
        reply = QMessageBox.warning(
            None,
            "필수 프로그램 미설치",
            message,
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        return reply == QMessageBox.Yes
    else:
        # 경고만 있는 경우 (P4)
        QMessageBox.information(
            None,
            "선택 프로그램 안내",
            message
        )
        return True


# def get_app_path() -> Path:
#     """Get the application base path (works for both script and frozen exe)"""
#     if getattr(sys, 'frozen', False):
#         # Running as compiled exe
#         return Path(sys.executable).parent
#     else:
#         # Running as script
#         return Path(__file__).parent


# def load_stylesheet(app: QApplication) -> None:
#     """Load application stylesheet"""
#     style_path = get_app_path() / "resources" / "styles.qss"
    
#     if style_path.exists():
#         with open(style_path, "r", encoding="utf-8") as f:
#             app.setStyleSheet(f.read())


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
    # 로깅 설정
    setup_logging()

    try:
        app = setup_application(sys.argv)

        # ★ 애플리케이션 아이콘 설정 (모든 창에 적용)
        icon_path = get_resource_path("resources/MooaToonLogo.ico")
        if icon_path.exists():
            app.setWindowIcon(QIcon(str(icon_path)))
            logging.info(f"아이콘 로드: {icon_path}")
        else:
            logging.warning(f"아이콘 파일 없음: {icon_path}")
        
        # 의존성 확인
        issues, warnings = check_dependencies()
        if not show_dependency_dialog(issues, warnings):
            logging.info("사용자가 실행을 취소했습니다")
            return 0

        # Load configuration
        config_manager = ConfigManager()
        
        try:
            config = config_manager.load()
            logging.info("Config 로드 완료")
            logging.info(f"Config 경로: {config_manager.config_path}")
        except Exception as e:
            QMessageBox.critical(
                None,
                "설정 오류",
                f"설정 파일을 불러오는 중 오류가 발생했습니다:\n{str(e)}"
            )
            return 1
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
        logging.exception("예상치 못한 오류 발생")
        
        log_file = Path.home() /"Document" / "MooaToonLauncher" / "logs" / "launcher.log"
        QMessageBox.critical(
            None,
            "오류 발생",
            f"예상치 못한 오류가 발생했습니다.\n\n"
            f"{str(e)}\n\n"
            f"로그 파일을 개발자에게 전달해주세요:\n"
            f"{log_file}"
        )
        return 1

if __name__ == "__main__":
    sys.exit(main())
