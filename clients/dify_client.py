"""
Dify 工作流1 API 客户端。
"""
import json
import logging

import requests

from config.settings import DIFY_CONFIG

logger = logging.getLogger(__name__)


class DifyInputTooLongError(Exception):
    """工作流1输入超过模型长度限制。"""


class DifyClient:
    """负责调用舆情分析工作流。"""

    def __init__(self, config=None):
        self.config = config or DIFY_CONFIG
        self.base_url = self.config['base_url']
        self.api_key = self.config['api_key']
        self.timeout = self.config['timeout']
        self.user = self.config['user']

    def call_workflow(self, data):
        """调用 Dify 舆情分析工作流。"""
        payload = self._build_workflow_payload(data)
        try:
            result = self._post_workflow(payload)
            return self._parse_workflow_outputs(result, data.get('uuid', ''))
        except requests.exceptions.Timeout:
            logger.exception("Dify 工作流1请求超时")
            raise TimeoutError(f"Dify API 请求超时 ({self.timeout}s)")
        except requests.exceptions.RequestException as exc:
            logger.exception("Dify 工作流1请求失败")
            raise Exception(f"Dify API 请求失败: {str(exc)}") from exc
        except json.JSONDecodeError as exc:
            logger.exception("Dify 工作流1响应不是合法 JSON")
            raise Exception("Dify API 响应格式错误") from exc

    def test_connection(self):
        """测试 API Key 是否可用。"""
        try:
            response = requests.get(
                f"{self.base_url}/info",
                headers=self._build_headers(include_content_type=False),
                timeout=10,
            )
            if response.status_code == 200:
                return True

            logger.warning("Dify 连接测试失败: %s %s", response.status_code, response.text[:200])
            return False
        except requests.exceptions.ConnectionError:
            logger.exception("无法连接到 Dify 服务器")
            return False
        except Exception:
            logger.exception("Dify 连接测试异常")
            return False

    def _post_workflow(self, payload):
        url = f"{self.base_url}/workflows/run"
        response = requests.post(
            url,
            headers=self._build_headers(),
            json=payload,
            timeout=self.timeout,
        )
        if not response.ok:
            raise requests.exceptions.HTTPError(
                f"Dify API 请求失败: {response.status_code} {response.reason}\n响应内容: {response.text}"
            )

        result = response.json()
        self._raise_for_workflow_failure(result)
        return result

    def _raise_for_workflow_failure(self, result):
        data = result.get('data', {}) if isinstance(result, dict) else {}
        status = data.get('status')
        if status in ('failed', 'stopped'):
            error_message = data.get('error') or data.get('message') or json.dumps(data, ensure_ascii=False)
            logger.error(
                "Dify 工作流1执行失败，状态: %s，错误: %s，原始 data: %s",
                status,
                error_message,
                json.dumps(data, ensure_ascii=False)[:2000],
            )
            if self._is_input_too_long_error(error_message):
                raise DifyInputTooLongError(error_message)
            raise Exception(f"Dify 工作流1执行失败，状态: {status}，错误: {error_message}")

    def _is_input_too_long_error(self, error_message):
        normalized_message = str(error_message).lower()
        return (
            'maximum input ids length' in normalized_message
            or 'input ids length' in normalized_message
        )

    def _build_headers(self, include_content_type=True):
        headers = {'Authorization': f'Bearer {self.api_key}'}
        if include_content_type:
            headers['Content-Type'] = 'application/json'
        return headers

    def _build_workflow_payload(self, data):
        opinion_data = self._build_opinion_data(data)
        return {
            "inputs": {
                "opinion": json.dumps(opinion_data, ensure_ascii=False)
            },
            "response_mode": "blocking",
            "user": self.user,
        }

    def _build_opinion_data(self, data):
        return {
            "agent_name": "",
            "agent_report": "",
            "agent_short_content": "",
            "content": data.get('content', ''),
            "event_category": data.get('event_category', ''),
            "event_name": data.get('event_name', ''),
            "level": data.get('level', ''),
            "location": data.get('location', ''),
            "publish_time": str(data.get('publish_time', '')),
            "summary": data.get('summary', ''),
            "title": data.get('title', ''),
            "url": data.get('url', ''),
            "uuid": data.get('uuid', ''),
            "website_name": data.get('website_name', ''),
        }

    def _parse_workflow_outputs(self, result, record_id=''):
        """解析工作流1输出结果。"""
        try:
            data = result.get('data', {}) if isinstance(result, dict) else {}
            outputs = data.get('outputs', {})
            normalized_outputs = self._normalize_workflow_outputs(outputs)
            parsed_result = {
                'report': normalized_outputs.get('report', ''),
                'short_content': normalized_outputs.get('short_content', ''),
                'name': self._parse_name_list(normalized_outputs.get('name', [])),
            }
            if not parsed_result['report'] or not parsed_result['short_content']:
                logger.warning(
                    "工作流1返回字段不完整，记录: %s，状态: %s，错误: %s，原始 outputs: %s，原始 data: %s",
                    record_id,
                    data.get('status'),
                    data.get('error') or data.get('message'),
                    json.dumps(outputs, ensure_ascii=False)[:1000],
                    json.dumps(data, ensure_ascii=False)[:1500],
                )
            return parsed_result
        except Exception:
            logger.exception("解析工作流1输出失败")
            raise

    def _normalize_workflow_outputs(self, outputs):
        if not isinstance(outputs, dict):
            return {}

        if outputs.get('report') or outputs.get('short_content') or outputs.get('name'):
            return {
                'report': outputs.get('report', ''),
                'short_content': outputs.get('short_content', ''),
                'name': outputs.get('name', []),
            }

        for key in ('result', 'output', 'outputs', 'text', 'answer', 'data'):
            parsed_outputs = self._parse_json_object(outputs.get(key))
            if parsed_outputs:
                return self._extract_workflow_fields(parsed_outputs)

        for value in outputs.values():
            parsed_outputs = self._parse_json_object(value)
            if parsed_outputs and self._has_workflow_field(parsed_outputs):
                return self._extract_workflow_fields(parsed_outputs)

        return outputs

    def _extract_workflow_fields(self, outputs):
        return {
            'report': outputs.get('report', ''),
            'short_content': outputs.get('short_content', ''),
            'name': outputs.get('name', []),
        }

    def _has_workflow_field(self, outputs):
        return bool(outputs.get('report') or outputs.get('short_content') or outputs.get('name'))

    def _parse_json_object(self, value):
        if isinstance(value, dict):
            return value
        if not isinstance(value, str):
            return None

        stripped_value = value.strip()
        if not stripped_value:
            return None

        if stripped_value.startswith('```'):
            stripped_value = stripped_value.strip('`').strip()
            if stripped_value.lower().startswith('json'):
                stripped_value = stripped_value[4:].strip()

        try:
            parsed_value = json.loads(stripped_value)
        except json.JSONDecodeError:
            return None

        return parsed_value if isinstance(parsed_value, dict) else None

    def _parse_name_list(self, value):
        if isinstance(value, list):
            return value
        if value is None:
            return []
        if not isinstance(value, str):
            return [value]

        stripped_value = value.strip()
        if not stripped_value:
            return []

        try:
            parsed_value = json.loads(stripped_value)
        except json.JSONDecodeError:
            return [stripped_value]

        return parsed_value if isinstance(parsed_value, list) else [parsed_value]
