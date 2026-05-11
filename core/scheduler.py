"""
定时任务调度器
- 每5分钟：处理新入库的舆情数据（工作流1）
- 每0.5小时：汇总过去完成的 report，生成合并文档（工作流2）
"""
import logging
import time

import schedule

from config.settings import SCHEDULE_CONFIG
from core.agent import YQAgent
from utils.logging_config import configure_logging
from utils.report_builder import get_aligned_report_window

logger = logging.getLogger(__name__)


def process_job(agent, limit=100):
    """每5分钟：处理未分析的新数据（工作流1）"""
    logger.info("[定时] 工作流1任务触发")
    agent.run_once(limit=limit)


def doc_job(agent, interval_minutes):
    """每半小时：汇总过去30分钟的report，生成合并文档（工作流2）"""
    start_time, end_time = get_aligned_report_window(interval_minutes)
    logger.info(
        "[定时] 工作流2汇总触发 - %s ~ %s",
        start_time.strftime('%H:%M'),
        end_time.strftime('%H:%M'),
    )
    agent.generate_hourly_doc(start_time=start_time, end_time=end_time)


def run_scheduler(agent=None):
    """启动调度器"""
    configure_logging()
    agent = agent or YQAgent()
    process_interval = SCHEDULE_CONFIG['process_interval_minutes']
    doc_interval = SCHEDULE_CONFIG['doc_interval_minutes']

    schedule.every(process_interval).minutes.do(process_job, agent=agent)
    schedule.every(doc_interval).minutes.do(doc_job, agent=agent, interval_minutes=doc_interval)

    logger.info("调度器启动")
    logger.info("  每%s分钟：处理新舆情数据（工作流1）", process_interval)
    logger.info("  每%s分钟：汇总生成合并文档（工作流2）", doc_interval)

    while True:
        schedule.run_pending()
        time.sleep(30)


if __name__ == '__main__':
    print("舆情智能体定时调度器")
    print("=" * 50)
    print(
        f"每{SCHEDULE_CONFIG['process_interval_minutes']}分钟处理新数据，"
        f"每{SCHEDULE_CONFIG['doc_interval_minutes']}分钟生成汇总文档"
    )
    print("按 Ctrl+C 退出")
    print("=" * 50)

    # 启动时立即跑一次
    configure_logging()
    current_agent = YQAgent()
    process_job(current_agent)
    run_scheduler(current_agent)
