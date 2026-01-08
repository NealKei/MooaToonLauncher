"""
Configuration management for MooaToon Launcher
"""
import json
import os
import sys
from dataclasses import dataclass, field
from typing import List, Optional
from pathlib import Path


# MooaToon 주요 브랜치 목록 (UE 버전 기준, 최신순)
MOOATOON_BRANCHES = ["5.7", "5.6", "5.5", "5.4"]


@dataclass
class ProjectConfig:
    """Individual project configuration"""
    name: str
    uproject: str
    engine_branch: str = ""  # 사용할 엔진 브랜치 (예: "5.4")
    p4_workspace: str = ""   # Perforce 워크스페이스 이름
    p4_depot: str = ""       # Perforce depot 경로
    thumbnail: str = ""
    
    def exists(self) -> bool:
        """Check if uproject file exists"""
        return os.path.exists(self.uproject)


@dataclass
class MooaToonConfig:
    """MooaToon engine configuration"""
    git_remote: str = "https://github.com/JasonMa0012/MooaToon.git"
    local_root: str = ""  # 로컬 최상위 경로 (예: C:/Workspace/MooaToon)
    installed_branches: List[str] = field(default_factory=list)  # 설치된 브랜치 목록
    branch_paths: dict = field(default_factory=dict)  # 브랜치별 커스텀 경로 (예: {"5.4": "D:/Custom/5.4"})
    
    def get_branch_path(self, branch: str) -> str:
        """Get local path for a specific branch"""
        # 커스텀 경로가 있으면 우선 사용
        if branch in self.branch_paths and self.branch_paths[branch]:
            return self.branch_paths[branch]
        # 기본 경로
        if not self.local_root:
            return ""
        return str(Path(self.local_root) / branch)
    
    def set_branch_path(self, branch: str, path: str):
        """Set custom path for a specific branch"""
        if path:
            self.branch_paths[branch] = path
        elif branch in self.branch_paths:
            del self.branch_paths[branch]
    
    def is_branch_installed(self, branch: str) -> bool:
        """Check if a branch is installed"""
        branch_path = Path(self.get_branch_path(branch))
        if not branch_path or not str(branch_path):
            return False
        return branch_path.exists() and (branch_path / ".git").exists()
    
    def get_installed_branches(self) -> List[str]:
        """Get list of actually installed branches"""
        installed = []
        
        # 기본 경로에서 찾기
        if self.local_root:
            root = Path(self.local_root)
            if root.exists():
                for branch in MOOATOON_BRANCHES:
                    branch_path = root / branch
                    if branch_path.exists() and (branch_path / ".git").exists():
                        if branch not in installed:
                            installed.append(branch)
        
        # 커스텀 경로에서 찾기
        for branch, custom_path in self.branch_paths.items():
            if custom_path:
                branch_path = Path(custom_path)
                if branch_path.exists() and (branch_path / ".git").exists():
                    if branch not in installed:
                        installed.append(branch)
        
        # 버전 순서대로 정렬
        installed.sort(key=lambda x: MOOATOON_BRANCHES.index(x) if x in MOOATOON_BRANCHES else 999)
        return installed


@dataclass
class P4Config:
    """Perforce configuration"""
    port: str = ""
    user: str = ""


