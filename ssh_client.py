import paramiko
import os
import stat
from typing import List, Dict, Any, Optional, Tuple
from config import SSH_CONFIG


class SSHClient:
    def __init__(self):
        self.ssh: Optional[paramiko.SSHClient] = None
        self.sftp: Optional[paramiko.SFTPClient] = None
        self.connected = False

    def connect(self) -> bool:
        try:
            self.ssh = paramiko.SSHClient()
            self.ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            self.ssh.connect(
                hostname=SSH_CONFIG['host'],
                port=SSH_CONFIG['port'],
                username=SSH_CONFIG['username'],
                password=SSH_CONFIG['password'],
                timeout=10
            )
            self.sftp = self.ssh.open_sftp()
            self.connected = True
            return True
        except Exception as e:
            print(f"SSH连接失败: {e}")
            return False

    def disconnect(self):
        if self.sftp:
            self.sftp.close()
        if self.ssh:
            self.ssh.close()
        self.connected = False

    def execute_command(self, command: str) -> Tuple[str, str, int]:
        if not self.connected:
            return "", "未连接", -1
        try:
            stdin, stdout, stderr = self.ssh.exec_command(command, timeout=30)
            output = stdout.read().decode('utf-8', errors='ignore')
            error = stderr.read().decode('utf-8', errors='ignore')
            return_code = stdout.channel.recv_exit_status()
            return output, error, return_code
        except Exception as e:
            return "", str(e), -1

    def list_directory(self, path: str) -> List[Dict[str, Any]]:
        if not self.connected:
            return []
        try:
            items = []
            for attr in self.sftp.listdir_attr(path):
                item = {
                    'name': attr.filename,
                    'size': attr.st_size,
                    'is_dir': stat.S_ISDIR(attr.st_mode),
                    'path': os.path.join(path, attr.filename).replace('\\', '/')
                }
                items.append(item)
            return items
        except Exception as e:
            print(f"列出目录失败: {e}")
            return []

    def get_file_size(self, path: str) -> int:
        if not self.connected:
            return 0
        try:
            return self.sftp.stat(path).st_size
        except Exception:
            return 0

    def get_directory_size(self, path: str, max_depth: int = 2) -> int:
        if not self.connected:
            return 0
        try:
            command = f"du -sb {self._escape_path(path)}"
            output, error, code = self.execute_command(command)
            if code == 0 and output:
                parts = output.strip().split()
                if parts:
                    return int(parts[0])
        except Exception as e:
            print(f"获取目录大小失败: {e}")
        return self._get_directory_size_recursive(path, max_depth)

    def _get_directory_size_recursive(self, path: str, depth: int) -> int:
        if depth <= 0:
            return 0
        total = 0
        try:
            for attr in self.sftp.listdir_attr(path):
                item_path = os.path.join(path, attr.filename).replace('\\', '/')
                if stat.S_ISDIR(attr.st_mode):
                    total += self._get_directory_size_recursive(item_path, depth - 1)
                else:
                    total += attr.st_size
        except Exception:
            pass
        return total

    def get_directory_usage(self, path: str) -> Dict[str, Any]:
        if not self.connected:
            return {'error': '未连接'}
        try:
            items = self.list_directory(path)
            result = {
                'path': path,
                'items': [],
                'total_size': 0
            }
            for item in items:
                if item['is_dir']:
                    size = self.get_directory_size(item['path'], max_depth=2)
                else:
                    size = item['size']
                item_info = {
                    'name': item['name'],
                    'path': item['path'],
                    'size': size,
                    'is_dir': item['is_dir']
                }
                result['items'].append(item_info)
                result['total_size'] += size
            result['items'].sort(key=lambda x: x['size'], reverse=True)
            return result
        except Exception as e:
            return {'error': str(e)}

    def download_file(self, remote_path: str, local_path: str) -> bool:
        if not self.connected:
            return False
        try:
            self.sftp.get(remote_path, local_path)
            return True
        except Exception as e:
            print(f"下载文件失败: {e}")
            return False

    def upload_file(self, local_path: str, remote_path: str) -> bool:
        if not self.connected:
            return False
        try:
            self.sftp.put(local_path, remote_path)
            return True
        except Exception as e:
            print(f"上传文件失败: {e}")
            return False

    def create_test_file(self, path: str, size_mb: int = 100) -> bool:
        if not self.connected:
            return False
        try:
            size_bytes = size_mb * 1024 * 1024
            command = f"dd if=/dev/urandom of={self._escape_path(path)} bs=1M count={size_mb}"
            output, error, code = self.execute_command(command)
            return code == 0
        except Exception as e:
            print(f"创建测试文件失败: {e}")
            return False

    def _escape_path(self, path: str) -> str:
        return path.replace("'", "'\\''")

    def get_home_directory(self) -> str:
        output, error, code = self.execute_command("echo $HOME")
        if code == 0 and output:
            return output.strip()
        return "/home/" + SSH_CONFIG.get('username', '')

    def path_exists(self, path: str) -> bool:
        if not self.connected:
            return False
        try:
            self.sftp.stat(path)
            return True
        except Exception:
            return False
