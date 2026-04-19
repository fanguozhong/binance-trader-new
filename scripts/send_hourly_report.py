#!/root/.openclaw/workspace/binance-trader-new/venv/bin/python
# -*- coding: utf-8 -*-
"""
每小时自动汇报脚本 - 通过飞书发送项目进展
"""

import sys
import os
sys.path.insert(0, '/root/.openclaw/workspace/binance-trader-new')

from scripts.hourly_report import get_project_status, format_report

# 这里需要调用飞书 API 发送消息
# 暂时先打印报告，实际 cron 会输出到日志

if __name__ == '__main__':
    status = get_project_status()
    report = format_report(status)
    print(report)