@dataclass
class LauncherConfig:
    """Main launcher configuration"""
    mooatoon: MooaToonConfig
    p4: P4Config
    projects: List[ProjectConfig] = field(default_factory=list)
    developer_mode: bool = False
    first_run: bool = True  # 최초 실행 여부
    
    @classmethod
    def from_dict(cls, data: dict) -> 'LauncherConfig':
        """Create config from dictionary"""
        # MooaToon config
        mooatoon_data = data.get('mooatoon', {})
        mooatoon = MooaToonConfig(
            git_remote=mooatoon_data.get('git_remote', "https://github.com/JasonMa0012/MooaToon.git"),
            local_root=mooatoon_data.get('local_root', ""),
            installed_branches=mooatoon_data.get('installed_branches', []),
            branch_paths=mooatoon_data.get('branch_paths', {})
        )
        
        # P4 config
        p4_data = data.get('p4', {})
        p4 = P4Config(
            port=p4_data.get('port', ""),
            user=p4_data.get('user', "")
        )
        
        # Projects
        projects = []
        for p in data.get('projects', []):
            projects.append(ProjectConfig(
                name=p.get('name', ''),
                uproject=p.get('uproject', ''),
                engine_branch=p.get('engine_branch', ''),
                p4_workspace=p.get('p4_workspace', ''),
                p4_depot=p.get('p4_depot', ''),
                thumbnail=p.get('thumbnail', '')
            ))
        
        return cls(
            mooatoon=mooatoon,
            p4=p4,
            projects=projects,
            developer_mode=data.get('developer_mode', False),
            first_run=data.get('first_run', True)
        )
    
    def to_dict(self) -> dict:
        """Convert config to dictionary"""
        return {
            'mooatoon': {
                'git_remote': self.mooatoon.git_remote,
                'local_root': self.mooatoon.local_root,
                'installed_branches': self.mooatoon.installed_branches,
                'branch_paths': self.mooatoon.branch_paths
            },
            'p4': {
                'port': self.p4.port,
                'user': self.p4.user
            },
            'projects': [
                {
                    'name': p.name,
                    'uproject': p.uproject,
                    'engine_branch': p.engine_branch,
                    'p4_workspace': p.p4_workspace,
                    'p4_depot': p.p4_depot,
                    'thumbnail': p.thumbnail
                }
                for p in self.projects
            ],
            'developer_mode': self.developer_mode,
            'first_run': self.first_run
        }
    
    def is_engine_installed(self) -> bool:
        """Check if at least one engine branch is installed"""
        return len(self.mooatoon.get_installed_branches()) > 0


