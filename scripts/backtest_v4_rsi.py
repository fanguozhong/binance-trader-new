"""
策略 v4 - RSI 超卖反转策略
逻辑:
- RSI < 30 超卖买入，RSI > 70 超买卖出
- 快进快出，提高交易频率
- 止盈 2% / 止损 1%
"""

import sys
import os
import pandas as pd
import numpy as np
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.strategy.strategy import Strategy


def backtest_v4(df, initial_balance=10000, fee=0.0004):
    """
    RSI 反转策略:
    - RSI<30 买入，RSI>70 卖出
    - 快进快出
    """
    print(f"\n{'='*50}")
    print(f"策略 v4 - RSI 反转")
    print(f"{'='*50}")
    
    strategy = Strategy()
    df = strategy.calculate_indicators(df)
    df = df.dropna()
    
    balance = initial_balance
    position = 0
    entry_price = 0
    trades = []
    
    tp_pct = 0.02  # 2% 止盈
    sl_pct = 0.01  # 1% 止损
    
    print(f"   数据：{len(df)}条, {df.iloc[0]['timestamp']} ~ {df.iloc[-1]['timestamp']}")
    print(f"   止盈：{tp_pct*100}% | 止损：{sl_pct*100}%")
    print()
    
    for i in range(250, len(df)):
        curr = df.iloc[i]
        
        # RSI < 30 超卖买入
        if position == 0 and curr['rsi'] < 30:
            pos_size = (balance * 0.20) / curr['close']
            entry_price = curr['close']
            position = pos_size
            balance -= pos_size * curr['close'] * (1 + fee)
            entry_time = curr['timestamp']
            print(f"   🟢 [{curr['timestamp']}] RSI={curr['rsi']:.1f} 买入 @ ${curr['close']:.2f}")
        
        elif position > 0:
            exit_reason = None
            
            # RSI > 70 超买卖出
            if curr['rsi'] > 70:
                exit_reason = 'RSI 超买'
            # 止盈
            elif curr['close'] >= entry_price * (1 + tp_pct):
                exit_reason = '止盈'
            # 止损
            elif curr['close'] <= entry_price * (1 - sl_pct):
                exit_reason = '止损'
            # RSI 过高
            elif curr['rsi'] > 85:
                exit_reason = 'RSI 极高'
            
            if exit_reason:
                profit = (curr['close'] - entry_price) * position
                profit -= position * curr['close'] * fee * 2
                profit_pct = (curr['close'] / entry_price - 1) * 100
                
                balance += position * curr['close'] * (1 - fee)
                
                trades.append({
                    'entry': entry_time, 'exit': curr['timestamp'],
                    'entry_price': entry_price, 'exit_price': curr['close'],
                    'profit': profit, 'profit_pct': profit_pct,
                    'reason': exit_reason
                })
                
                print(f"   {exit_reason} [{curr['timestamp']}] 卖出 @ ${curr['close']:.2f} ${profit:+.2f}")
                
                position = 0
    
    # 强制平仓
    if position > 0:
        last = df.iloc[-1]['close']
        profit = (last - entry_price) * position - position * last * fee * 2
        balance += position * last * (1 - fee)
        trades.append({
            'entry': entry_time, 'exit': df.iloc[-1]['timestamp'],
            'entry_price': entry_price, 'exit_price': last,
            'profit': profit, 'profit_pct': (last/entry_price-1)*100,
            'reason': '到期'
        })
        print(f"   ⚪ 强平 ${profit:+.2f}")
    
    # 统计
    df_t = pd.DataFrame(trades)
    total = len(trades)
    wins = len(df_t[df_t['profit'] > 0]) if total > 0 else 0
    win_rate = wins/total*100 if total > 0 else 0
    total_profit = df_t['profit'].sum() if total > 0 else 0
    
    # 回撤
    peak = initial_balance
    max_dd = 0
    running = initial_balance
    for t in trades:
        running += t['profit']
        if running > peak:
            peak = running
        dd = (peak - running) / peak * 100
        if dd > max_dd:
            max_dd = dd
    
    final = initial_balance + total_profit
    ret = (final/initial_balance - 1) * 100
    days = (df.iloc[-1]['timestamp'] - df.iloc[0]['timestamp']).days
    monthly = ((final/initial_balance) ** (30/max(days,1)) - 1) * 100
    
    print(f"\n{'='*50}")
    print(f"📊 结果 v4")
    print(f"{'='*50}")
    print(f"   交易次数：{total}")
    print(f"   胜率：{win_rate:.1f}% ({wins}/{total})")
    print(f"   总收益：${total_profit:+.2f} ({ret:+.2f}%)")
    print(f"   月均收益：{monthly:+.2f}%")
    print(f"   最大回撤：{max_dd:.2f}%")
    print(f"{'='*50}")
    
    return {
        'trades': total, 'win_rate': win_rate, 'total_return': ret,
        'monthly_return': monthly, 'max_dd': max_dd, 'target_met': monthly >= 10
    }


if __name__ == '__main__':
    print("🚀 策略 v4 - RSI 反转")
    df = pd.read_csv('data/BTCUSDT_60d_201241.csv', parse_dates=['timestamp'])
    print(f"加载 {len(df)} 条数据")
    
    result = backtest_v4(df)
    print(f"\n月收益：{result['monthly_return']:+.2f}%, 达标：{result['target_met']}")
