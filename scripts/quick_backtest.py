#!/usr/bin/env python3
"""
快速回测 v4 - 直接用 requests 获取数据，确保能跑
"""
import requests
import pandas as pd
import numpy as np
from datetime import datetime
import os

def get_klines(symbol='BTCUSDT', interval='1h', limit=2000):
    """直接从币安获取 K 线数据"""
    url = "https://fapi.binance.com/fapi/v1/klines"
    params = {'symbol': symbol, 'interval': interval, 'limit': limit}
    resp = requests.get(url, params=params, timeout=30)
    data = resp.json()
    
    df = pd.DataFrame(data, columns=[
        'open_time', 'open', 'high', 'low', 'close', 'volume',
        'close_time', 'quote_volume', 'trades', 'taker_buy_base',
        'taker_buy_quote', 'ignore'
    ])
    
    df['open'] = df['open'].astype(float)
    df['high'] = df['high'].astype(float)
    df['low'] = df['low'].astype(float)
    df['close'] = df['close'].astype(float)
    df['volume'] = df['volume'].astype(float)
    df['open_time'] = pd.to_datetime(df['open_time'], unit='ms')
    
    return df

def calc_indicators(df):
    """计算指标"""
    df = df.copy()
    df['ma20'] = df['close'].rolling(20).mean()
    df['ma50'] = df['close'].rolling(50).mean()
    df['ma200'] = df['close'].rolling(200).mean()
    
    # RSI
    delta = df['close'].diff()
    gain = delta.where(delta > 0, 0).rolling(14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
    rs = gain / loss
    df['rsi'] = 100 - (100 / (1 + rs))
    
    # MACD
    df['ema12'] = df['close'].ewm(span=12).mean()
    df['ema26'] = df['close'].ewm(span=26).mean()
    df['macd'] = df['ema12'] - df['ema26']
    df['macd_sig'] = df['macd'].ewm(span=9).mean()
    
    df['vol_ma20'] = df['volume'].rolling(20).mean()
    
    return df

def backtest(df, fee=0.0004):
    """简单策略回测"""
    print(f"\n{'='*50}")
    print(f"📊 回测结果")
    print(f"{'='*50}")
    
    initial = 10000
    balance = initial
    position = 0
    entry_price = 0
    trades = []
    
    # 参数
    tp = 0.03  # 3% 止盈
    sl = 0.015 # 1.5% 止损
    
    for i in range(250, len(df)):
        curr = df.iloc[i]
        prev = df.iloc[i-1]
        
        # 入场：金叉 + 趋势向上
        if position == 0:
            if (prev['ma20'] <= prev['ma50'] and curr['ma20'] > curr['ma50'] and 
                curr['close'] > curr['ma200']):
                position = balance / curr['close']
                entry_price = curr['close']
                balance -= position * curr['close'] * (1 + fee)
                entry_time = curr['open_time']
                print(f"🟢 [{curr['open_time']}] 开多 @ ${curr['close']:.2f}")
        
        # 出场
        elif position > 0:
            exit_reason = None
            
            if curr['close'] >= entry_price * (1 + tp):
                exit_reason = '止盈'
            elif curr['close'] <= entry_price * (1 - sl):
                exit_reason = '止损'
            elif (prev['ma20'] >= prev['ma50'] and curr['ma20'] < curr['ma50']):
                exit_reason = '死叉'
            elif curr['rsi'] > 80:
                exit_reason = 'RSI 超买'
            
            if exit_reason:
                profit = (curr['close'] - entry_price) * position
                profit -= position * curr['close'] * fee * 2
                balance += position * curr['close'] * (1 - fee)
                
                trades.append({
                    'entry': entry_time, 'exit': curr['open_time'],
                    'entry_price': entry_price, 'exit_price': curr['close'],
                    'profit': profit, 'reason': exit_reason
                })
                
                print(f"{exit_reason} [{curr['open_time']}] 平仓 @ ${curr['close']:.2f} ${profit:+.2f}")
                position = 0
    
    # 强平
    if position > 0:
        last = df.iloc[-1]['close']
        profit = (last - entry_price) * position - position * last * fee * 2
        balance += position * last * (1 - fee)
        trades.append({'entry': entry_time, 'exit': df.iloc[-1]['open_time'],
                       'entry_price': entry_price, 'exit_price': last, 'profit': profit})
        print(f"强平 @ ${last:.2f} ${profit:+.2f}")
    
    # 统计
    import pandas as pd
    df_t = pd.DataFrame(trades)
    total = len(trades)
    wins = len(df_t[df_t['profit'] > 0]) if total > 0 else 0
    total_profit = df_t['profit'].sum() if total > 0 else 0
    final = initial + total_profit
    ret = (final / initial - 1) * 100
    
    # 月收益
    days = (df.iloc[-1]['open_time'] - df.iloc[0]['open_time']).days
    months = max(days / 30, 1)
    monthly = ((final / initial) ** (1 / months) - 1) * 100
    
    # 回撤
    peak = initial
    max_dd = 0
    running = initial
    for t in trades:
        running += t['profit']
        if running > peak:
            peak = running
        dd = (peak - running) / peak * 100
        if dd > max_dd:
            max_dd = dd
    
    print(f"\n{'='*50}")
    print(f"总交易：{total} | 盈利：{wins} | 胜率：{wins/total*100:.1f}%" if total > 0 else "无交易")
    print(f"总收益：${total_profit:+.2f} ({ret:+.2f}%)")
    print(f"月均收益：{monthly:+.2f}%")
    print(f"最大回撤：{max_dd:.2f}%")
    print(f"最终：${final:,.2f}")
    print(f"{'✅ 达标 (>10%/月)!' if monthly >= 10 else '❌ 未达标，继续优化'}")
    print(f"{'='*50}\n")
    
    return {'trades': total, 'win_rate': wins/total*100 if total > 0 else 0,
            'monthly': monthly, 'max_dd': max_dd, 'target': monthly >= 10}

if __name__ == '__main__':
    print("🚀 快速回测 v4 - 确保能跑出版本\n")
    
    # 获取数据
    print("📥 获取 BTCUSDT 数据...")
    df = get_klines('BTCUSDT', '1h', 2000)
    print(f"✅ {len(df)} 条 K 线，{df['open_time'].iloc[0]} ~ {df['open_time'].iloc[-1]}")
    
    # 保存
    os.makedirs('data', exist_ok=True)
    df.to_csv('data/btcusdt_latest.csv', index=False)
    
    # 计算指标
    df = calc_indicators(df)
    
    # 回测
    result = backtest(df)
    
    # 保存结果
    os.makedirs('backtest', exist_ok=True)
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    with open(f'backtest/result_v4_{ts}.txt', 'w') as f:
        f.write(f"快速回测 v4\n")
        f.write(f"交易数：{result['trades']}\n")
        f.write(f"胜率：{result['win_rate']:.1f}%\n")
        f.write(f"月收益：{result['monthly']:+.2f}%\n")
        f.write(f"达标：{'是' if result['target'] else '否'}\n")
    
    print(f"📄 已保存：backtest/result_v4_{ts}.txt")
