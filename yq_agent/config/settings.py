"""
舆情智能体配置文件
"""
import os


def get_env(name, default=''):
    """读取字符串环境变量。"""
    return os.getenv(name, default)


def get_env_int(name, default):
    """读取整数环境变量。"""
    value = os.getenv(name)
    return int(value) if value else default

# 数据库配置
DB_CONFIG = {
    'host': get_env('YQ_DB_HOST', '172.16.150.100'),
    'port': get_env_int('YQ_DB_PORT', 3306),
    'user': get_env('YQ_DB_USER', 'root'),
    'password': get_env('YQ_DB_PASSWORD', 'MySql@2026'),
    'database': get_env('YQ_DB_NAME', 'YQ'),
    'charset': get_env('YQ_DB_CHARSET', 'utf8mb4'),
}

# Dify 第一个工作流配置（舆情分析）
DIFY_CONFIG = {
    'base_url': get_env('YQ_DIFY_BASE_URL', 'http://172.16.150.100:8004/v1'),
    'api_key': get_env('YQ_DIFY_API_KEY', 'app-JcGoDJLLzA328pT0Am9tX7Ml'),
    'workflow_id': get_env('YQ_DIFY_WORKFLOW_ID', '54e2608d-da97-435f-8f4a-8a169813444d'),
    'timeout': get_env_int('YQ_DIFY_TIMEOUT', 360),
    'user': get_env('YQ_DIFY_USER', 'yq_agent'),
}

# Dify 第二个工作流配置（生成 Word 文档）
DIFY_DOC_CONFIG = {
    'base_url': get_env('YQ_DIFY_DOC_BASE_URL', 'http://172.16.150.100:8004/v1'),
    'api_key': get_env('YQ_DIFY_DOC_API_KEY', 'app-J7CtvDRWOibSCrK58U7ZStHF'),
    'timeout': get_env_int('YQ_DIFY_DOC_TIMEOUT', 360),
    'user': get_env('YQ_DIFY_USER', 'yq_agent'),
}

# SSH 服务器配置（用于上传生成的文档）
SSH_CONFIG = {
    'host': get_env('YQ_SSH_HOST', '172.16.150.100'),
    'port': get_env_int('YQ_SSH_PORT', 22),
    'username': get_env('YQ_SSH_USERNAME', 'root'),
    'password': get_env('YQ_SSH_PASSWORD', 'Data202512@.com'),
    'remote_dir': get_env('YQ_SSH_REMOTE_DIR', '/root/文档/舆情信息/'),
}

# 日志配置
LOG_CONFIG = {
    'level': get_env('YQ_LOG_LEVEL', 'INFO'),
    'format': get_env('YQ_LOG_FORMAT', '%(asctime)s - %(name)s - %(levelname)s - %(message)s'),
    'file': get_env('YQ_LOG_FILE', 'yq_agent.log'),
}

# 轮询配置（用于定时任务）
POLL_CONFIG = {
    'interval': get_env_int('YQ_POLL_INTERVAL', 300),
    'batch_size': get_env_int('YQ_POLL_BATCH_SIZE', 10),
}

# 调度配置（控制工作流1的并发数量）
TASK_CONFIG = {
    'concurrency': get_env_int('YQ_TASK_CONCURRENCY', 1),
}

SCHEDULE_CONFIG = {
    'process_interval_minutes': get_env_int('YQ_PROCESS_INTERVAL_MINUTES', 5),
    'doc_interval_minutes': get_env_int('YQ_DOC_INTERVAL_MINUTES', 30),
}
