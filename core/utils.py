"""
Utility functions
"""
import sys
import subprocess
from pathlib import Path


def get_resource_path(relative_path):
    """
    get resource file's absolute path (PyInstaller compatible)
    
    Args:
        relative_path: relative path to the resource file (e.g., "resources/icon.png")
    
    Returns:
        Path: absolute path to the resource file
    """
    if hasattr(sys, '_MEIPASS'):
        # if PyInstaller Build
        base_path = Path(sys._MEIPASS)
    else:
        # development environment
        base_path = Path(__file__).parent.parent
    
    return base_path / relative_path


def load_stylesheet(qss_filename="styles.qss"):
    """
    Load QSS stylesheet (with path replacement for SVGs if needed)
    
    Args:
        qss_filename: QSS filename in resources folder
    
    Returns:
        str: stylesheet content (empty string if not found)
    """
    qss_path = get_resource_path(f"resources/{qss_filename}")
    
    if not qss_path.exists():
        print(f"[WARNING] stylesheet not found: {qss_path}")
        return ""
    
    with open(qss_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # change SVG path to absolute path (if needed)
    check_svg_path = get_resource_path("resources/check.svg")
    
    if check_svg_path.exists():
        # change Windows path to URL format
        svg_url = check_svg_path.as_posix()
        
        # replace relative path with absolute path
        content = content.replace(
            'url(resources/check.svg)',
            f'url({svg_url})'
        )
        
        print(f"[INFO] SVG path replacement: {svg_url}")
    
    return content


def apply_stylesheet(app):
    """
    Apply stylesheet to QApplication instance
    
    Args:
        app: QApplication instance
    """
    stylesheet = load_stylesheet()
    if stylesheet:
        app.setStyleSheet(stylesheet)
        print("[INFO] stylesheet applied successfully")
    else:
        print("[WARNING] failed to apply stylesheet")


def check_git_installed():
    """
    Check if Git is installed
    
    Returns:
        tuple: (installed, version_info)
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
        return False, "Git executable not found"
    except subprocess.TimeoutExpired:
        return False, "Git execution timeout"
    except Exception as e:
        return False, str(e)


def check_p4_installed():
    """
    Check if Perforce (p4) is installed
    
    Returns:
        tuple: (installed, version_info)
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
        return False, "P4 executable not found"
    except subprocess.TimeoutExpired:
        return False, "P4 execution timeout"
    except Exception as e:
        return False, str(e)