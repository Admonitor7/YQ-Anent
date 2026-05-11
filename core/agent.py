"""
舆情智能体编排层。
"""
import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

from clients.dify_client import DifyClient
from clients.dify_doc_client import DifyDocClient
from config.settings import SCHEDULE_CONFIG, TASK_CONFIG
from services.yq_services import OpinionAnalysisService, ReportDocumentService
from storage.database import Database
from utils.connection_tester import ConnectionTester
from utils.report_builder import get_aligned_report_window

logger = logging.getLogger(__name__)


class YQAgent:
    """编排数据库、Dify 工作流和文档生成服务。"""

    def __init__(self, database=None, dify_client=None, doc_client=None):
        self.database = database or Database()
        self.dify_client = dify_client or DifyClient()
        self.doc_client = doc_client or DifyDocClient()
        self.analysis_service = OpinionAnalysisService(self.database, self.dify_client)
        self.document_service = ReportDocumentService(self.database, self.doc_client)

    def process_single_record(self, record):
        """兼容旧调用：处理单条舆情记录。"""
        return self.analysis_service.process_record(record)

    def generate_hourly_doc(self, start_time=None, end_time=None):
        """生成指定时间窗口的汇总文档。"""
        if start_time is None or end_time is None:
            default_start, default_end = get_aligned_report_window(SCHEDULE_CONFIG['doc_interval_minutes'])
            start_time = start_time or default_start
            end_time = end_time or default_end
        return self.document_service.generate_report_document(start_time, end_time)

    def run_once(self, limit=100, delay_seconds=1):
        """单次运行：处理一批未分析数据。"""
        logger.info("=" * 50)
        logger.info("舆情智能体 - 单次运行")
        logger.info("=" * 50)

        records = self.database.fetch_unprocessed_data(limit=limit)
        if not records:
            logger.info("没有待处理的新数据")
            return {'success': 0, 'failed': 0}

        logger.info("获取到 %s 条待处理数据", len(records))
        result = self._process_records(records, delay_seconds)
        logger.info("处理完成: 成功 %s, 失败 %s", result['success'], result['failed'])
        return result

    def run(self, batch_size=10, interval=5):
        """兼容旧调用：启动守护进程模式。"""
        return self.run_daemon(batch_size=batch_size, interval=interval)

    def run_daemon(self, batch_size=10, interval=5):
        """守护进程模式：持续处理新数据并按整点汇总。"""
        logger.info("=" * 50)
        logger.info("舆情智能体启动（守护模式）")
        logger.info("=" * 50)

        last_hour = datetime.now().replace(minute=0, second=0, microsecond=0)
        while True:
            try:
                last_hour = self._generate_doc_when_hour_changes(last_hour)
                self._process_next_batch(batch_size, interval)
            except Exception:
                logger.exception("守护模式主循环发生错误")
                time.sleep(60)

    def test(self):
        """测试所有外部连接。"""
        tester = ConnectionTester(self.database, self.dify_client)
        return tester.test_all()

    def _process_records(self, records, delay_seconds):
        concurrency = max(1, int(TASK_CONFIG.get('concurrency', 1)))
        if concurrency == 1 or len(records) <= 1:
            return self._process_records_sequentially(records, delay_seconds)

        return self._process_records_concurrently(records, delay_seconds, concurrency)

    def _process_records_sequentially(self, records, delay_seconds):
        success_count = 0
        failed_count = 0
        for record in records:
            if self.process_single_record(record):
                success_count += 1
            else:
                failed_count += 1
            time.sleep(delay_seconds)
        return {'success': success_count, 'failed': failed_count}

    def _process_records_concurrently(self, records, delay_seconds, concurrency):
        max_workers = min(concurrency, len(records))
        logger.info("任务并发已启用：%s 个工作线程", max_workers)

        success_count = 0
        failed_count = 0
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = [
                executor.submit(self._process_record_worker, record, delay_seconds)
                for record in records
            ]
            for future in as_completed(futures):
                try:
                    if future.result():
                        success_count += 1
                    else:
                        failed_count += 1
                except Exception:
                    logger.exception("并发任务发生未预期异常")
                    failed_count += 1

        return {'success': success_count, 'failed': failed_count}

    def _process_record_worker(self, record, delay_seconds):
        try:
            return self.process_single_record(record)
        finally:
            if delay_seconds > 0:
                time.sleep(delay_seconds)

    def _generate_doc_when_hour_changes(self, last_hour):
        current_hour = datetime.now().replace(minute=0, second=0, microsecond=0)
        if current_hour <= last_hour:
            return last_hour

        self.generate_hourly_doc(start_time=last_hour, end_time=current_hour)
        return current_hour

    def _process_next_batch(self, batch_size, interval):
        records = self.database.fetch_unprocessed_data(limit=batch_size)
        if not records:
            logger.info("没有待处理的数据，休眠中...")
            time.sleep(interval * 10)
            return

        logger.info("获取到 %s 条待处理数据", len(records))
        result = self._process_records(records, interval)
        logger.info("本批处理完成: 成功 %s, 失败 %s", result['success'], result['failed'])