class ConfigManager:
    """Manages loading and saving configuration"""
    
    DEFAULT_CONFIG = {
        'mooatoon': {
            'git_remote': 'https://github.com/JasonMa0012/MooaToon.git',
            'local_root': '',
            'installed_branches': []
        },
        'p4': {
            'port': '',
            'user': ''
        },
        'projects': [],
        'developer_mode': False,
        'first_run': True
    }
    
    def __init__(self, config_path: Optional[str] = None):
        """
        ConfigManager 초기화
        
        Args:
            config_path: 설정 파일 경로 (None이면 기본 경로 사용)
        """
        if config_path is None:
            # 기본 경로: 사용자 홈 디렉토리
            # Windows: C:\Users\{사용자}\Documents\MooaToonLauncher\config.json
            config_dir = Path.home() / "Documents" / "MooaToonLauncher"
            config_dir.mkdir(parents=True, exist_ok=True)
            self.config_path = config_dir / "config.json"
        else:
            # 사용자 지정 경로
            self.config_path = Path(config_path)
        
        self._config: Optional[LauncherConfig] = None
    
    def load(self) -> LauncherConfig:
        """Load configuration from file, create default if not exists"""
        if not self.config_path.exists():
            # Create default config
            self._config = LauncherConfig.from_dict(self.DEFAULT_CONFIG)
            self.save()
            return self._config
        
        with open(self.config_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        self._config = LauncherConfig.from_dict(data)
        return self._config
    
    def save(self, config: Optional[LauncherConfig] = None) -> None:
        """Save configuration to file"""
        if config is not None:
            self._config = config
        
        if self._config is None:
            raise ValueError("No configuration to save")
        
        with open(self.config_path, 'w', encoding='utf-8') as f:
            json.dump(self._config.to_dict(), f, indent=2, ensure_ascii=False)
    
    @property
    def config(self) -> Optional[LauncherConfig]:
        """Get current configuration"""
        return self._config
    
    def set_developer_mode(self, enabled: bool) -> None:
        """Toggle developer mode"""
        if self._config:
            self._config.developer_mode = enabled
            self.save()
    
    def set_first_run_complete(self) -> None:
        """Mark first run as complete"""
        if self._config:
            self._config.first_run = False
            self.save()
    
    def set_mooatoon_root(self, path: str) -> None:
        """Set MooaToon local root path"""
        if self._config:
            self._config.mooatoon.local_root = path
            self.save()
    
    def update_installed_branches(self) -> List[str]:
        """Update and return list of installed branches"""
        if self._config:
            installed = self._config.mooatoon.get_installed_branches()
            self._config.mooatoon.installed_branches = installed
            self.save()
            return installed
        return []
    
    def add_project(self, name: str, uproject: str, engine_branch: str = "",
                    p4_workspace: str = "", p4_depot: str = "", thumbnail: str = "") -> None:
        """Add a new project"""
        if self._config:
            project = ProjectConfig(
                name=name,
                uproject=uproject,
                engine_branch=engine_branch,
                p4_workspace=p4_workspace,
                p4_depot=p4_depot,
                thumbnail=thumbnail
            )
            self._config.projects.append(project)
            self.save()
    
    def update_project(self, index: int, name: str, uproject: str, engine_branch: str = "",
                       p4_workspace: str = "", p4_depot: str = "", thumbnail: str = "") -> None:
        """Update an existing project"""
        if self._config and 0 <= index < len(self._config.projects):
            self._config.projects[index] = ProjectConfig(
                name=name,
                uproject=uproject,
                engine_branch=engine_branch,
                p4_workspace=p4_workspace,
                p4_depot=p4_depot,
                thumbnail=thumbnail
            )
            self.save()
    
    
    def can_remove_engine(self, branch: str) -> tuple[bool, list[str]]:
        """
        엔진 삭제 가능 여부 확인
        
        Args:
            branch: 브랜치명 (예: "5.4")
        
        Returns:
            (삭제가능여부, 사용중인프로젝트명리스트)
        """
        if not self._config:
            return False, []
        
        using_projects = []
        for project in self._config.projects:
            if project.engine_branch == branch:
                using_projects.append(project.name)
        
        can_remove = len(using_projects) == 0
        return can_remove, using_projects
    
    def remove_engine(self, branch: str) -> bool:
        """
        엔진을 config에서 제거 (물리 폴더는 유지)
        
        Args:
            branch: 브랜치명
        
        Returns:
            성공 여부
        """
        if not self._config:
            return False
        
        can_remove, _ = self.can_remove_engine(branch)
        if not can_remove:
            return False
        
        # installed_branches에서 제거
        if branch in self._config.mooatoon.installed_branches:
            self._config.mooatoon.installed_branches.remove(branch)
        
        # branch_paths에서 제거
        if branch in self._config.mooatoon.branch_paths:
            del self._config.mooatoon.branch_paths[branch]
        
        self.save()
        return True
    
    
    def add_engine(self, branch: str, path: str = None) -> bool:
        """
        엔진을 config에 등록 (설치는 하지 않음)
        
        Args:
            branch: 브랜치명 (예: "5.4")
            path: 엔진 경로 (None이면 기본 경로 사용)
        
        Returns:
            성공 여부
        """
        if not self._config:
            return False
        
        # 이미 등록되어 있는지 확인
        if branch in self._config.mooatoon.installed_branches:
            return False
        
        # 경로 설정
        if path:
            self._config.mooatoon.set_branch_path(branch, path)
        
        # installed_branches에 추가
        self._config.mooatoon.installed_branches.append(branch)
        self.save()
        return True
    
    def check_engine_installed(self, branch: str, path: str) -> bool:
        """
        지정된 경로에 엔진이 실제로 설치되어 있는지 확인
        
        Args:
            branch: 브랜치명
            path: 확인할 경로 (local_root)
        
        Returns:
            설치 여부
        """
        from pathlib import Path
        
        # 경로: path/branch/MooaToon-Engine-Precompiled/Windows/Engine/Binaries/Win64/UnrealEditor.exe
        branch_path = Path(path) / branch
        editor_exe = branch_path / "MooaToon-Engine-Precompiled" / "Windows" / "Engine" / "Binaries" / "Win64" / "UnrealEditor.exe"
        
        return editor_exe.exists()
    
    def get_installed_engines(self) -> list[dict]:
        """
        설치된 엔진 목록 반환
        
        Returns:
            [{"branch": "5.7", "path": "C:/..."}]
        """
        if not self._config:
            return []
        
        result = []
        installed = self._config.mooatoon.get_installed_branches()
        
        for branch in installed:
            path = self._config.mooatoon.get_branch_path(branch)
            result.append({
                "branch": branch,
                "path": path
            })
        
        return result
    
    def remove_project(self, index: int) -> bool:
        """Remove a project by index"""
        if self._config and 0 <= index < len(self._config.projects):
            self._config.projects.pop(index)
            self.save()
            return True
        return False
