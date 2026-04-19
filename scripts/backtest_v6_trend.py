#!/usr/bin/env python3
"""
策略 V6 - 趋势跟踪策略
EMA 金叉/死叉 + ADX 趋势强度过滤

优化点:
1. EMA12/EMA26 金叉买入，死叉卖出
2. ADX > 25 确认趋势强度
3. ATR 动态止损
4. 只在多头趋势中做多 (价格 > EMA200)
"""
import sys
import os
import pandas as pd
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def backtest_v6(df, initial_balance=10000, fee=0.0004):
    """
    趋势跟踪策略:
    - EMA12/EMA26 金叉买入
    - ADX > 25 确认趋势
    - ATR 动态止损 (2x ATR)
    - 价格 > EMA200 只做多
    """
    print(f"\n{'='*50}")
    print(f"策略 V6 - 趋势跟踪 (EMA + ADX)")
    print(f"{'='*50}")
    
    # 计算指标
    df = df.copy()
    
    # EMA
    df['ema12'] = df['close'].ewm(span=12).mean()
    df['ema26'] = df['close'].ewm(span=26).mean()
    df['ema200'] = df['close'].rolling(window=200).mean()
    
    # ADX
    df['tr'] = np.maximum(
        df['high'] - df['low'],
        np.maximum(
            abs(df['high'] - df['close'].shift()),
            abs(df['low'] - df['close'].shift())
        )
    )
    df['atr'] = df['tr'].rolling(14).mean()
    
    # +DI, -DI
    df['plus_dm'] = np.where(
        (df['high'] - df['high'].shift()) > (df['low'].shift() - df['low']),
        np.maximum(df['high'] - df['high'].shift(), 0),
        0
    )
    df['minus_dm'] = np.where(
        (df['low'].shift() - df['low']) > (df['high'] - df['high'].shift()),
        np.maximum(df['low'].shift() - df['low'], 0),
        0
    )
    df['+di'] = 100 * (df['plus_dm'].rolling(14).mean() / df['atr'])
    df['-di'] = 100 * (df['minus_dm'].rolling(14).mean() / df['atr'])
    
    # DX, ADX
    df['dx'] = 100 * abs(df['+di'] - df['-di']) / (df['+di'] + df['-di'])
    df['adx'] = df['dx'].rolling(14).mean()
    
    # 金叉死叉信号
    df['golden_cross'] = (df['ema12'] > df['ema26']) & (df['ema12'].shift(1) <= df['ema26'].shift(1))
    df['death_cross'] = (df['ema12'] < df['ema26']) & (df['ema12'].shift(1) >= df['ema26'].shift(1))
    
    # 回测
    balance = initial_balance
    position = None
    trades = 0
    wins = 0
    total_pnl = 0
    max_drawdown = 0
    peak = balance
    
    print(f"   数据：{len(df)}条, {df['timestamp'].iloc[0]} ~ {df['timestamp'].iloc[-1]}")
    print(f"   参数：EMA12/26 金叉，ADX>25, 止损 2x ATR")
    print(f"   趋势过滤：价格 > EMA200")
    
    for i in range(200, len(df)):
        curr = df.iloc[i]
        
        if pd.isna(curr['ema12']) or pd.isna(curr['adx']):
            continue
        
        # 无持仓，寻找买入机会
        if position is None:
            # 金叉 + ADX>25 + 价格在 EMA200 之上
            if curr['golden_cross'] and curr['adx'] > 25 and curr['close'] > curr['ema200']:
                entry_price = curr['close']
                stop_loss = entry_price - 2 * curr['atr']
                position = {
                    'entry': entry_price,
                    'sl': stop_loss,
                    'atr': curr['atr']
                }
                print(f"   🟢 [{curr['timestamp']}] EMA 金叉，ADX={curr['adx']:.1f} 买入 @ ${curr['close']:.4f}")
                print(f"      止损=${stop_loss:.4f}")
                
        # 有持仓，检查出场
        elif position is not None:
            low_price = curr['low']
            high_price = curr['high']
            
            # 止损
            if low_price <= position['sl']:
                pnl = (position['sl'] - position['entry']) * balance / position['entry']
                balance += pnl
                trades += 1
                if pnl > 0:
                    wins += 1
                total_pnl += pnl
                position = None
                
                if balance > peak:
                    peak = balance
                dd = (peak - balance) / peak * 100
                if dd > max_drawdown:
                    max_drawdown = dd
                    
                print(f"   🔴 [{curr['timestamp']}] 止损 @ ${curr['low']:.4f} ${pnl:.2f}")
            
            # 死叉出场
            elif curr['death_cross']:
                pnl = (curr['close'] - position['entry']) * balance / position['entry']
                balance += pnl
                trades += 1
                if pnl > 0:
                    wins += 1
                total_pnl += pnl
                position = None
                
                if balance > peak:
                    peak = balance
                dd = (peak - balance) / peak * 100
                if dd > max_drawdown:
                    max_drawdown = dd
                    
                print(f"   🔴 [{curr['timestamp']}] EMA 死叉 卖出 @ ${curr['close']:.4f} ${pnl:.2f}")
    
    # 计算结果
    total_return = (balance - initial_balance) / initial_balance * 100
    win_rate = wins / trades * 100 if trades > 0 else 0
    
    days = len(df) / 24
    months = days / 30
    monthly_return = (balance - initial_balance) / initial_balance / months * 100 if months > 0 else 0
    
    print(f"\n{'='*50}")
    print(f"📊 结果 V6")
    print(f"{'='*50}")
    print(f"   初始资金：${initial_balance:.2f}")
    print(f"   最终资金：${balance:.2f}")
    print(f"   总收益率：{total_return:.2f}%")
    print(f"   交易次数：{trades}")
    print(f"   胜率：{win_rate:.1f}% ({wins}/{trades})")
    print(f"   总盈亏：${total_pnl:.2f}")
    print(f"   最大回撤：{max_drawdown:.2f}%")
    print(f"{'='*50}")
    print(f"   周期：{days:.0f}天 ({months:.1f}月)")
    print(f"   月均收益：{monthly_return:.2f}%")
    
    status = "✅ 达标" if monthly_return > 5 else "⚠️ 未达标"
    print(f"   {status}: 月收益 {monthly_return:.2f}%")
    
    return {
        'total_return': total_return,
        'win_rate': win_rate,
        'total_trades': trades,
        'monthly_return': monthly_return,
        'max_drawdown': max_drawdown
    }


if __name__ == '__main__':
    from scripts.download_history import download_kline_data
    
    print("📥 下载 DOGEUSDT 历史数据...")
    df = download_kline_data(symbol='DOGEUSDT', interval='1h', days=365)
    
    if df is not None and len(df) > 0:
        print(f"✅ 数据加载完成：{len(df)}条 K 线")
        result = backtest_v6(df)
        
        if result['monthly_return'] > 5:
            print("\n🎯 策略达标！月收益 > 5%")
        else:
            print(f"\n⚠️ 策略未达标，月收益 {result['monthly_return']:.2f}% < 5%")
    else:
        print("❌ 数据下载失败")
