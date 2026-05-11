"""
舆情智能体兼容入口。

业务编排已拆分到 agent.py，命令行启动入口在 run.py。
"""
from core.agent import YQAgent
from run import main


if __name__ == '__main__':
    main()
