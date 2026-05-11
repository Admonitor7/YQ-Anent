"""
日志初始化模块。
"""
import logging
import sys

from config.settings import LOG_CONFIG


def configure_logging():
    """统一初始化日志配置。"""
    handlers = [logging.StreamHandler(sys.stdout)]
    if LOG_CONFIG.get('file'):
        handlers.append(logging.FileHandler(LOG_CONFIG['file'], encoding='utf-8'))

    logging.basicConfig(
        level=getattr(logging, LOG_CONFIG['level']),
        format=LOG_CONFIG['format'],
        handlers=handlers,
        force=True,
    )
    logging.getLogger('paramiko').setLevel(logging.WARNING)
