"""
策略 v5 - 优化版 RSI + 趋势过滤 + ATR 动态止损

优化点:
1. 增加 EMA200 趋势过滤（只在多头趋势做多）
2. RSI 动态阈值（25/75 替代 30/70）
3. ATR 动态止损（1.5x ATR）
4. 成交量确认（成交量 > 20 日均量）
5. 止损止盈比 1:2.5
"""

import sys
import os
import pandas as pd
import numpy as np
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.strategy.strategy import Strategy


def calculate_atr(df, period=14):
    """计算 ATR"""
    high = df['high']
    low = df['low']
    close = df['close']
    
    tr1 = high - low
    tr2 = abs(high - close.shift(1))
    tr3 = abs(low - close.shift(1))
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    
    df['atr'] = tr.rolling(window=period).mean()
    return df


def backtest_v5(df, initial_balance=10000, fee=0.0004):
    """
    优化策略:
    - EMA200 趋势过滤
    - RSI < 25 超卖买入 (只在上升趋势)
    - ATR 动态止损
    - 1:2.5 止损止盈比
    """
    print(f"\n{'='*50}")
    print(f"策略 v5 - 优化版 (趋势 + RSI + ATR)")
    print(f"{'='*50}")
    
    strategy = Strategy()
    df = strategy.calculate_indicators(df)
    df = calculate_atr(df)
    df = df.dropna()
    
    # 计算 EMA200
    df['ema200'] = df['close'].rolling(window=200).mean()
    
    # 计算 20 日均量
    df['vol_ma20'] = df['volume'].rolling(window=20).mean()
    
    balance = initial_balance
    position = 0
    entry_price = 0
    trades = []
    
    # 参数优化
    rsi_buy = 25      # 更严格的超卖
    rsi_sell = 75     # 更严格的超买
    atr_mult_sl = 1.5 # ATR 倍数止损
    reward_ratio = 2.5 # 止盈/止损比
    
    print(f"   数据：{len(df)}条, {df.iloc[0]['timestamp']} ~ {df.iloc[-1]['timestamp']}")
    print(f"   参数：RSI<{rsi_buy} 买入, RSI>{rsi_sell} 卖出")
    print(f"   止损：{atr_mult_sl}x ATR | 止盈：{atr_mult_sl * reward_ratio}x ATR")
    print(f"   趋势过滤：价格 > EMA200")
    print()
    
    for i in range(250, len(df)):
        curr = df.iloc[i]
        
        # 趋势判断
        uptrend = curr['close'] > curr['ema200']
        volume_confirmed = curr['volume'] > curr['vol_ma20'] * 1.2  # 20% 放量
        
        # 多头仓位：RSI 超卖 + 上升趋势 + 放量
        if position == 0 and curr['rsi'] < rsi_buy and uptrend and volume_confirmed:
            pos_size = (balance * 0.20) / curr['close']
            entry_price = curr['close']
            atr = curr['atr']
            
            stop_loss = entry_price - (atr * atr_mult_sl)
            take_profit = entry_price + (atr * atr_mult_sl * reward_ratio)
            
            position = pos_size
            balance -= pos_size * curr['close'] * (1 + fee)
            entry_time = curr['timestamp']
            
            print(f"   🟢 [{curr['timestamp']}] RSI={curr['rsi']:.1f} ATR={atr:.2f} 买入 @ ${curr['close']:.2f}")
            print(f"      止损=${stop_loss:.2f} 止盈=${take_profit:.2f}")
        
        elif position > 0:
            low = curr['low']
            high = curr['high']
            
            # 计算当前止损止盈
            curr_atr = curr['atr']
            stop_loss = entry_price - (curr_atr * atr_mult_sl)
            take_profit = entry_price + (curr_atr * atr_mult_sl * reward_ratio)
            
            # RSI 超买提前止盈
            if curr['rsi'] > rsi_sell:
                exit_price = curr['close']
                pnl = (exit_price - entry_price) * position / entry_price * 100
                balance += position * exit_price * (1 - fee)
                profit = position * (exit_price - entry_price)
                trades.append({'type': 'sell', 'reason': 'RSI 超买', 'pnl': profit, 'pnl_pct': pnl})
                print(f"   🔴 [{curr['timestamp']}] RSI={curr['rsi']:.1f} 超buy 止盈 @ ${exit_price:.2f} ${profit:.2f}")
                position = 0
            
            # 止损
            elif low <= stop_loss:
                exit_price = stop_loss
                pnl = (exit_price - entry_price) * position / entry_price * 100
                balance += position * exit_price * (1 - fee)
                profit = position * (exit_price - entry_price)
                trades.append({'type': 'sell', 'reason': '止损', 'pnl': profit, 'pnl_pct': pnl})
                print(f"   🔴 [{curr['timestamp']}] 止损 @ ${exit_price:.2f} ${profit:.2f}")
                position = 0
            
            # 止盈
            elif high >= take_profit:
                exit_price = take_profit
                pnl = (exit_price - entry_price) * position / entry_price * 100
                balance += position * exit_price * (1 - fee)
                profit = position * (exit_price - entry_price)
                trades.append({'type': 'sell', 'reason': '止盈', 'pnl': profit, 'pnl_pct': pnl})
                print(f"   🟡 [{curr['timestamp']}] 止盈 @ ${exit_price:.2f} ${profit:.2f}")
                position = 0
    
    # 计算最终结果
    if position > 0:
        balance += position * df.iloc[-1]['close'] * (1 - fee)
    
    final_balance = balance
    total_return = ((final_balance - initial_balance) / initial_balance) * 100
    
    # 统计
    total_trades = len(trades)
    winning_trades = len([t for t in trades if t['pnl'] > 0])
    win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0
    total_pnl = sum(t['pnl'] for t in trades)
    
    # 最大回撤计算
    peak = initial_balance
    min_balance = initial_balance
    test_balance = initial_balance
    for trade in trades:
        test_balance += trade['pnl']
        if test_balance > peak:
            peak = test_balance
        if test_balance < min_balance:
            min_balance = test_balance
    max_drawdown = ((peak - min_balance) / peak * 100) if peak > 0 else 0
    
    print()
    print(f"{'='*50}")
    print(f"📊 结果 v5")
    print(f"{'='*50}")
    print(f"   初始资金：${initial_balance:.2f}")
    print(f"   最终资金：${final_balance:.2f}")
    print(f"   总收益率：{total_return:.2f}%")
    print(f"   交易次数：{total_trades}")
    print(f"   胜率：{win_rate:.1f}% ({winning_trades}/{total_trades})")
    print(f"   总盈亏：${total_pnl:.2f}")
    print(f"   最大回撤：{max_drawdown:.2f}%")
    print(f"{'='*50}")
    
    # 月均收益
    days = len(df) / 24  # 小时数据
    months = days / 24 / 30
    monthly_return = total_return / months if months > 0 else 0
    print(f"   周期：{days:.0f}天 ({months:.1f}月)")
    print(f"   月均收益：{monthly_return:.2f}%")
    
    return {
        'total_return': total_return,
        'win_rate': win_rate,
        'total_trades': total_trades,
        'max_drawdown': max_drawdown,
        'monthly_return': monthly_return
    }


if __name__ == '__main__':
    from scripts.download_history import download_kline_data
    
    # 下载数据
    print("📥 下载历史数据...")
    df = download_kline_data(symbol='BTCUSDT', interval='1h', days=90)
    
    if df is not None and len(df) > 0:
        print(f"✅ 数据加载完成：{len(df)}条 K 线")
        result = backtest_v5(df)
        
        # 判断是否达标
        if result['monthly_return'] > 5:
            print("\n🎯 策略达标！月收益 > 5%")
        else:
            print(f"\n⚠️ 策略未达标，月收益 {result['monthly_return']:.2f}% < 5%")
    else:
        print("❌ 数据下载失败")
