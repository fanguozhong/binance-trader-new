#!/usr/bin/env python3
"""
扩展回测 - 长周期 + 杠杆验证
测试 90 天/180 天/365 天，并加入杠杆计算
"""

import sys
import os
sys.path.insert(0, '/root/.openclaw/workspace/binance-trader-new')
os.chdir('/root/.openclaw/workspace/binance-trader-new')

from datetime import datetime, timedelta
import pandas as pd
import numpy as np
from src.data.market_data import MarketData
from src.strategy.strategy import Strategy

def download_extended_data(symbol='BTCUSDT', days=180, interval='1h'):
    """下载更长周期的历史数据"""
    print(f"\n📥 下载 {symbol} 历史数据 ({days}天)...")
    
    md = MarketData()
    klines_per_day = 24
    limit = days * klines_per_day
    
    df = md.get_klines(symbol=symbol, interval=interval, limit=limit)
    
    if df is None or df.empty:
        print("   ❌ 未获取到数据")
        return None
    
    df = df.rename(columns={
        'open_time': 'timestamp',
        'open': 'open', 'high': 'high', 
        'low': 'low', 'close': 'close', 'volume': 'volume'
    })
    
    print(f"   ✅ 下载完成：{len(df)} 条 K 线")
    print(f"   时间范围：{df['timestamp'].iloc[0]} 至 {df['timestamp'].iloc[-1]}")
    
    # 保存数据
    data_file = f"data/{symbol}_history_extended_{days}d.csv"
    df.to_csv(data_file, index=False)
    print(f"   💾 数据已保存：{data_file}")
    
    return df

def run_backtest_with_leverage(df, symbol='BTCUSDT', initial_balance=10000.0, 
                                leverage=5, fee_rate=0.001):
    """
    带杠杆的回测
    
    参数:
        leverage: 杠杆倍数 (1=无杠杆，5=5 倍杠杆)
        fee_rate: 手续费率 (默认 0.1%)
    """
    print(f"\n{'='*60}")
    print(f"🧪 杠杆回测 - {symbol}")
    print(f"{'='*60}")
    print(f"   初始资金：${initial_balance:,.2f}")
    print(f"   杠杆：{leverage}x")
    print(f"   手续费率：{fee_rate*100}%")
    print(f"   数据条数：{len(df)}")
    print(f"{'='*60}")
    
    # 计算技术指标
    strategy = Strategy()
    df = strategy.calculate_indicators(df)
    df = df.dropna()
    
    if len(df) < 200:
        print("❌ 数据量不足")
        return None
    
    # 回测变量
    balance = initial_balance
    position = 0
    entry_price = 0
    entry_time = None
    trades = []
    
    # 策略参数
    STOP_LOSS_PCT = 0.02 / leverage  # 杠杆下的止损需要调整
    TAKE_PROFIT_PCT = 0.12 / leverage  # 杠杆下的止盈需要调整
    ENTRY_SCORE_THRESHOLD = 4
    VOLUME_RATIO_THRESHOLD = 1.3
    
    # 遍历回测
    for i in range(200, len(df)):
        current = df.iloc[i]
        prev = df.iloc[i-1]
        
        if position == 0:
            # 计算入场分数
            score = 0
            reasons = []
            
            if prev['ma_20'] <= prev['ma_50'] and current['ma_20'] > current['ma_50']:
                score += 2
                reasons.append('MA 金叉')
            if prev['macd'] <= prev['macd_signal'] and current['macd'] > current['macd_signal']:
                score += 1
                reasons.append('MACD 金叉')
            if current['close'] > current['ma_200']:
                score += 1
                reasons.append('价格在 MA200 上方')
            if current['volume_ratio'] > VOLUME_RATIO_THRESHOLD:
                score += 1
                reasons.append('成交量放大')
            if 30 < current['rsi'] < 70:
                score += 1
                reasons.append('RSI 适中')
            
            if score >= ENTRY_SCORE_THRESHOLD:
                # 使用杠杆开仓
                position_value = balance * leverage * 0.95  # 使用 95% 资金
                position = position_value / current['close']
                entry_price = current['close']
                entry_time = current['timestamp']
                position_fee = position * current['close'] * fee_rate
                balance = balance - position_fee  # 只扣除手续费（杠杆交易）
                
                print(f"   🟢 [{current['timestamp']}] 开多@${current['close']:.2f} | 分数:{score} | 仓位:{position:.4f}")
        
        elif position > 0:
            # 检查出场条件
            price_change_pct = (current['close'] - entry_price) / entry_price
            
            # MA 死叉
            if prev['ma_20'] >= prev['ma_50'] and current['ma_20'] < current['ma_50']:
                exit_value = position * current['close'] * (1 - fee_rate)
                pnl = exit_value - position * entry_price
                balance += exit_value
                
                trades.append({
                    'entry_time': entry_time, 'exit_time': current['timestamp'],
                    'entry_price': entry_price, 'exit_price': current['close'],
                    'profit': pnl, 'profit_pct': pnl / (entry_price * position) * 100,
                    'reason': 'MA 死叉'
                })
                print(f"   🔴 [{current['timestamp']}] MA 死叉 @ ${current['close']:.2f} | 盈亏：${pnl:+.2f}")
                position = 0
            
            # 止损
            elif price_change_pct <= -STOP_LOSS_PCT:
                exit_value = position * current['close'] * (1 - fee_rate)
                pnl = exit_value - position * entry_price
                balance += exit_value
                trades.append({
                    'entry_time': entry_time, 'exit_time': current['timestamp'],
                    'entry_price': entry_price, 'exit_price': current['close'],
                    'profit': pnl, 'profit_pct': pnl / (entry_price * position) * 100,
                    'reason': '止损'
                })
                print(f"   ⛔ [{current['timestamp']}] 止损 @ ${current['close']:.2f} | 盈亏：${pnl:+.2f}")
                position = 0
            
            # 止盈
            elif price_change_pct >= TAKE_PROFIT_PCT:
                exit_value = position * current['close'] * (1 - fee_rate)
                pnl = exit_value - position * entry_price
                balance += exit_value
                trades.append({
                    'entry_time': entry_time, 'exit_time': current['timestamp'],
                    'entry_price': entry_price, 'exit_price': current['close'],
                    'profit': pnl, 'profit_pct': pnl / (entry_price * position) * 100,
                    'reason': '止盈'
                })
                print(f"   ✅ [{current['timestamp']}] 止盈 @ ${current['close']:.2f} | 盈亏：${pnl:+.2f}")
                position = 0
            
            # RSI 超买
            elif current['rsi'] > 75:
                exit_value = position * current['close'] * (1 - fee_rate)
                pnl = exit_value - position * entry_price
                balance += exit_value
                trades.append({
                    'entry_time': entry_time, 'exit_time': current['timestamp'],
                    'entry_price': entry_price, 'exit_price': current['close'],
                    'profit': pnl, 'profit_pct': pnl / (entry_price * position) * 100,
                    'reason': 'RSI 超买'
                })
                print(f"   🟡 [{current['timestamp']}] RSI 超买 @ ${current['close']:.2f} | 盈亏：${pnl:+.2f}")
                position = 0
    
    # 强制平仓
    if position > 0:
        last_price = df.iloc[-1]['close']
        exit_value = position * last_price * (1 - fee_rate)
        pnl = exit_value - position * entry_price
        balance += exit_value
        trades.append({
            'entry_time': entry_time, 'exit_time': df.iloc[-1]['timestamp'],
            'entry_price': entry_price, 'exit_price': last_price,
            'profit': pnl, 'profit_pct': pnl / (entry_price * position) * 100,
            'reason': '强制平仓'
        })
    
    # 计算统计
    trades_df = pd.DataFrame(trades)
    total_trades = len(trades_df)
    win_trades = len(trades_df[trades_df['profit'] > 0]) if total_trades > 0 else 0
    loss_trades = total_trades - win_trades
    win_rate = win_trades / total_trades if total_trades > 0 else 0
    
    total_return = (balance - initial_balance) / initial_balance * 100
    days = (df.iloc[-1]['timestamp'] - df.iloc[0]['timestamp']) / pd.Timedelta(hours=1) / 24
    monthly_return = (1 + (balance - initial_balance) / initial_balance) ** (30 / max(days, 1)) - 1
    max_drawdown = trades_df['profit'].min() / initial_balance * 100 if total_trades > 0 else 0
    
    print(f"\n{'='*60}")
    print(f"📊 回测结果 {'='*60}")
    print(f"   初始资金：${initial_balance:,.2f}")
    print(f"   最终资金：${balance:,.2f}")
    print(f"   总收益：${balance - initial_balance:+,.2f} ({total_return:+.2f}%)")
    print(f"   交易次数：{total_trades}")
    print(f"   盈利次数：{win_trades}, 亏损次数：{loss_trades}")
    print(f"   胜率：{win_rate*100:.1f}%")
    print(f"   最大回撤：{max_drawdown:.2f}%")
    print(f"   测试周期：{days:.1f}天")
    print(f"   月均收益：{monthly_return*100:.2f}%")
    print(f"{'='*60}")
    
    return {
        'initial_balance': initial_balance,
        'final_balance': balance,
        'total_return': total_return,
        'monthly_return': monthly_return * 100,
        'total_trades': total_trades,
        'win_trades': win_trades,
        'loss_trades': loss_trades,
        'win_rate': win_rate,
        'max_drawdown': max_drawdown,
        'days': days,
        'trades': trades_df
    }

