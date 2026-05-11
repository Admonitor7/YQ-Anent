"""
汇总时间窗口、文件名和 Markdown 内容构建工具。
"""
import json
from datetime import datetime, timedelta


def get_default_report_window(now=None):
    """返回默认汇总窗口：上一个整点到当前整点。"""
    current_time = now or datetime.now()
    end_time = current_time.replace(minute=0, second=0, microsecond=0)
    start_time = end_time - timedelta(hours=1)
    return start_time, end_time


def get_aligned_report_window(interval_minutes, now=None):
    """按配置的分钟间隔返回对齐后的汇总窗口。"""
    current_time = now or datetime.now()
    aligned_minute = (current_time.minute // interval_minutes) * interval_minutes
    end_time = current_time.replace(minute=aligned_minute, second=0, microsecond=0)
    start_time = end_time - timedelta(minutes=interval_minutes)
    return start_time, end_time


def format_time_range(start_time, end_time):
    """格式化日志里的时间范围。"""
    return (
        start_time.strftime('%Y-%m-%d %H:%M:%S'),
        end_time.strftime('%Y-%m-%d %H:%M:%S'),
    )


def build_markdown_from_reports(records):
    """为工作流2生成带序号的 Markdown 内容块。"""
    parts = [
        _build_numbered_record_markdown(index, record)
        for index, record in enumerate(records, start=1)
    ]
    return "\n\n---\n\n".join(parts)


def build_report_filename(start_time, end_time):
    """生成汇总 Word 文档文件名。"""
    file_date = start_time.strftime('%Y-%m-%d')
    start_label = start_time.strftime('%H:%M')
    end_label = end_time.strftime('%H:%M')
    return f"舆情报告_{file_date}_{start_label}-{end_label}.docx"


def _build_numbered_record_markdown(index, record):
    fields = [
        ('标题', _truncate_text(record.get('title'), 50)),
        ('来源网站', record.get('website_name')),
        ('链接', record.get('url')),
        ('事件名称', record.get('event_name')),
        ('事件类别', record.get('event_category')),
        ('层级', record.get('level')),
        ('地点', record.get('location')),
        ('摘要', record.get('summary')),
        ('短内容', record.get('agent_short_content')),
        ('相关人名', _format_name(record.get('agent_name'))),
        ('分析报告', record.get('agent_report')),
        ('原文内容', record.get('content')),
        ('UUID', record.get('uuid')),
    ]

    lines = [f"{index}、"]
    lines.extend(f"**{label}：** {value}" for label, value in fields if _has_value(value))
    return "\n\n".join(lines)


def _format_name(value):
    if value is None:
        return ''
    if isinstance(value, list):
        return '、'.join(str(item) for item in value if item)
    if not isinstance(value, str):
        return str(value)

    stripped_value = value.strip()
    if not stripped_value:
        return ''

    try:
        parsed_value = json.loads(stripped_value)
    except ValueError:
        return stripped_value

    if isinstance(parsed_value, list):
        return '、'.join(str(item) for item in parsed_value if item)
    return str(parsed_value)


def _truncate_text(value, max_length):
    if value is None:
        return ''

    text = str(value).strip()
    return text[:max_length]


def _format_value(value):
    if value is None:
        return ''
    if isinstance(value, datetime):
        return value.strftime('%Y-%m-%d %H:%M:%S')
    return str(value)


def _has_value(value):
    if value is None:
        return False
    return str(value).strip() != ''
