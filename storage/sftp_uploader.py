"""
SFTP 文件上传工具。
"""
import logging

from config.settings import SSH_CONFIG

logger = logging.getLogger(__name__)


class SftpUploader:
    """负责通过 SSH/SFTP 上传文件。"""

    def __init__(self, config=None):
        self.config = config or SSH_CONFIG

    def upload_file_content(self, file_content, filename):
        """上传二进制文件内容，返回服务器路径。"""
        ssh = self._create_ssh_client()
        try:
            self._connect(ssh)
            remote_dir = self.config['remote_dir']
            self._ensure_remote_dir(ssh, remote_dir)
            remote_path = self._build_remote_path(remote_dir, filename)
            self._write_file(ssh, remote_path, file_content)
            logger.info("文件已上传到服务器: %s", remote_path)
            return remote_path
        finally:
            ssh.close()

    def test_connection(self):
        """测试 SSH 连接是否可用。"""
        ssh = self._create_ssh_client()
        try:
            self._connect(ssh, timeout=10)
            return True
        finally:
            ssh.close()

    def _create_ssh_client(self):
        import paramiko

        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        return ssh

    def _connect(self, ssh, timeout=30):
        ssh.connect(
            hostname=self.config['host'],
            port=self.config['port'],
            username=self.config['username'],
            password=self.config['password'],
            timeout=timeout,
        )

    def _ensure_remote_dir(self, ssh, remote_dir):
        ssh.exec_command(f'mkdir -p "{remote_dir}"')

    def _build_remote_path(self, remote_dir, filename):
        return f"{remote_dir.rstrip('/')}/{filename}"

    def _write_file(self, ssh, remote_path, file_content):
        sftp = ssh.open_sftp()
        try:
            with sftp.file(remote_path, 'wb') as remote_file:
                remote_file.write(file_content)
        finally:
            sftp.close()