if __name__ == "__main__":
    print("="*60)
    print("🚀 扩展回测 - 长周期 + 杠杆验证")
    print("="*60)
    
    # 1. 下载 180 天数据
    df_180 = download_extended_data('BTCUSDT', days=180)
    
    if df_180 is not None:
        # 2. 无杠杆回测（1x）
        print("\n\n" + "="*60)
        print("📊 测试 1: 无杠杆回测 (1x)")
        print("="*60)
        result_1x = run_backtest_with_leverage(df_180.copy(), leverage=1)
        
        # 3. 5 倍杠杆回测
        print("\n\n" + "="*60)
        print("📊 测试 2: 5 倍杠杆回测 (5x)")
        print("="*60)
        result_5x = run_backtest_with_leverage(df_180.copy(), leverage=5)
        
        # 4. 对比结果
        print("\n\n" + "="*60)
        print("📊 结果对比")
        print("="*60)
        print(f"{'指标':<20} | {'无杠杆 (1x)':<12} | {'5 倍杠杆 (5x)':<12}")
        print("-"*50)
        print(f"{'总收益率':<20} | {result_1x['total_return']:>+11.2f}% | {result_5x['total_return']:>+11.2f}%")
        print(f"{'月均收益':<20} | {result_1x['monthly_return']:>+11.2f}% | {result_5x['monthly_return']:>+11.2f}%")
        print(f"{'交易次数':<20} | {result_1x['total_trades']:>11} | {result_5x['total_trades']:>11}")
        print(f"{'胜率':<20} | {result_1x['win_rate']*100:>10.1f}% | {result_5x['win_rate']*100:>10.1f}%")
        print(f"{'最大回撤':<20} | {result_1x['max_drawdown']:>+11.2f}% | {result_5x['max_drawdown']:>+11.2f}%")
        print(f"{'测试周期':<20} | {result_1x['days']:>11.1f}天 | {result_5x['days']:>10.1f}天")
        print("="*60)
