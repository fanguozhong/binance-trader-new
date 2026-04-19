#!/usr/bin/env python3
"""
每小时项目进展汇报脚本
自动检查各模块状态并通过飞书发送汇报
"""

import sys
import os
import json
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

# 添加项目路径
sys.path.insert(0, '/root/.openclaw/workspace/binance-trader-new')

def get_project_status():
    """获取项目完整状态"""
    
    status = {
        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'modules': {},
        'issues': [],
        'blockers': [],
        'next_tasks': [],
        'estimated_completion': None
    }
    
    # 检查各模块状态
    base_path = Path('/root/.openclaw/workspace/binance-trader-new')
    
    # 1. 数据采集模块
    data_path = base_path / 'data'
    status['modules']['数据采集'] = {
        'status': '✅' if data_path.exists() else '❌',
        'last_update': 'N/A',
        'files': len(list(data_path.glob('*.csv'))) if data_path.exists() else 0
    }
    
    # 2. 策略模块
    strategy_file = base_path / 'src' / 'strategy' / 'strategy.py'
    status['modules']['策略模块'] = {
        'status': '✅' if strategy_file.exists() else '❌',
        'file_size': strategy_file.stat().st_size if strategy_file.exists() else 0
    }
    
    # 3. 风控模块
    risk_file = base_path / 'src' / 'risk' / 'risk_manager.py'
    status['modules']['风控模块'] = {
        'status': '✅' if risk_file.exists() else '❌',
        'file_size': risk_file.stat().st_size if risk_file.exists() else 0
    }
    
    # 4. 交易执行模块
    trader_file = base_path / 'src' / 'trader.py'
    status['modules']['交易执行'] = {
        'status': '✅' if trader_file.exists() else '❌',
        'file_size': trader_file.stat().st_size if trader_file.exists() else 0
    }
    
    # 5. 回测模块
    backtest_script = base_path / 'scripts' / 'backtest_simple.py'
    status['modules']['回测模块'] = {
        'status': '✅' if backtest_script.exists() else '❌',
        'last_run': 'N/A'
    }
    
    # 检查回测结果
    backtest_dir = base_path / 'backtest'
    if backtest_dir.exists():
        results = list(backtest_dir.glob('result_*.txt'))
        if results:
            latest = max(results, key=lambda p: p.stat().st_mtime)
            status['modules']['回测模块']['last_run'] = datetime.fromtimestamp(latest.stat().st_mtime).strftime('%Y-%m-%d %H:%M')
            status['modules']['回测模块']['result_file'] = latest.name
            
            # 读取最新回测结果
            try:
                with open(latest, 'r') as f:
                    content = f.read()
                    # 提取关键指标
                    for line in content.split('\n'):
                        if '总收益率' in line:
                            status['modules']['回测模块']['total_return'] = line.strip()
                        elif '胜率' in line:
                            status['modules']['回测模块']['win_rate'] = line.strip()
            except:
                pass
    
    # 6. 测试模块
    tests_dir = base_path / 'tests'
    status['modules']['测试模块'] = {
        'status': '✅' if tests_dir.exists() else '❌',
        'test_files': len(list(tests_dir.glob('*.py'))) if tests_dir.exists() else 0
    }
    
    # 当前任务状态
    status['current_tasks'] = [
        {'task': '策略优化迭代', 'status': '🔥 进行中', 'priority': 'P0'},
        {'task': '设置 cron 定时汇报', 'status': '🔥 进行中', 'priority': 'P0'},
        {'task': '参数调优回测', 'status': '⏳ 待开始', 'priority': 'P0'},
        {'task': '多角度验证策略', 'status': '⏳ 待开始', 'priority': 'P1'},
    ]
    
    # 问题和卡点
    status['issues'] = [
        '初始策略过于简单 (MA 金叉/死叉)，收益率仅 +0.10%',
        '缺乏有效的止盈止损机制',
        '未考虑交易手续费影响'
    ]
    
    # 卡点
    status['blockers'] = [
        '需要多轮回测迭代优化策略参数',
        '需要验证不同市场环境下的策略表现'
    ]
    
    # 接下来要做的事
    status['next_tasks'] = [
        '优化入场条件：增加成交量确认、多时间框架共振',
        '优化出场条件：动态止盈止损而非等待死叉',
        '参数调优：测试不同 MA 周期组合',
        '增加过滤条件：RSI 阈值、趋势方向判断',
        '加入手续费计算',
        '扩展到多交易对测试 (ETHUSDT 等)'
    ]
    
    # 计划完成时间
    status['estimated_completion'] = {
        '策略初步优化': '今天内 (2026-03-13 晚)',
        '回测收益率达标 (>10%/月)': '待定 (取决于优化效果)',
        '测试网准备': '策略优化完成后',
    }
    
    return status


def format_report(status):
    """格式化汇报内容"""
    report = []
    report.append(f"📊 Binace Trader 项目进展汇报")
    report.append(f"时间：{status['timestamp']}")
    report.append("=" * 60)
    
    report.append("\n【模块状态】")
    for module, info in status['modules'].items():
        status_icon = info.get('status', '?')
        details = ', '.join([f"{k}: {v}" for k, v in info.items() if k != 'status'])
        report.append(f"  {status_icon} {module}: {details}")
    
    report.append("\n【当前任务】")
    for task in status.get('current_tasks', []):
        report.append(f"  {task['status']} {task['task']} [{task['priority']}]")
    
    if status.get('issues'):
        report.append("\n【发现的问题】")
        for issue in status['issues']:
            report.append(f"  • {issue}")
    
    if status.get('blockers'):
        report.append("\n【卡点】")
        for blocker in status['blockers']:
            report.append(f"  • {blocker}")
    
    report.append("\n【接下来要做】")
    for task in status.get('next_tasks', []):
        report.append(f"  • {task}")
    
    report.append("\n【计划完成时间】")
    for task, time in status.get('estimated_completion', {}).items():
        report.append(f"  • {task}: {time}")
    
    return '\n'.join(report)


def send_to_feishu(report_text):
    """使用 OpenClaw CLI 发送消息到 Feishu"""
    try:
        # 用户 ID - 从当前会话获取
        user_id = "ou_d0263fe15ea63d08304b09b2f9131a51"
        
        # 使用完整的 openclaw 路径（cron 环境中 PATH 可能不完整）
        openclaw_cmd = "/root/.nvm/current/bin/openclaw"
        
        # 使用 openclaw message send 命令
        cmd = [
            openclaw_cmd,
            'message', 'send',
            '--channel', 'feishu',
            '--target', f'user:{user_id}',
            '--message', report_text
        ]
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.returncode == 0:
            print("✅ 消息已发送到 Feishu")
            return True
        else:
            print(f"❌ 发送失败：{result.stderr[:500] if result.stderr else result.stdout[:500]}")
            return False
            
    except FileNotFoundError:
        print("⚠️ 未找到 openclaw 命令")
        return False
    except Exception as e:
        print(f"❌ 发送失败：{e}")
        return False


if __name__ == '__main__':
    status = get_project_status()
    report = format_report(status)
    print(report)
    
    # 保存报告到文件
    output_dir = Path('/root/.openclaw/workspace/binance-trader-new/logs/reports')
    output_dir.mkdir(exist_ok=True)
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    output_file = output_dir / f'report_{timestamp}.txt'
    
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(report)
    
    print(f"\n💾 报告已保存：{output_file}")
    
    # 发送到 Feishu
    print("\n📤 正在发送 Feishu 消息...")
    send_to_feishu(report)
