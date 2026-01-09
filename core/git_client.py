"""
Git client for MooaToon Launcher
Handles Git operations for engine updates
"""
import os
import sys
import subprocess
import re
from pathlib import Path
from typing import List, Optional, Tuple
from dataclasses import dataclass


@dataclass
class TagInfo:
    """Information about a Git tag"""
    name: str
    commit: str = ""
    date: str = ""


class GitClient:
    """Git operations handler"""
    
    def __init__(self, local_path: str, remote_url: str):
        self.local_path = Path(local_path)
        self.remote_url = remote_url
        self._git_executable = self._find_git()
    
    def _find_git(self) -> Optional[str]:
        """Find git executable"""
        # Try common locations on Windows
        possible_paths = [
            "git",  # If in PATH
            r"C:\Program Files\Git\bin\git.exe",
            r"C:\Program Files (x86)\Git\bin\git.exe",
        ]
        
        for git_path in possible_paths:
            try:
                result = subprocess.run(
                    [git_path, "--version"],
                    capture_output=True,
                    text=True,
                    creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
                )
                if result.returncode == 0:
                    return git_path
            except (FileNotFoundError, OSError):
                continue
        
        return None
    
    def is_git_available(self) -> bool:
        """Check if git is available"""
        return self._git_executable is not None
    
    def is_repo_initialized(self) -> bool:
        """Check if local path is a git repository"""
        if not self.local_path.exists():
            return False
        return (self.local_path / ".git").exists()
    
    def _run_git(self, args: List[str], cwd: Optional[Path] = None) -> Tuple[bool, str, str]:
        """Run a git command and return (success, stdout, stderr)"""
        if not self._git_executable:
            return False, "", "Git not found"
        
        try:
            result = subprocess.run(
                [self._git_executable] + args,
                cwd=cwd or self.local_path,
                capture_output=True,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            )
            return result.returncode == 0, result.stdout, result.stderr
        except Exception as e:
            return False, "", str(e)
    
    def get_current_tag(self) -> Optional[str]:
        """Get the current tag (if HEAD is at a tag)"""
        success, stdout, _ = self._run_git(["describe", "--tags", "--exact-match", "HEAD"])
        if success:
            return stdout.strip()
        return None
    
    def get_current_commit(self) -> Optional[str]:
        """Get current HEAD commit hash"""
        success, stdout, _ = self._run_git(["rev-parse", "HEAD"])
        if success:
            return stdout.strip()[:8]  # Short hash
        return None
    
    def get_current_branch(self) -> Optional[str]:
        """Get current branch name"""
        success, stdout, _ = self._run_git(["rev-parse", "--abbrev-ref", "HEAD"])
        if success:
            return stdout.strip()
        return None
    
    def get_local_tags(self) -> List[str]:
        """Get list of local tags"""
        success, stdout, _ = self._run_git(["tag", "-l", "--sort=-v:refname"])
        if success:
            return [tag.strip() for tag in stdout.strip().split('\n') if tag.strip()]
        return []
    
    def fetch_remote(self, fetch_tags: bool = True) -> Tuple[bool, str]:
        """Fetch from remote"""
        args = ["fetch", "origin"]
        if fetch_tags:
            args.append("--tags")
        
        success, stdout, stderr = self._run_git(args)
        return success, stderr if not success else "Fetch completed"
    
    def get_remote_tags(self) -> List[str]:
        """Get list of remote tags (after fetch)"""
        success, stdout, _ = self._run_git(["ls-remote", "--tags", "origin"])
        if not success:
            return []
        
        tags = []
        for line in stdout.strip().split('\n'):
            if line and 'refs/tags/' in line:
                # Extract tag name, skip ^{} entries
                match = re.search(r'refs/tags/([^\^]+)$', line)
                if match:
                    tags.append(match.group(1))
        
        # Sort by version (newest first)
        tags.sort(key=lambda x: x, reverse=True)
        return tags
    
    def checkout_tag(self, tag: str) -> Tuple[bool, str]:
        """Checkout a specific tag"""
        # First fetch to ensure we have latest
        self.fetch_remote()
        
        # Checkout the tag
        success, stdout, stderr = self._run_git(["checkout", f"tags/{tag}"])
        if success:
            return True, f"Checked out tag: {tag}"
        return False, stderr
    
    def pull(self) -> Tuple[bool, str]:
        """Pull latest changes from remote"""
        success, stdout, stderr = self._run_git(["pull"])
        if success:
            return True, stdout if stdout.strip() else "Already up to date"
        return False, stderr
    
    def get_status(self) -> dict:
        """Get comprehensive git status"""
        status = {
            "git_available": self.is_git_available(),
            "repo_initialized": False,
            "current_tag": None,
            "current_commit": None,
            "current_branch": None,
            "has_changes": False,
            "error": None
        }
        
        if not status["git_available"]:
            status["error"] = "Not Installed Git"
            return status
        
        if not self.local_path.exists():
            status["error"] = f"Path does not exist: {self.local_path}"
            return status
        
        status["repo_initialized"] = self.is_repo_initialized()
        
        if not status["repo_initialized"]:
            status["error"] = "Not a Git repository"
            return status
        
        status["current_tag"] = self.get_current_tag()
        status["current_commit"] = self.get_current_commit()
        status["current_branch"] = self.get_current_branch()
        
        # Check for uncommitted changes
        success, stdout, _ = self._run_git(["status", "--porcelain"])
        if success:
            status["has_changes"] = bool(stdout.strip())
        
        return status
    
    def check_for_updates(self) -> Tuple[bool, Optional[str], str]:
        """
        Check if updates are available
        Returns: (has_update, latest_tag, message)
        """
        if not self.is_git_available():
            return False, None, "Not Installed Git"
        
        if not self.is_repo_initialized():
            return False, None, "Git repository is not initialized"
        
        # Fetch latest
        success, msg = self.fetch_remote()
        if not success:
            return False, None, f"Fetch failed: {msg}"
        
        # Get current and remote tags
        current_tag = self.get_current_tag()
        remote_tags = self.get_remote_tags()
        
        if not remote_tags:
            return False, None, "No remote tags found"
        
        latest_tag = remote_tags[0]
        
        if current_tag == latest_tag:
            return False, latest_tag, f"Latest version: {latest_tag}"
        
        if current_tag:
            return True, latest_tag, f"Update available: {current_tag} → {latest_tag}"
        else:
            return True, latest_tag, f"Latest tag: {latest_tag}"
    
    def clone(self) -> Tuple[bool, str]:
        """Clone the repository if not exists"""
        if self.is_repo_initialized():
            return True, "Repository already exists"
        
        if not self._git_executable:
            return False, "Git is not installed"
        
        # Create parent directory if needed
        self.local_path.parent.mkdir(parents=True, exist_ok=True)
        
        success, stdout, stderr = self._run_git(
            ["clone", self.remote_url, str(self.local_path)],
            cwd=self.local_path.parent
        )
        
        if success:
            return True, "Clone completed"
        return False, stderr
