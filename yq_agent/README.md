# 舆情智能体 YQ Agent

自动抓取数据库中的舆情数据，调用 Dify 工作流进行分析，并定时汇总生成 Word 文档上传至服务器。

---

## 项目结构

```text
├── clients/             # 外部 API 客户端
│   ├── dify_client.py       # Dify 工作流1客户端（舆情分析）
│   └── dify_doc_client.py   # Dify 工作流2客户端（生成文档、下载文件）
├── config/
│   └── settings.py          # 配置集中管理，支持环境变量覆盖
├── core/                # 核心编排与调度
│   ├── agent.py             # 编排层：组织工作流1、工作流2、守护模式
│   └── scheduler.py         # 定时调度器
├── services/
│   └── yq_services.py       # 业务服务：舆情分析、汇总文档
├── storage/             # 数据存储与文件上传
│   ├── database.py          # 数据库访问层
│   └── sftp_uploader.py     # SSH/SFTP 上传工具
├── utils/               # 通用工具
│   ├── connection_tester.py # 数据库、Dify、SSH 连接测试
│   ├── logging_config.py    # 日志初始化
│   └── report_builder.py    # 汇总窗口、Markdown 拼接、文件命名工具
├── run.py               # 命令行启动入口，保留在根目录
├── main.py              # 兼容入口，保留 from main import YQAgent
└── requirements.txt
```

---

## 工作流说明

### 工作流1 - 舆情分析

- 从数据库 `YQXX` 表中读取 `agent_report` 为空的记录。
- 调用 Dify 工作流1进行分析。
- 将 `agent_report`、`agent_short_content`、`agent_name` 写回数据库。
- 同时记录处理时间 `processed_at`。

### 工作流2 - 汇总文档

- 按时间窗口读取已完成工作流1的记录。
- 将所有 `agent_report` 拼接为 Markdown 内容。
- 调用 Dify 工作流2生成 Word 文档。
- 下载 Dify 返回的文件。
- 通过 SSH/SFTP 上传至服务器指定目录。
- 文件命名格式：`舆情报告_2026-04-28_14:00-14:30.docx`。

---

## 配置说明

配置集中在 `settings.py`，并支持环境变量覆盖。常用环境变量可参考 `.env.example`。

| 配置项 | 说明 |
|--------|------|
| `DB_CONFIG` | MySQL 数据库连接信息 |
| `DIFY_CONFIG` | 工作流1 的 API Key、地址、超时时间 |
| `DIFY_DOC_CONFIG` | 工作流2 的 API Key、地址、超时时间 |
| `SSH_CONFIG` | 文档上传服务器的 SSH 信息及目标目录 |
| `LOG_CONFIG` | 日志级别、格式、文件 |
| `SCHEDULE_CONFIG` | 调度频率 |

### 调度频率配置

```python
SCHEDULE_CONFIG = {
    'process_interval_minutes': 5,   # 工作流1：每隔多少分钟处理一次新数据
    'doc_interval_minutes': 30,      # 工作流2：每隔多少分钟汇总生成一次文档
}
```

---

## 快速开始

### 安装依赖

```bash
pip install -r requirements.txt
```

### 测试连接

```bash
python run.py --mode test
```

### 运行模式

| 命令 | 说明 |
|------|------|
| `python run.py --mode scheduler` | 推荐，定时调度模式 |
| `python run.py --mode once` | 单次处理新数据 |
| `python run.py --mode daemon` | 守护进程模式（内置循环） |
| `python run.py --mode hourly` | 手动触发一次汇总文档 |

### 后台运行（Linux）

```bash
nohup python run.py --mode scheduler > yq_agent.log 2>&1 &
```

查看日志：

```bash
tail -f yq_agent.log
```

停止运行：

```bash
# 先查找 PID
ps aux | grep run.py
# 再终止
kill <PID>
```

---

## 数据库表结构（关键字段）

| 字段 | 说明 |
|------|------|
| `uuid` | 主键 |
| `title` | 舆情标题 |
| `content` | 正文内容 |
| `agent_report` | 工作流1分析报告，为空表示待处理 |
| `agent_short_content` | 简短摘要 |
| `agent_name` | 相关人名，JSON 数组 |
| `processed_at` | 工作流1处理完成时间 |
| `doc_path` | 工作流2生成文档的服务器路径 |

---

## 重构原则

当前代码按以下原则拆分：

- 一个函数只做一件事。
- 业务逻辑、工具函数、配置、启动脚本分开。
- 重复的连接、查询、上传、报表拼接逻辑抽成公共函数。
- 配置集中在 `settings.py`，并可通过环境变量覆盖。
- 异常使用 `logger.exception()` 记录堆栈，不直接 `pass`。
- 关键流程都有日志：调度触发、数据处理、文档生成、上传结果。
- `scheduler.py` 不再使用模块级全局 `agent`。

---

## 任务并发配置

任务并发数集中配置在 `config/settings.py`：

```python
TASK_CONFIG = {
    'concurrency': get_env_int('YQ_TASK_CONCURRENCY', 1),
}
```

默认值为 `1`，表示按原来的方式串行处理。需要并发时可以改成更大的数字，例如：

```python
TASK_CONFIG = {
    'concurrency': get_env_int('YQ_TASK_CONCURRENCY', 5),
}
```

也可以不改代码，通过环境变量覆盖：

```powershell
$env:YQ_TASK_CONCURRENCY=5
python run.py --mode scheduler
```

并发只影响工作流 1 的舆情分析任务，同一批记录会并发调用 Dify 并分别写回数据库。

工作流 1 每条记录只调用一次 Dify，不再重试。每次会把 Dify 返回的 `agent_report`、`agent_short_content`、`agent_name` 写回数据库；如果任一字段为空、`[]`、`NULL` 或 `null`，本条记录会判定为处理失败。

## PyCharm 启动

在 PyCharm 中新增一个 `Python` 运行配置：

| 配置项 | 值 |
|------|------|
| `Script path` | `C:\Users\Administrator\Desktop\yq_agent\run.py` |
| `Parameters` | `--mode scheduler` |
| `Working directory` | `C:\Users\Administrator\Desktop\yq_agent` |
| `Python interpreter` | 项目目录下的 `.venv` |
| `Environment variables` | `YQ_TASK_CONCURRENCY=5` |

如果只想手动处理一批数据，把 `Parameters` 改成：

```text
--mode once --limit 100
```
