"""
Dify 工作流2客户端：生成 Word 文档并下载文件。
"""
import json
import logging

import requests

from config.settings import DIFY_DOC_CONFIG
from storage.sftp_uploader import SftpUploader

logger = logging.getLogger(__name__)


class DifyDocClient:
    """负责调用文档生成工作流。"""

    def __init__(self, config=None, uploader=None):
        self.config = config or DIFY_DOC_CONFIG
        self.base_url = self.config['base_url']
        self.api_key = self.config['api_key']
        self.timeout = self.config['timeout']
        self.user = self.config['user']
        self.uploader = uploader or SftpUploader()

    def call_doc_workflow(self, markdown_content):
        """调用工作流2，传入 markdown_content，返回文件下载 URL"""
        logger.info("工作流2开始生成 Word 文档，Markdown 长度: %s", len(markdown_content))
        payload = self._build_doc_payload(markdown_content)
        result = self._post_doc_workflow(payload)
        file_url = self._parse_file_url(result)
        logger.info("工作流2文档生成完成，文件地址: %s", file_url)
        return file_url

    def download_file_content(self, file_url):
        """从 Dify 下载文件内容"""
        logger.info("开始下载工作流2生成的文件: %s", file_url)
        response = requests.get(
            self._build_file_url(file_url),
            headers=self._build_headers(include_content_type=False),
            timeout=60,
        )

        if not response.ok:
            raise Exception(f"文件下载失败: {response.status_code} {response.reason}")

        logger.info("工作流2文件下载完成，文件大小: %s 字节", len(response.content))
        return response.content

    def process_with_filename(self, markdown_content, filename):
        """
        完整流程：调用工作流2 → 下载文件 → 以指定文件名上传到服务器

        Args:
            markdown_content: 拼接好的 markdown 内容
            filename: 保存的文件名，如 舆情报告_2026-04-28_15:00-16:00.docx

        Returns:
            str: 服务器上的文件路径
        """
        logger.info("开始处理工作流2文档: %s", filename)
        file_url = self.call_doc_workflow(markdown_content)
        file_content = self.download_file_content(file_url)
        return self.uploader.upload_file_content(file_content, filename)

    def process(self, uuid, markdown_content):
        """
        单条记录流程（兼容旧调用）：以 uuid 命名上传

        Args:
            uuid: 舆情记录的 uuid
            markdown_content: report 内容

        Returns:
            str: 服务器上的文件路径
        """
        filename = f"{uuid}.docx"
        return self.process_with_filename(markdown_content, filename)

    def _post_doc_workflow(self, payload):
        response = requests.post(
            f"{self.base_url}/workflows/run",
            headers=self._build_headers(),
            json=payload,
            timeout=self.timeout,
        )
        if not response.ok:
            raise Exception(f"工作流2请求失败: {response.status_code} {response.reason}\n{response.text}")
        try:
            return response.json()
        except json.JSONDecodeError as exc:
            logger.exception("工作流2响应不是合法 JSON")
            raise Exception("工作流2响应格式错误") from exc

    def _build_doc_payload(self, markdown_content):
        return {
            "inputs": {
                "markdown_content": markdown_content,
            },
            "response_mode": "blocking",
            "user": self.user,
        }

    def _build_headers(self, include_content_type=True):
        headers = {'Authorization': f'Bearer {self.api_key}'}
        if include_content_type:
            headers['Content-Type'] = 'application/json'
        return headers

    def _build_file_url(self, file_url):
        if file_url.startswith('http'):
            return file_url
        base = self.base_url.replace('/v1', '')
        return f"{base}{file_url}"

    def _parse_file_url(self, result):
        """从工作流响应中提取文件 URL"""
        outputs = result.get('data', {}).get('outputs', {})
        files = outputs.get('files', [])

        if not files:
            message = f"工作流2未返回文件，outputs: {json.dumps(outputs, ensure_ascii=False)}"
            logger.error(message)
            raise Exception(message)

        file_url = files[0].get('url', '')
        if not file_url:
            logger.error("工作流2返回的文件 URL 为空")
            raise Exception("文件 URL 为空")

        return file_url
