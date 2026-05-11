"""
舆情智能体 - 启动入口
"""
import argparse

from core.agent import YQAgent
from config.settings import SCHEDULE_CONFIG
from utils.logging_config import configure_logging


def test():
    agent = YQAgent()
    return agent.test()


def run_once(limit=100):
    agent = YQAgent()
    agent.run_once(limit=limit)


def run_daemon(batch_size=10, interval=5):
    agent = YQAgent()
    agent.run_daemon(batch_size=batch_size, interval=interval)


def run_scheduler():
    from core.scheduler import run_scheduler as _run_scheduler
    print("舆情智能体定时调度器")
    print("=" * 50)
    print(
        f"每{SCHEDULE_CONFIG['process_interval_minutes']}分钟处理新数据，"
        f"每{SCHEDULE_CONFIG['doc_interval_minutes']}分钟生成汇总文档"
    )
    print("按 Ctrl+C 退出")
    print("=" * 50)
    _run_scheduler()


def run_hourly():
    agent = YQAgent()
    agent.generate_hourly_doc()


def main():
    configure_logging()
    parser = argparse.ArgumentParser(
        description='舆情智能体',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  python run.py --mode test                    # 测试连接
  python run.py --mode once                    # 单次处理新数据
  python run.py --mode once --limit 50         # 处理50条
  python run.py --mode daemon                  # 守护进程模式
  python run.py --mode scheduler               # 定时调度（推荐）
  python run.py --mode hourly                  # 手动触发最近一个汇总时间窗口的文档
        """
    )

    parser.add_argument(
        '--mode', '-m',
        choices=['test', 'once', 'daemon', 'scheduler', 'hourly'],
        default='once',
        help='运行模式'
    )
    parser.add_argument('--limit', '-l', type=int, default=100)
    parser.add_argument('--batch-size', '-b', type=int, default=10)
    parser.add_argument('--interval', '-i', type=int, default=5)

    args = parser.parse_args()

    print_banner(args)
    dispatch_command(args)


def print_banner(args):
    print("=" * 60)
    print("  舆情智能体 - YQ Agent")
    print("=" * 60)
    mode_names = {
        'test': '测试连接',
        'once': f'单次运行 (限制: {args.limit} 条)',
        'daemon': '守护进程',
        'scheduler': '定时调度',
        'hourly': '手动触发最近一个汇总时间窗口的文档',
    }
    print(f"模式: {mode_names[args.mode]}")
    print("-" * 60)


def dispatch_command(args):
    if args.mode == 'test':
        test()
    elif args.mode == 'once':
        run_once(limit=args.limit)
    elif args.mode == 'daemon':
        run_daemon(batch_size=args.batch_size, interval=args.interval)
    elif args.mode == 'scheduler':
        run_scheduler()
    elif args.mode == 'hourly':
        run_hourly()


if __name__ == '__main__':
    main()
