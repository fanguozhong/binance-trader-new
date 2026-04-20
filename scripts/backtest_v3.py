#!/usr/bin/env python3
"""
回测 v8 - 策略v3激进版专用
"""
import requests
import pandas as pd
import numpy as np
from datetime import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.strategy.strategy_v3 import StrategyV3

BINANCE_URL = "https://fapi.binance.com/fapi/v1"

def get_klines(symbol='BTCUSDT', interval='1h', limit=2000):
    """获取K线"""
    params = {'symbol': symbol, 'interval': interval, 'limit': limit}
    resp = requests.get(f"{BINANCE_URL}/klines", params=params, timeout=30)
    data = resp.json()
    
    df = pd.DataFrame(data, columns=[
        'open_time', 'open', 'high', 'low', 'close', 'volume',
        'close_time', 'quote_volume', 'trades', 'taker_buy_base',
        'taker_buy_quote', 'ignore'
    ])
    for col in ['open', 'high', 'low', 'close', 'volume']:
        df[col] = df[col].astype(float)
    df['open_time'] = pd.to_datetime(df['open_time'], unit='ms')
    return df

def run_backtest(symbol='BTCUSDT', days=30, leverage=5, fee=0.0004):
    """回测 v3 策略"""
    print(f"\n{'='*60}")
    print(f"🚀 回测 v3 激进版 | {symbol} | {days}天 | {leverage}x杠杆")
    print(f"{'='*60}")
    
    # 获取数据
    limit = min(days * 24 + 200, 2000)
    df = get_klines(symbol, '1h', limit)
    print(f"📥 获取 {len(df)} 条 K 线 {df['open_time'].iloc[0].date()} ~ {df['open_time'].iloc[-1].date()}")
    
    # 计算指标
    strategy = StrategyV3()
    df = strategy.calculate_indicators(df)
    
    # 回测参数
    initial = 10000.0
    balance = initial
    position = 0.0
    entry_price = 0.0
    entry_sl = 0.0
    entry_tp = 0.0
    entry_ts = 0.0
    trades = []
    wins = 0
    losses = 0
    
    # 用于追踪
    peak = initial
    max_dd = 0.0
    
    start_idx = 100  # 预热期
    for i in range(start_idx, len(df) - 1):
        curr = df.iloc[i]
        
        if position == 0:
            # === 无持仓：检查是否入场 ===
            data_1h = df.iloc[:i+1]
            data_4h = df.iloc[:i+1]  # 简化用同一数据
            
            signal = strategy.generate_signal({'1h': data_1h, '4h': data_4h})
            
            if signal['signal'] in ['buy', 'strong_buy']:
                entry_price = curr['close']
                position_size = balance * signal.get('position_size', 0.2)
                position = (position_size / entry_price) * leverage
                
                # 设置止损止盈
                if signal.get('stop_loss'):
                    entry_sl = signal['stop_loss']
                else:
                    entry_sl = entry_price * (1 - 0.02 / leverage)  # 默认2%
                
                if signal.get('take_profit'):
                    entry_tp = signal['take_profit']
                else:
                    entry_tp = entry_price * (1 + 0.04 / leverage)  # 默认4%
                
                entry_ts = signal.get('trailing_stop', entry_tp * 0.5)
                entry_time = curr['open_time']
                
                sig_name = '强买入' if signal['signal'] == 'strong_buy' else '买入'
                print(f"🟢 [{entry_time.strftime('%m-%d %H:%M')}] {sig_name} @ ${entry_price:.2f}")
                print(f"   SL: ${entry_sl:.2f} ({abs(entry_sl-entry_price)/entry_price*100:.2f}%)")
                print(f"   TP: ${entry_tp:.2f} ({abs(entry_tp-entry_price)/entry_price*100:.2f}%)")
                print(f"   评分: {signal['details'].get('buy_score','?')}, 信号数: {signal['details'].get('num_buy_signals','?')}")
                print(f"   {', '.join(signal['reasons'][:3])}")
        
        else:
            # === 有持仓：检查止损/止盈/追踪止损 ===
            pnl_pct = (curr['close'] - entry_price) / entry_price * leverage
            curr_ts = entry_ts if curr['close'] > entry_ts else curr['close'] * 0.998  # 追踪止损
            
            exited = False
            exit_reason = ''
            
            # 止损
            if curr['low'] <= entry_sl:
                exit_price = entry_sl
                exit_reason = '止损'
                exited = True
            # 止盈
            elif curr['high'] >= entry_tp:
                exit_price = entry_tp
                exit_reason = '止盈'
                exited = True
            # 追踪止损
            elif curr['close'] < curr_ts:
                exit_price = curr_ts
                exit_reason = '追踪止损'
                exited = True
            # 强制平仓（超过20%亏损）
            elif pnl_pct < -4:
                exit_price = curr['close']
                exit_reason = '强平'
                exited = True
            
            if exited:
                pnl = (exit_price - entry_price) * position - (position * exit_price * fee * 2)
                balance += pnl
                
                is_win = pnl > 0
                if is_win:
                    wins += 1
                else:
                    losses += 1
                
                trades.append({
                    'entry': entry_time, 'exit': curr['open_time'],
                    'side': 'LONG', 'entry': entry_price, 'exit': exit_price,
                    'pnl': pnl, 'pnl_pct': pnl_pct, 'reason': exit_reason
                })
                
                emoji = '✅' if is_win else '❌'
                print(f"{emoji} [{curr['open_time'].strftime('%m-%d %H:%M')}] {exit_reason} @ ${exit_price:.2f} {pnl_pct:+.1f}% ${pnl:+,.2f}")
                
                # 更新回撤
                if balance > peak:
                    peak = balance
                dd = (peak - balance) / peak * 100
                if dd > max_dd:
                    max_dd = dd
                
                position = 0
    
    # 最后持仓
    if position > 0:
        last = df.iloc[-1]['close']
        pnl = (last - entry_price) * position - (position * last * fee * 2)
        balance += pnl
        trades.append({'entry': entry_time, 'exit': df.iloc[-1]['open_time'],
                       'side': 'LONG', 'entry': entry_price, 'exit': last,
                       'pnl': pnl, 'pnl_pct': pnl_pct, 'reason': '日终平仓'})
        if pnl > 0: wins += 1
        else: losses += 1
        print(f"📕 [{df.iloc[-1]['open_time'].strftime('%m-%d %H:%M')}] 日终平仓 @ ${last:.2f} ${pnl:+,.2f}")
    
    # 统计
    total = len(trades)
    win_rate = wins / total * 100 if total > 0 else 0
    total_return = (balance / initial - 1) * 100
    total_pnl = balance - initial
    
    period_days = (df['open_time'].iloc[-1] - df['open_time'].iloc[start_idx]).days
    months = max(period_days / 30, 1)
    monthly_return = ((balance / initial) ** (1 / months) - 1) * 100
    
    avg_win = sum(t['pnl'] for t in trades if t['pnl'] > 0) / max(wins, 1)
    avg_loss = sum(abs(t['pnl']) for t in trades if t['pnl'] < 0) / max(losses, 1)
    profit_factor = avg_win / avg_loss if avg_loss > 0 else 0
    
    print(f"\n{'='*60}")
    print(f"📊 回测统计")
    print(f"{'='*60}")
    print(f"  总交易次数：{total}")
    print(f"  盈利/亏损：{wins}/{losses}")
    print(f"  胜率：{win_rate:.1f}%")
    print(f"  总收益：{total_pnl:+,.2f} USDT ({total_return:+.2f}%)")
    print(f"  月均收益：{monthly_return:+.2f}%")
    print(f"  最大回撤：{max_dd:.2f}%")
    print(f"  盈利因子：{profit_factor:.2f}")
    print(f"  最终资金：${balance:,.2f}")
    print(f"{'='*60}")
    
    # 评分
    score = 0
    if monthly_return >= 5: score += 1
    if monthly_return >= 10: score += 1
    if win_rate >= 50: score += 1
    if win_rate >= 60: score += 1
    if max_dd < 10: score += 1
    if max_dd < 5: score += 1
    if profit_factor >= 1.5: score += 1
    
    stars = '⭐' * score
    print(f"  综合评分：{stars} ({score}/7)")
    
    return {
        'trades': total, 'wins': wins, 'losses': losses,
        'win_rate': win_rate, 'total_return': total_return,
        'monthly': monthly_return, 'max_dd': max_dd,
        'profit_factor': profit_factor, 'final': balance,
        'score': score
    }

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--days', type=int, default=30)
    parser.add_argument('--symbol', type=str, default='BTCUSDT')
    parser.add_argument('--leverage', type=int, default=5)
    args = parser.parse_args()
    
    result = run_backtest(args.symbol, args.days, args.leverage)
    
    # 保存
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    os.makedirs('backtest', exist_ok=True)
    with open(f'backtest/result_{args.symbol}_{ts}.txt', 'w') as f:
        f.write(f"BTCUSDT 回测 v3 ({args.days}天)\n")
        f.write(f"交易数：{result['trades']}\n")
        f.write(f"胜率：{result['win_rate']:.1f}%\n")
        f.write(f"月收益：{result['monthly']:+.2f}%\n")
        f.write(f"最大回撤：{result['max_dd']:.2f}%\n")
        f.write(f"评分：{result['score']}/7\n")
