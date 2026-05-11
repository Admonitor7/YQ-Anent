"""
外部依赖连接测试。
"""
import logging

from storage.sftp_uploader import SftpUploader

logger = logging.getLogger(__name__)


class ConnectionTester:
    """集中测试数据库、Dify 和 SSH 连接。"""

    def __init__(self, database, dify_client, uploader=None):
        self.database = database
        self.dify_client = dify_client
        self.uploader = uploader or SftpUploader()

    def test_all(self):
        """测试所有连接，返回整体是否成功。"""
        db_ok = self.test_database()
        dify_ok = self.test_dify()
        ssh_ok = self.test_ssh()
        return db_ok and dify_ok and ssh_ok

    def test_database(self):
        """测试数据库连接。"""
        print("测试数据库连接...")
        try:
            total_count = self.database.get_total_count()
            print(f"  数据库连接成功，总记录数: {total_count}")
            return True
        except Exception:
            logger.exception("数据库连接测试失败")
            print("  数据库连接失败，详情请查看日志")
            return False

    def test_dify(self):
        """测试 Dify 工作流1连接。"""
        print("\n测试 Dify 工作流1 连接...")
        if self.dify_client.test_connection():
            print("  工作流1 连接成功")
            return True

        print("  工作流1 连接失败，请检查配置或日志")
        return False

    def test_ssh(self):
        """测试 SSH 服务器连接。"""
        print("\n测试 SSH 服务器连接...")
        try:
            self.uploader.test_connection()
            print("  SSH 连接成功")
            return True
        except Exception:
            logger.exception("SSH 连接测试失败")
            print("  SSH 连接失败，详情请查看日志")
            return False
