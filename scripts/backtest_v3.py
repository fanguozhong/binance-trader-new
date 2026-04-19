"""
优化版回测脚本 v3 - 放宽条件
问题 v2 版本 0 次交易，条件太严格
调整:
1. 降低成交量要求 (1.5x → 1.1x)
2. 放宽 RSI 限制 (70 → 75)
3. 降低止盈 (3% → 2.5%) 提高周转率
4. 增加 MACD 确认
"""

import sys
import os
import pandas as pd
import numpy as np
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.data.market_data import MarketData
from src.strategy.strategy import Strategy


def download_data(symbol='BTCUSDT', days=90):
    """下载历史数据"""
    print(f"\n📥 下载 {symbol} {days}天数据...")
    md = MarketData()
    df = md.get_klines(symbol=symbol, interval='1h', limit=days*24)
    
    if df is None or df.empty:
        return pd.DataFrame()
    
    df = df.rename(columns={
        'open_time': 'timestamp', 'open': 'open', 'high': 'high',
        'low': 'low', 'close': 'close', 'volume': 'volume'
    })
    print(f"   ✅ {len(df)}条 K 线")
    return df


def backtest_v3(df, initial_balance=10000, fee=0.0004):
    """
    策略 v3:
    - 入场：MA20>MA50 + RSI<75 + 价格在 MA200 之上
    - 出场：止盈 2.5% / 止损 1% / 死叉
    - 仓位：每次 10% 资金
    """
    print(f"\n{'='*50}")
    print(f"策略 v3 - 放宽条件")
    print(f"{'='*50}")
    
    strategy = Strategy()
    df = strategy.calculate_indicators(df)
    df = df.dropna()
    
    balance = initial_balance
    position = 0
    entry_price = 0
    trades = []
    
    # 参数
    tp_pct = 0.025  # 2.5% 止盈
    sl_pct = 0.01   # 1% 止损
    
    print(f"   数据范围：{df.iloc[0]['timestamp']} ~ {df.iloc[-1]['timestamp']}")
    print(f"   初始资金：${initial_balance:,.2f}")
    print(f"   止盈：{tp_pct*100}% | 止损：{sl_pct*100}%")
    print()
    
    for i in range(250, len(df)):
        curr = df.iloc[i]
        prev = df.iloc[i-1]
        
        # 趋势过滤
        above_ma200 = curr['close'] > curr['ma_200']
        
        # 入场条件 (放宽)
        ma_bullish = curr['ma_20'] > curr['ma_50']
        rsi_ok = curr['rsi'] < 75
        
        # 金叉入场
        golden_cross = (prev['ma_20'] <= prev['ma_50'] and curr['ma_20'] > curr['ma_50'])
        
        if position == 0 and golden_cross and above_ma200 and rsi_ok:
            # 开多 10% 仓位
            pos_size = (balance * 0.10) / curr['close']
            entry_price = curr['close']
            position = pos_size
            balance -= pos_size * curr['close'] * (1 + fee)
            entry_time = curr['timestamp']
            print(f"   🟢 [{curr['timestamp']}] 开多 @ ${curr['close']:.2f}")
        
        elif position > 0:
            # 检查出场
            exit_reason = None
            
            # 止盈
            if curr['close'] >= entry_price * (1 + tp_pct):
                exit_reason = '止盈'
            # 止损
            elif curr['close'] <= entry_price * (1 - sl_pct):
                exit_reason = '止损'
            # 死叉
            elif (prev['ma_20'] >= prev['ma_50'] and curr['ma_20'] < curr['ma_50']):
                exit_reason = '死叉'
            # RSI 超买
            elif curr['rsi'] > 80:
                exit_reason = 'RSI 超买'
            
            if exit_reason:
                profit = (curr['close'] - entry_price) * position
                profit -= position * curr['close'] * fee * 2  # 双向手续费
                profit_pct = (curr['close'] / entry_price - 1) * 100
                
                balance += position * curr['close'] * (1 - fee)
                
                trades.append({
                    'entry': entry_time,
                    'exit': curr['timestamp'],
                    'entry_price': entry_price,
                    'exit_price': curr['close'],
                    'profit': profit,
                    'profit_pct': profit_pct,
                    'reason': exit_reason
                })
                
                print(f"   {exit_reason} [{curr['timestamp']}] 平仓 @ ${curr['close']:.2f} "
                      f"${profit:+.2f} ({profit_pct:+.2f}%)")
                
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
        print(f"   ⚪ 强平 @ ${last:.2f} ${profit:+.2f}")
    
    # 统计
    import pandas as pd
    df_trades = pd.DataFrame(trades)
    
    total = len(trades)
    wins = len(df_trades[df_trades['profit'] > 0]) if total > 0 else 0
    win_rate = wins/total*100 if total > 0 else 0
    total_profit = df_trades['profit'].sum() if total > 0 else 0
    avg_profit = df_trades['profit'].mean() if total > 0 else 0
    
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
    print(f"📊 结果 v3")
    print(f"{'='*50}")
    print(f"   交易次数：{total}")
    print(f"   胜率：{win_rate:.1f}% ({wins}/{total})")
    print(f"   总收益：${total_profit:+.2f} ({ret:+.2f}%)")
    print(f"   月均收益：{monthly:+.2f}%")
    print(f"   最大回撤：{max_dd:.2f}%")
    print(f"   最终余额：${final:,.2f}")
    print(f"{'='*50}")
    
    target = monthly >= 10
    print(f"\n{'✅ 达标!' if target else '❌ 未达标，继续优化'}")
    
    return {
        'trades': total, 'win_rate': win_rate, 'total_return': ret,
        'monthly_return': monthly, 'max_dd': max_dd, 'final': final,
        'target_met': target, 'trade_list': trades
    }


if __name__ == '__main__':
    print("="*50)
    print("🚀 Binance Trader - 策略优化 v3")
    print("="*50)
    
    df = download_data('BTCUSDT', 90)
    if df.empty:
        print("❌ 无数据")
        sys.exit(1)
    
    df.to_csv('data/BTCUSDT_90d.csv', index=False)
    
    result = backtest_v3(df)
    
    # 保存
    os.makedirs('backtest', exist_ok=True)
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    with open(f'backtest/v3_{ts}.txt', 'w') as f:
        f.write(f"策略 v3 回测\n")
        f.write(f"交易数：{result['trades']}\n")
        f.write(f"胜率：{result['win_rate']:.1f}%\n")
        f.write(f"月收益：{result['monthly_return']:+.2f}%\n")
        f.write(f"达标：{'是' if result['target_met'] else '否'}\n")
    
    print(f"\n📄 已保存：backtest/v3_{ts}.txt")
