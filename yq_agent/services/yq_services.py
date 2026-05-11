"""
舆情分析和汇总文档生成的业务服务。
"""
import json
import logging

from clients.dify_client import DifyInputTooLongError
from utils.report_builder import build_markdown_from_reports, build_report_filename, format_time_range

logger = logging.getLogger(__name__)


class OpinionAnalysisService:
    """调用工作流1处理单条舆情记录，并把结果写回数据库。"""

    def __init__(self, database, dify_client):
        self.database = database
        self.dify_client = dify_client

    def process_record(self, record):
        """单次处理一条舆情记录，必填结果字段有效时返回 True。"""
        record_id = record['uuid']
        logger.info("[工作流1] 开始处理记录: %s", record_id)

        try:
            workflow_result = self.dify_client.call_workflow(record)
            update_success = self._save_analysis_result(record_id, workflow_result)
            if not update_success:
                logger.warning("[工作流1] 记录 %s 写入数据库失败", record_id)
                return False

            invalid_fields = self._get_invalid_result_fields(workflow_result)
            if invalid_fields:
                if self._is_non_opinion_result(workflow_result):
                    logger.info("[工作流1] 记录 %s 判定为非舆情，结果已写入数据库", record_id)
                    return True

                logger.warning(
                    "[工作流1] 记录 %s 结果字段无效: %s",
                    record_id,
                    ", ".join(invalid_fields),
                )
                return self._mark_analysis_error(record_id)

            logger.info("[工作流1] 记录 %s 处理完成", record_id)
            return True
        except DifyInputTooLongError:
            logger.exception("[工作流1] 记录 %s 输入 tokens 超限，agent_report 写入 Error", record_id)
            return self._mark_analysis_error(record_id)
        except Exception:
            logger.exception("[工作流1] 记录 %s 处理失败", record_id)
            return False

    def _save_analysis_result(self, record_id, workflow_result):
        return self.database.update_agent_result(
            record_id,
            workflow_result.get('report', ''),
            workflow_result.get('short_content', ''),
            json.dumps(workflow_result.get('name', []), ensure_ascii=False),
        )

    def _mark_analysis_error(self, record_id):
        update_success = self.database.update_agent_result(record_id, 'Error', '', '[]')
        if update_success:
            logger.info("[工作流1] 记录 %s 已标记为 Error", record_id)
        else:
            logger.warning("[工作流1] 记录 %s 标记 Error 失败", record_id)
        return update_success

    def _is_non_opinion_result(self, workflow_result):
        return str(workflow_result.get('report', '')).strip().lower() == 'null'

    def _get_invalid_result_fields(self, workflow_result):
        checks = {
            'agent_report': workflow_result.get('report', ''),
            'agent_short_content': workflow_result.get('short_content', ''),
        }
        return [
            field_name
            for field_name, field_value in checks.items()
            if self._is_empty_result_value(field_value)
        ]

    def _is_empty_result_value(self, value):
        if value is None:
            return True
        if isinstance(value, list):
            return len(value) == 0 or all(self._is_empty_result_value(item) for item in value)
        if isinstance(value, str):
            stripped_value = value.strip()
            return stripped_value == '' or stripped_value == '[]'
        return False


class ReportDocumentService:
    """根据已完成的分析报告生成并上传汇总文档。"""

    def __init__(self, database, doc_client):
        self.database = database
        self.doc_client = doc_client

    def generate_report_document(self, start_time, end_time):
        """生成指定时间窗口内的汇总文档。"""
        start_label, end_label = format_time_range(start_time, end_time)
        logger.info("[汇总文档] 查询时间范围: %s ~ %s", start_label, end_label)

        records = self.database.fetch_reports_in_range(start_time, end_time)
        if not records:
            logger.info("[汇总文档] 该时间范围内没有已完成记录，跳过文档生成")
            return None

        logger.info("[汇总文档] 共 %s 条记录，开始生成文档", len(records))
        markdown_content = build_markdown_from_reports(records)
        filename = build_report_filename(start_time, end_time)
        return self._create_and_upload_document(markdown_content, filename)

    def _create_and_upload_document(self, markdown_content, filename):
        logger.info("[汇总文档] 调用工作流2生成文档: %s", filename)
        try:
            remote_path = self.doc_client.process_with_filename(markdown_content, filename)
            logger.info("[汇总文档] 文档已上传: %s", remote_path)
            return remote_path
        except Exception:
            logger.exception("[汇总文档] 文档生成或上传失败: %s", filename)
            return None
