#!/usr/bin/env python3
"""
杠杆回测对比 - 使用现有 30 天数据
测试 1x/3x/5x/10x 杠杆下的表现
"""

import sys
import os
sys.path.insert(0, '/root/.openclaw/workspace/binance-trader-new')
os.chdir('/root/.openclaw/workspace/binance-trader-new')

import pandas as pd
import numpy as np
from src.strategy.strategy import Strategy

def load_data():
    """加载现有数据"""
    data_file = 'data/BTCUSDT_history_20260317_144738.csv'
    df = pd.read_csv(data_file)
    print(f"📊 数据：{len(df)}条 K 线")
    print(f"   时间：{df.iloc[0]['timestamp']} 至 {df.iloc[-1]['timestamp']}")
    return df

def run_backtest_leverage(df, leverage=5, fee_rate=0.001, initial_balance=10000.0):
    """带杠杆的回测"""
    
    # 计算技术指标
    strategy = Strategy()
    df = strategy.calculate_indicators(df)
    df = df.dropna()
    
    if len(df) < 200:
        return None
    
    balance = initial_balance
    position = 0
    entry_price = 0
    trades = []
    
    # 参数
    STOP_LOSS_PCT = 0.02  # 2% 止损
    TAKE_PROFIT_PCT = 0.12  # 12% 止盈
    
    for i in range(200, len(df)):
        current = df.iloc[i]
        prev = df.iloc[i-1]
        
        if position == 0:
            # 入场条件
            score = 0
            if prev['ma_20'] <= prev['ma_50'] and current['ma_20'] > current['ma_50']:
                score += 2
            if prev['macd'] <= prev['macd_signal'] and current['macd'] > current['macd_signal']:
                score += 1
            if current['close'] > current['ma_200']:
                score += 1
            if current.get('volume_ratio', 0) > 1.3:
                score += 1
            if 30 < current['rsi'] < 70:
                score += 1
            
            if score >= 4:
                # 杠杆开仓
                position_value = balance * leverage * 0.95
                position = position_value / current['close']
                entry_price = current['close']
                fee = position * current['close'] * fee_rate
                balance -= fee
        
        elif position > 0:
            price_change = (current['close'] - entry_price) / entry_price
            # 杠杆后的盈亏
            leveraged_pnl = price_change * leverage
            
            # MA 死叉
            if prev['ma_20'] >= prev['ma_50'] and current['ma_20'] < current['ma_50']:
                exit_value = position * current['close'] * (1 - fee_rate) * leverage
                pnl = exit_value - position * entry_price * leverage
                balance += position * entry_price * leverage + pnl
                trades.append({'profit': pnl, 'reason': 'MA 死叉', 'pct': pnl/(entry_price*position*leverage)*100})
                position = 0
            
            # 止损 (考虑杠杆)
            elif price_change <= -STOP_LOSS_PCT:
                exit_value = position * current['close'] * (1 - fee_rate) * leverage
                pnl = exit_value - position * entry_price * leverage
                balance += position * entry_price * leverage + pnl
                trades.append({'profit': pnl, 'reason': '止损', 'pct': pnl/(entry_price*position*leverage)*100})
                position = 0
            
            # 止盈 (考虑杠杆)
            elif price_change >= TAKE_PROFIT_PCT:
                exit_value = position * current['close'] * (1 - fee_rate) * leverage
                pnl = exit_value - position * entry_price * leverage
                balance += position * entry_price * leverage + pnl
                trades.append({'profit': pnl, 'reason': '止盈', 'pct': pnl/(entry_price*position*leverage)*100})
                position = 0
            
            # RSI 超买
            elif current['rsi'] > 75:
                exit_value = position * current['close'] * (1 - fee_rate) * leverage
                pnl = exit_value - position * entry_price * leverage
                balance += position * entry_price * leverage + pnl
                trades.append({'profit': pnl, 'reason': 'RSI 超买', 'pct': pnl/(entry_price*position*leverage)*100})
                position = 0
    
    # 强制平仓
    if position > 0:
        last_price = df.iloc[-1]['close']
        exit_value = position * last_price * (1 - fee_rate) * leverage
        pnl = exit_value - position * entry_price * leverage
        balance += position * entry_price * leverage + pnl
        trades.append({'profit': pnl, 'reason': '强制平仓', 'pct': pnl/(entry_price*position*leverage)*100})
    
    # 统计
    trades_df = pd.DataFrame(trades)
    total_trades = len(trades_df)
    win_trades = len(trades_df[trades_df['profit'] > 0]) if total_trades > 0 else 0
    win_rate = win_trades / total_trades if total_trades > 0 else 0
    total_return = (balance - initial_balance) / initial_balance * 100
    
    return {
        'leverage': leverage,
        'final_balance': balance,
        'total_return': total_return,
        'total_trades': total_trades,
        'win_trades': win_trades,
        'win_rate': win_rate,
        'avg_profit': trades_df['profit'].mean() if total_trades > 0 else 0,
        'max_loss': trades_df['profit'].min() if total_trades > 0 else 0,
        'trades': trades_df
    }

if __name__ == "__main__":
    print("="*60)
    print("🚀 杠杆回测对比 - BTCUSDT 30 天数据")
    print("="*60)
    
    df = load_data()
    
    print("\n\n开始杠杆对比测试...\n")
    
    results = []
    for lev in [1, 3, 5, 10]:
        print(f"\n{'='*40}")
        print(f"📊 测试 {lev}x 杠杆")
        print(f"{'='*40}")
        result = run_backtest_leverage(df.copy(), leverage=lev)
        if result:
            results.append(result)
            print(f"最终资金：${result['final_balance']:,.2f}")
            print(f"总收益：{result['total_return']:+.2f}%")
            print(f"交易次数：{result['total_trades']}, 胜率：{result['win_rate']*100:.1f}%")
            print(f"最大亏损：${result['max_loss']:+.2f}")
    
    # 对比
    print("\n\n" + "="*70)
    print("📊 杠杆对比结果")
    print("="*70)
    print(f"{'杠杆':<8} | {'收益率':<12} | {'交易次数':<10} | {'胜率':<8} | {'最大亏损':<12}")
    print("-"*70)
    for r in results:
        print(f"{r['leverage']:>1}x       | {r['total_return']:>+11.2f}% | {r['total_trades']:>10} | {r['win_rate']*100:>6.1f}%   | ${r['max_loss']:>+10.2f}")
    print("="*70)
