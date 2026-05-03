import paramiko
import os
import stat
from typing import List, Dict, Any, Optional, Tuple, Callable
from config import SSH_CONFIG


class SSHClient:
    def __init__(self):
        self.ssh: Optional[paramiko.SSHClient] = None
        self.sftp: Optional[paramiko.SFTPClient] = None
        self.connected = False
        self._cancel_flag = False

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
            self._cancel_flag = False
            return True
        except Exception as e:
            print(f"SSH连接失败: {e}")
            return False

    def disconnect(self):
        self._cancel_flag = True
        if self.sftp:
            self.sftp.close()
        if self.ssh:
            self.ssh.close()
        self.connected = False

    def cancel_operation(self):
        self._cancel_flag = True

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

    def get_directory_size(self, path: str, progress_callback: Optional[Callable[[int], None]] = None) -> int:
        if not self.connected:
            return 0
        
        self._cancel_flag = False
        
        try:
            total = self._get_directory_size_recursive_full(path, progress_callback)
            return total
        except Exception as e:
            print(f"获取目录大小失败: {e}")
            return 0

    def _get_directory_size_recursive_full(self, path: str, progress_callback: Optional[Callable[[int], None]] = None, 
                                           _count: int = 0, _batch_size: int = 50) -> int:
        if self._cancel_flag:
            return 0
        
        total = 0
        try:
            for attr in self.sftp.listdir_attr(path):
                if self._cancel_flag:
                    break
                    
                item_path = os.path.join(path, attr.filename).replace('\\', '/')
                
                if stat.S_ISDIR(attr.st_mode):
                    if attr.filename not in ['.', '..']:
                        total += self._get_directory_size_recursive_full(
                            item_path, progress_callback, _count + 1, _batch_size
                        )
                else:
                    total += attr.st_size
                    
                    if progress_callback and _count % _batch_size == 0:
                        progress_callback(_count)
                        
        except PermissionError:
            pass
        except Exception:
            pass
            
        return total

    def get_directory_usage(self, path: str, progress_callback: Optional[Callable[[str], None]] = None) -> Dict[str, Any]:
        if not self.connected:
            return {'error': '未连接到服务器'}
        
        self._cancel_flag = False
        
        try:
            items = self.list_directory(path)
            if not items:
                return {
                    'path': path,
                    'items': [],
                    'total_size': 0
                }
            
            result = {
                'path': path,
                'items': [],
                'total_size': 0
            }
            
            processed = 0
            total_items = len(items)
            
            for item in items:
                if self._cancel_flag:
                    return {'error': '操作已取消'}
                
                if progress_callback:
                    processed += 1
                    progress_callback(f"正在计算: {item['name']} ({processed}/{total_items})")
                
                if item['is_dir']:
                    size = self.get_directory_size(item['path'])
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
            
        except PermissionError as e:
            return {'error': f'权限不足，无法访问目录: {path}'}
        except FileNotFoundError as e:
            return {'error': f'目录不存在: {path}'}
        except Exception as e:
            return {'error': f'加载目录失败: {str(e)}'}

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
