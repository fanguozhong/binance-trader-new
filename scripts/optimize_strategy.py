"""
策略优化脚本 - 参数网格搜索 + 历史数据回归
通过回测找到最优策略参数
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import datetime
import pandas as pd
import json
from itertools import product
from typing import Dict
from src.data_collector import DataCollector
from src.backtester import Backtester
from config.config import CONFIG


def optimize_strategy(symbol: str = 'BTCUSDT', days: int = 30):
    """
    策略参数优化 - 网格搜索
    
    优化参数：
    - 止损百分比
    - 止盈百分比
    - 仓位百分比
    - 情绪分数阈值
    """
    print(f"\n{'='*70}")
    print(f"🔬 策略优化 - 网格搜索")
    print(f"{'='*70}")
    print(f"   交易对：{symbol}")
    print(f"   回测天数：{days}")
    print(f"{'='*70}\n")
    
    # 下载历史数据
    dc = DataCollector(CONFIG['api_key'], CONFIG['api_secret'], testnet=False)
    
    print(f"📥 下载历史数据...")
    end_time = int(datetime.now().timestamp() * 1000)
    start_time = end_time - (days * 24 * 60 * 60 * 1000)
    
    klines = dc.client.futures_klines(
        symbol=symbol,
        interval='1h',
        limit=1000,
        startTime=start_time,
        endTime=end_time
    )
    
    df = pd.DataFrame(klines)
    df = df[[0, 1, 2, 3, 4, 5]]
    df.columns = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
    for col in ['open', 'high', 'low', 'close', 'volume']:
        df[col] = pd.to_numeric(df[col])
    df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
    
    print(f"   ✅ 获取 {len(df)} 条 K 线")
    print(f"   时间范围：{df['timestamp'].iloc[0]} 至 {df['timestamp'].iloc[-1]}\n")
    
    # 参数网格
    param_grid = {
        'stop_loss': [1.5, 2.0, 2.5, 3.0],
        'take_profit': [3.0, 4.0, 5.0, 6.0],
        'position_size': [20, 30, 40, 50],
        'sentiment': [0.5, 0.6, 0.7]
    }
    
    # 保存结果
    results = []
    total_combinations = len(param_grid['stop_loss']) * len(param_grid['take_profit']) * \
                        len(param_grid['position_size']) * len(param_grid['sentiment'])
    
    print(f"🔍 开始网格搜索，共 {total_combinations} 种参数组合...\n")
    
    for i, (sl, tp, ps, sent) in enumerate(product(
        param_grid['stop_loss'],
        param_grid['take_profit'],
        param_grid['position_size'],
        param_grid['sentiment']
    )):
        if (i + 1) % 10 == 0:
            print(f"   进度：{i+1}/{total_combinations}")
        
        # 创建回测器
        backtester = Backtester(initial_balance=10000.0)
        backtester.stop_loss_percent = sl
        backtester.take_profit_percent = tp
        backtester.position_size_percent = ps
        
        # 运行回测（不打印详细输出）
        import io
        import contextlib
        
        f = io.StringIO()
        with contextlib.redirect_stdout(f):
            report = backtester.run_backtest(df, symbol, sent)
        
        if 'performance' in report:
            results.append({
                'params': {
                    'stop_loss': sl,
                    'take_profit': tp,
                    'position_size': ps,
                    'sentiment': sent
                },
                'metrics': {
                    'total_return': report['performance']['total_return'],
                    'max_drawdown': report['performance']['max_drawdown'],
                    'sharpe_ratio': report['performance']['sharpe_ratio'],
                    'win_rate': report['trades']['win_rate'],
                    'total_trades': report['trades']['total_trades']
                },
                'score': calculate_score(report)
            })
    
    # 排序并显示最佳结果
    results.sort(key=lambda x: x['score'], reverse=True)
    
    print(f"\n{'='*70}")
    print(f"🏆 最优参数组合 (Top 5)")
    print(f"{'='*70}\n")
    
    for i, result in enumerate(results[:5]):
        params = result['params']
        metrics = result['metrics']
        
        print(f"#{i+1} 综合得分：{result['score']:.2f}")
        print(f"   参数:")
        print(f"      止损：{params['stop_loss']}%")
        print(f"      止盈：{params['take_profit']}%")
        print(f"      仓位：{params['position_size']}%")
        print(f"      情绪：{params['sentiment']}")
        print(f"   表现:")
        print(f"      收益率：{metrics['total_return']:+.2f}%")
        print(f"      最大回撤：{metrics['max_drawdown']:.2f}%")
        print(f"      夏普比率：{metrics['sharpe_ratio']:.2f}")
        print(f"      胜率：{metrics['win_rate']:.1f}%")
        print(f"      交易次数：{metrics['total_trades']}")
        print()
    
    # 保存结果
    os.makedirs('backtest', exist_ok=True)
    result_file = f"backtest/optimization_{symbol}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(result_file, 'w', encoding='utf-8') as f:
        json.dump({
            'symbol': symbol,
            'days': days,
            'optimization_time': datetime.now().isoformat(),
            'total_combinations': total_combinations,
            'top_5': results[:5],
            'all_results': results
        }, f, indent=2, ensure_ascii=False)
    
    print(f"📄 完整结果已保存：{result_file}")
    print(f"{'='*70}\n")
    
    # 返回最优参数
    if results:
        best = results[0]
        print(f"✅ 推荐使用最优参数配置回测系统")
        return best['params']
    
    return None


def calculate_score(report: Dict) -> float:
    """
    计算策略综合得分
    
    评分标准：
    - 收益率 (40%)
    - 夏普比率 (30%)
    - 最大回撤 (20%)
    - 胜率 (10%)
    """
    perf = report['performance']
    trades = report['trades']
    
    # 归一化各指标
    return_score = min(perf['total_return'] / 100, 5)  # 最多 5 分
    sharpe_score = min(perf['sharpe_ratio'] * 2, 5)  # 夏普*2，最多 5 分
    drawdown_score = max(0, 5 - perf['max_drawdown'] / 5)  # 回撤越小分越高
    winrate_score = trades['win_rate'] / 20  # 胜率最多 5 分
    
    # 加权平均
    total_score = (
        return_score * 0.4 +
        sharpe_score * 0.3 +
        drawdown_score * 0.2 +
        winrate_score * 0.1
    )
    
    return total_score


def validate_strategy(symbol: str = 'BTCUSDT', params: Dict = None, days: int = 60):
    """
    使用更长时间周期验证最优策略
    
    Args:
        symbol: 交易对
        params: 最优参数
        days: 验证天数
    """
    print(f"\n{'='*70}")
    print(f"✅ 策略验证 - 使用{days}天数据")
    print(f"{'='*70}")
    
    if params is None:
        params = {
            'stop_loss': 2.0,
            'take_profit': 4.0,
            'position_size': 30,
            'sentiment': 0.6
        }
    
    # 下载数据
    dc = DataCollector(CONFIG['api_key'], CONFIG['api_secret'], testnet=False)
    
    end_time = int(datetime.now().timestamp() * 1000)
    start_time = end_time - (days * 24 * 60 * 60 * 1000)
    
    klines = dc.client.futures_klines(
        symbol=symbol,
        interval='1h',
        limit=1000,
        startTime=start_time,
        endTime=end_time
    )
    
    df = pd.DataFrame(klines)
    df = df[[0, 1, 2, 3, 4, 5]]
    df.columns = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
    for col in ['open', 'high', 'low', 'close', 'volume']:
        df[col] = pd.to_numeric(df[col])
    df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
    
    # 使用最优参数回测
    backtester = Backtester(initial_balance=10000.0)
    backtester.stop_loss_percent = params['stop_loss']
    backtester.take_profit_percent = params['take_profit']
    backtester.position_size_percent = params['position_size']
    
    report = backtester.run_backtest(df, symbol, params['sentiment'])
    
    return report


if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='Binance 策略优化')
    parser.add_argument('--symbol', type=str, default='BTCUSDT', help='交易对')
    parser.add_argument('--days', type=int, default=30, help='优化天数')
    parser.add_argument('--validate', action='store_true', help='运行验证')
    parser.add_argument('--validate-days', type=int, default=60, help='验证天数')
    
    args = parser.parse_args()
    
    if args.validate:
        # 先优化
        best_params = optimize_strategy(args.symbol, args.days)
        # 再验证
        if best_params:
            validate_strategy(args.symbol, best_params, args.validate_days)
    else:
        optimize_strategy(args.symbol, args.days)
