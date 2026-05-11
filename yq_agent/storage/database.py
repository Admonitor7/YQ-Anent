"""
数据库操作模块。
"""
import logging
from contextlib import contextmanager

import pymysql
from pymysql.cursors import DictCursor

from config.settings import DB_CONFIG

logger = logging.getLogger(__name__)


class Database:
    """封装 YQXX 表的数据访问。"""

    def __init__(self, config=None):
        self.config = config or DB_CONFIG

    def connect(self):
        """创建数据库连接。"""
        return pymysql.connect(
            host=self.config['host'],
            port=self.config['port'],
            user=self.config['user'],
            password=self.config['password'],
            database=self.config['database'],
            charset=self.config['charset'],
            cursorclass=DictCursor
        )

    @contextmanager
    def connection(self):
        """数据库连接上下文。"""
        conn = self.connect()
        try:
            yield conn
        finally:
            conn.close()

    def fetch_unprocessed_data(self, limit=100):
        """获取未经工作流1处理或处理结果不完整的数据。"""
        sql = """
            SELECT uuid, content, event_category, event_name, level,
                   location, publish_time, summary, title, url, website_name
            FROM YQXX
            WHERE LOWER(TRIM(COALESCE(agent_report, ''))) != 'error'
              AND LOWER(TRIM(COALESCE(agent_report, ''))) != 'null'
              AND (
                   agent_report IS NULL
                OR LOWER(TRIM(agent_report)) IN ('', '[]')
                OR agent_short_content IS NULL
                OR LOWER(TRIM(agent_short_content)) IN ('', '[]', 'null')
              )
            ORDER BY publish_time DESC
            LIMIT %s
        """
        return self._fetch_all(sql, (limit,), "获取未处理或结果不完整的舆情数据失败")

    def fetch_reports_in_range(self, start_time, end_time):
        """获取指定时间范围内完成工作流1的记录"""
        sql = """
            SELECT uuid, content, event_category, event_name, level,
                   location, publish_time, summary, title, url, website_name,
                   agent_report, agent_short_content, agent_name
            FROM YQXX
            WHERE processed_at >= %s AND processed_at < %s
              AND agent_report IS NOT NULL AND agent_report != ''
              AND LOWER(TRIM(agent_report)) != 'error'
              AND LOWER(TRIM(agent_report)) != 'null'
              AND agent_short_content IS NOT NULL AND agent_short_content != ''
            ORDER BY processed_at ASC
        """
        params = (start_time, end_time)
        return self._fetch_all(sql, params, "获取汇总时间范围内报告失败")

    def update_agent_result(self, uuid, agent_report, agent_short_content, agent_name):
        """更新工作流1处理结果，同时记录处理时间"""
        sql = """
            UPDATE YQXX
            SET agent_report = %s,
                agent_short_content = %s,
                agent_name = %s,
                processed_at = NOW()
            WHERE uuid = %s
        """
        params = (agent_report, agent_short_content, agent_name, uuid)
        return self._execute_update(sql, params, "更新舆情分析结果失败")

    def update_doc_path(self, uuid, doc_path):
        """更新文档上传路径"""
        sql = "UPDATE YQXX SET doc_path = %s WHERE uuid = %s"
        return self._execute_update(sql, (doc_path, uuid), "更新文档路径失败")

    def get_processed_count(self):
        """获取已处理记录数（工作流1）"""
        sql = """
            SELECT COUNT(*) as count
            FROM YQXX
            WHERE agent_report IS NOT NULL AND agent_report != ''
        """
        return self._fetch_count(sql, (), "获取已处理记录数失败")

    def get_total_count(self):
        """获取总记录数"""
        sql = "SELECT COUNT(*) as count FROM YQXX"
        return self._fetch_count(sql, (), "获取总记录数失败")

    def _fetch_all(self, sql, params, error_message):
        try:
            with self.connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(sql, params)
                    return cursor.fetchall()
        except Exception:
            logger.exception(error_message)
            raise

    def _fetch_count(self, sql, params, error_message):
        try:
            with self.connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(sql, params)
                    result = cursor.fetchone()
                    return result['count'] if result else 0
        except Exception:
            logger.exception(error_message)
            raise

    def _execute_update(self, sql, params, error_message):
        try:
            with self.connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(sql, params)
                    conn.commit()
                    return cursor.rowcount > 0
        except Exception:
            logger.exception(error_message)
            raise
