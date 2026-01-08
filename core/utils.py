"""
Utility functions
"""
import sys
import subprocess
from pathlib import Path


def get_resource_path(relative_path):
    """
    리소스 파일의 절대 경로 반환 (PyInstaller 대응)
    
    Args:
        relative_path: 리소스 파일의 상대 경로 (예: "resources/icon.png")
    
    Returns:
        Path: 절대 경로
    """
    if hasattr(sys, '_MEIPASS'):
        # PyInstaller로 빌드된 경우
        base_path = Path(sys._MEIPASS)
    else:
        # 개발 환경
        base_path = Path(__file__).parent.parent
    
    return base_path / relative_path


def load_stylesheet(qss_filename="styles.qss"):
    """
    QSS 스타일시트 로드 (경로 치환 포함)
    
    Args:
        qss_filename: QSS 파일명
    
    Returns:
        str: 스타일시트 내용 (빈 문자열 가능)
    """
    qss_path = get_resource_path(f"resources/{qss_filename}")
    
    if not qss_path.exists():
        print(f"[WARNING] 스타일시트를 찾을 수 없습니다: {qss_path}")
        return ""
    
    with open(qss_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # SVG 경로를 절대 경로로 치환 (필요한 경우)
    check_svg_path = get_resource_path("resources/check.svg")
    
    if check_svg_path.exists():
        # Windows 경로를 URL 형식으로 변환
        svg_url = check_svg_path.as_posix()
        
        # 상대 경로를 절대 경로로 치환
        content = content.replace(
            'url(resources/check.svg)',
            f'url({svg_url})'
        )
        
        print(f"[INFO] SVG 경로 치환: {svg_url}")
    
    return content


def apply_stylesheet(app):
    """
    QApplication에 스타일시트 적용
    
    Args:
        app: QApplication 인스턴스
    """
    stylesheet = load_stylesheet()
    if stylesheet:
        app.setStyleSheet(stylesheet)
        print("[INFO] 스타일시트 적용 완료")
    else:
        print("[WARNING] 스타일시트 적용 실패")


def check_git_installed():
    """
    Git 설치 여부 확인
    
    Returns:
        tuple: (설치여부, 버전정보)
    """
    try:
        result = subprocess.run(
            ["git", "--version"],
            capture_output=True,
            text=True,
            timeout=5,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        )
        
        if result.returncode == 0:
            version = result.stdout.strip()
            return True, version
        else:
            return False, None
            
    except FileNotFoundError:
        return False, "Git 실행 파일을 찾을 수 없습니다"
    except subprocess.TimeoutExpired:
        return False, "Git 실행 시간 초과"
    except Exception as e:
        return False, str(e)


def check_p4_installed():
    """
    Perforce (p4) 설치 여부 확인
    
    Returns:
        tuple: (설치여부, 버전정보)
    """
    try:
        result = subprocess.run(
            ["p4", "-V"],
            capture_output=True,
            text=True,
            timeout=5,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        )
        
        if result.returncode == 0:
            version = result.stdout.strip().split('\n')[0]
            return True, version
        else:
            return False, None
            
    except FileNotFoundError:
        return False, "P4 실행 파일을 찾을 수 없습니다"
    except subprocess.TimeoutExpired:
        return False, "P4 실행 시간 초과"
    except Exception as e:
        return False, str(e)