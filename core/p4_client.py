"""
Perforce client for MooaToon Launcher
Handles P4 operations for project sync
"""
import subprocess
import sys
from pathlib import Path
from typing import List, Optional, Tuple
from dataclasses import dataclass


@dataclass
class P4Workspace:
    """Perforce workspace information"""
    name: str
    root: str
    stream: str = ""
    owner: str = ""


class P4Client:
    """Perforce operations handler"""
    
    def __init__(self, port: str = "", user: str = ""):
        self.port = port
        self.user = user
        self._p4_executable = self._find_p4()
    
    def _find_p4(self) -> Optional[str]:
        """Find p4 executable"""
        possible_paths = [
            "p4",  # If in PATH
            r"C:\Program Files\Perforce\p4.exe",
            r"C:\Program Files (x86)\Perforce\p4.exe",
        ]
        
        for p4_path in possible_paths:
            try:
                result = subprocess.run(
                    [p4_path, "-V"],
                    capture_output=True,
                    text=True,
                    creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
                )
                if result.returncode == 0:
                    return p4_path
            except (FileNotFoundError, OSError):
                continue
        
        return None
    
    def is_p4_available(self) -> bool:
        """Check if p4 is available"""
        return self._p4_executable is not None
    
    def _build_base_args(self) -> List[str]:
        """Build base p4 command arguments"""
        args = [self._p4_executable]
        if self.port:
            args.extend(["-p", self.port])
        if self.user:
            args.extend(["-u", self.user])
        return args
    
    def _run_p4(self, args: List[str], workspace: str = "", cwd: str = None) -> Tuple[bool, str, str]:
        """Run a p4 command and return (success, stdout, stderr)"""
        if not self._p4_executable:
            return False, "", "P4 not found"
        
        try:
            cmd = self._build_base_args()
            if workspace:
                cmd.extend(["-c", workspace])
            cmd.extend(args)
            
            # decide work directory
            work_dir = cwd
            if work_dir is None and workspace:
                ws = self._get_workspace_details(workspace)
                if ws and ws.root:
                    work_dir = ws.root
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                cwd=work_dir,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            )
            return result.returncode == 0, result.stdout, result.stderr
        except Exception as e:
            return False, "", str(e)
    
    def test_connection(self) -> Tuple[bool, str]:
        """Test connection to Perforce server"""
        success, stdout, stderr = self._run_p4(["info"])
        if success:
            return True, "Connection successful"
        return False, stderr or "Connection failed"
    
    def get_workspaces(self) -> List[P4Workspace]:
        """Get list of workspaces for current user"""
        if not self.user:
            return []
        
        success, stdout, stderr = self._run_p4(["clients", "-u", self.user])
        if not success:
            return []
        
        workspaces = []
        for line in stdout.strip().split('\n'):
            if line.startswith('Client '):
                # Format: Client name YYYY/MM/DD root path 'description'
                parts = line.split(' ')
                if len(parts) >= 5:
                    name = parts[1]
                    # Get more details
                    ws = self._get_workspace_details(name)
                    if ws:
                        workspaces.append(ws)
        
        return workspaces
    
    def get_workspace_root(self, workspace: str) -> Optional[str]:
        """
        Get workspace root path
        
        Args:
            workspace: Workspace name
        
        Returns:
            Root path string or None if workspace not found
        """
        ws = self._get_workspace_details(workspace)
        return ws.root if ws else None
    
    def get_workspace_info(self, workspace: str) -> Optional[dict]:
        """
        Get detailed workspace information
        
        Args:
            workspace: Workspace name
        
        Returns:
            Dictionary with workspace details or None
        """
        ws = self._get_workspace_details(workspace)
        if not ws:
            return None
        
        return {
            "name": ws.name,
            "root": ws.root,
            "stream": ws.stream,
            "owner": ws.owner
        }
    
    def validate_project_path(self, workspace: str, project_path: str) -> Tuple[bool, str]:
        """
        Validate if project path is under workspace root
        
        Args:
            workspace: Workspace name
            project_path: Project directory path
        
        Returns:
            (is_valid, message)
        """
        print("🔍 [validate_project_path]")
        print(f"workspace: {workspace}")
        print(f"project_path: {project_path}")
        
        ws_root = self.get_workspace_root(workspace)
        if not ws_root:
            return False, f"Workspace '{workspace}' not found"
        
        project = Path(project_path).resolve()
        root = Path(ws_root).resolve()
        
        try:
            relative = project.relative_to(root)
            return True, f"Valid path: {relative}"
        except ValueError:
            return False, (
                f"Project is outside workspace\n\n"
                f"Workspace Root: {root}\n"
                f"Project Path: {project}"
            )
    
    def _get_workspace_details(self, name: str) -> Optional[P4Workspace]:
        """Get detailed workspace information"""
        success, stdout, stderr = self._run_p4(["client", "-o", name])
        if not success:
            return None
        
        ws = P4Workspace(name=name, root="")
        
        for line in stdout.split('\n'):
            if line.startswith('Root:'):
                ws.root = line.split(':', 1)[1].strip()
            elif line.startswith('Stream:'):
                ws.stream = line.split(':', 1)[1].strip()
            elif line.startswith('Owner:'):
                ws.owner = line.split(':', 1)[1].strip()
        
        return ws
    
    def get_streams(self, depot: str = "") -> List[str]:
        """Get list of streams"""
        args = ["streams"]
        if depot:
            args.append(f"{depot}/...")
        
        success, stdout, stderr = self._run_p4(args)
        if not success:
            return []
        
        streams = []
        for line in stdout.strip().split('\n'):
            if line.startswith('Stream '):
                # Format: Stream //depot/stream ...
                parts = line.split(' ')
                if len(parts) >= 2:
                    streams.append(parts[1])
        
        return streams
    
    def create_workspace(self, name: str, root: str, stream: str) -> Tuple[bool, str]:
        """Create a new workspace"""
        # Build workspace spec
        spec = f"""Client: {name}
Owner: {self.user}
Root: {root}
Stream: {stream}
Options: allwrite noclobber nocompress unlocked nomodtime rmdir
SubmitOptions: submitunchanged
LineEnd: local
"""
        
        # Create workspace using spec
        try:
            cmd = self._build_base_args() + ["client", "-i"]
            result = subprocess.run(
                cmd,
                input=spec,
                capture_output=True,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            )
            
            if result.returncode == 0:
                return True, f"Workspace '{name}' created successfully"
            return False, result.stderr or "Failed to create workspace"
        except Exception as e:
            return False, str(e)
    
    def sync(self, workspace: str, path: str = "...") -> Tuple[bool, str]:
        """Sync files in a workspace"""
        sync_path = path
        
        # Check if the path is a workspace root
        ws_root = self.get_workspace_root(workspace)
        if ws_root:
            ws_root_resolved = Path(ws_root).resolve()
            path_resolved = Path(path).resolve() if Path(path).is_absolute() else None
            
            # if input path is the workspace root
            if path_resolved and path_resolved == ws_root_resolved:
                sync_path = "..."
            
            # Handle local absolute paths
            elif Path(path).is_absolute() and not path.startswith('//'):
                try:
                    if path_resolved:
                        relative = path_resolved.relative_to(ws_root_resolved)
                        
                        # Try to convert to depot path
                        depot_path = self.local_to_depot(workspace, str(path_resolved))
                        if depot_path:
                            sync_path = f"{depot_path}/..."
                        else:
                            # Use relative path
                            sync_path = str(relative).replace('\\', '/') + '/...'
                
                except ValueError:
                    return False, (
                        f"Path is outside workspace\n"
                        f"Workspace Root: {ws_root_resolved}\n"
                        f"Input Path: {path_resolved}"
                    )
        
        # execute Sync
        success, stdout, stderr = self._run_p4(["sync", sync_path], workspace=workspace)
        
        if success:
            # merge stdout and stderr (use both in Perforce sync)
            combined_output = ""
            if stdout:
                combined_output += stdout
            if stderr:
                if combined_output:
                    combined_output += "\n"
                combined_output += stderr
            
            # up-to-date check
            if "up-to-date" in combined_output.lower():
                return True, "already up to date"
            
            # parse file update information
            updated_files = self._parse_sync_output(combined_output)
            
            if updated_files > 0:
                return True, f"{updated_files} files updated\n{combined_output[:500]}"
            
            return True, combined_output or "Sync completed"
        
        return False, stderr or stdout or "Sync failed"
    def _parse_sync_output(self, output: str) -> int:
        """Parse P4 sync output to count updated files"""
        if not output:
            return 0
        
        count = 0
        for line in output.split('\n'):
            line = line.strip()
            # P4 sync output format: "//depot/path/file.txt#1 - added as ..."
            if line and (
                ' - added as ' in line or
                ' - updating ' in line or
                ' - refreshing ' in line or
                ' - deleted as ' in line
            ):
                count += 1
        
        return count
    
    def local_to_depot(self, workspace: str, local_path: str) -> Optional[str]:
        """Convert local path to depot path"""
        success, stdout, stderr = self._run_p4(["where", local_path], workspace=workspace)
        if success and stdout:
            parts = stdout.strip().split()
            if parts:
                return parts[0]
        return None
    
    def get_status(self, workspace: str) -> dict:
        """Get comprehensive p4 status for a workspace"""
        status = {
            "p4_available": self.is_p4_available(),
            "connected": False,
            "workspace_exists": False,
            "pending_changes": 0,
            "error": None
        }
        
        if not status["p4_available"]:
            status["error"] = "P4 is not installed"
            return status
        
        # Test connection
        connected, msg = self.test_connection()
        status["connected"] = connected
        
        if not connected:
            status["error"] = msg
            return status
        
        # Check workspace
        ws = self._get_workspace_details(workspace)
        if ws:
            status["workspace_exists"] = True
        else:
            status["error"] = f"Workspace '{workspace}' not found"
        
        return status
