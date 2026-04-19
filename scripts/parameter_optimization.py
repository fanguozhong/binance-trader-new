#!/usr/bin/env python3
"""
V5 策略参数优化 - 网格搜索最佳参数
"""
import sys
sys.path.insert(0, '/root/.openclaw/workspace/binance-trader-new')

from scripts.download_history import download_kline_data
import pandas as pd
import numpy as np

def backtest_with_params(df, rsi_buy=25, rsi_sell=75, sl_atr=1.5, tp_atr=3.75, fee=0.0004):
    """使用指定参数回测"""
    df = df.copy()
    
    # 计算指标 (使用行内计算，避免依赖 Strategy 类)
    # RSI
    delta = df['close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss
    df['rsi'] = 100 - (100 / (1 + rs))
    
    # EMA200
    df['ema200'] = df['close'].rolling(window=200).mean()
    
    # ATR
    high = df['high']
    low = df['low']
    close = df['close']
    tr1 = high - low
    tr2 = abs(high - close.shift(1))
    tr3 = abs(low - close.shift(1))
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    df['atr'] = tr.rolling(window=14).mean()
    
    balance = 10000
    position = None
    trades = 0
    wins = 0
    total_pnl = 0
    max_drawdown = 0
    peak = balance
    
    for i in range(200, len(df)):
        curr = df.iloc[i]
        
        if pd.isna(curr['rsi']) or pd.isna(curr['atr']):
            continue
        
        # 无持仓，寻找买入机会
        if position is None:
            # RSI 超卖 + 价格在 EMA200 之上
            if curr['rsi'] < rsi_buy and curr['close'] > curr['ema200']:
                # 成交量确认
                vol_ma = df.iloc[i-20:i]['volume'].mean()
                if curr['volume'] > vol_ma:
                    entry_price = curr['close']
                    stop_loss = entry_price - sl_atr * curr['atr']
                    take_profit = entry_price + tp_atr * curr['atr']
                    position = {
                        'entry': entry_price,
                        'sl': stop_loss,
                        'tp': take_profit,
                        'atr': curr['atr']
                    }
        else:
            # 检查止损/止盈
            low_price = curr['low']
            high_price = curr['high']
            
            # 止损
            if low_price <= position['sl']:
                pnl = (position['sl'] - position['entry']) * 10000 / position['entry']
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
            
            # 止盈
            elif high_price >= position['tp']:
                pnl = (position['tp'] - position['entry']) * 10000 / position['entry']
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
            
            # RSI 超买主动止盈
            elif curr['rsi'] > rsi_sell:
                pnl = (curr['close'] - position['entry']) * 10000 / position['entry']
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
    
    # 计算月均收益
    days = len(df) / 24  # 每小时数据
    months = days / 30
    monthly_return = (balance - 10000) / months / 10000 * 100 if months > 0 else 0
    win_rate = wins / trades * 100 if trades > 0 else 0
    
    return {
        'monthly_return': monthly_return,
        'win_rate': win_rate,
        'total_trades': trades,
        'total_pnl': total_pnl,
        'max_drawdown': max_drawdown
    }


if __name__ == '__main__':
    print("=" * 70)
    print("V5 策略参数优化 - 网格搜索")
    print("=" * 70)
    
    # 下载 DOGEUSDT 1 年数据
    print("\n📥 下载 DOGEUSDT 1 年数据...")
    df = download_kline_data(symbol='DOGEUSDT', interval='1h', days=365)
    
    if df is None or len(df) == 0:
        print("❌ 数据获取失败")
        sys.exit(1)
    
    print(f"✅ 数据加载完成：{len(df)}条 K 线")
    
    # 参数网格
    rsi_buy_levels = [20, 25, 30]
    rsi_sell_levels = [70, 75, 80]
    sl_atr_levels = [1.0, 1.5, 2.0]
    tp_atr_levels = [2.5, 3.0, 3.75, 4.0]
    
    results = []
    total = len(rsi_buy_levels) * len(rsi_sell_levels) * len(sl_atr_levels) * len(tp_atr_levels)
    count = 0
    
    print(f"\n🔬 开始参数搜索 (共 {total} 组)...")
    print("-" * 70)
    
    for rsi_buy in rsi_buy_levels:
        for rsi_sell in rsi_sell_levels:
            for sl_atr in sl_atr_levels:
                for tp_atr in tp_atr_levels:
                    count += 1
                    result = backtest_with_params(df, rsi_buy, rsi_sell, sl_atr, tp_atr)
                    
                    results.append({
                        'rsi_buy': rsi_buy,
                        'rsi_sell': rsi_sell,
                        'sl_atr': sl_atr,
                        'tp_atr': tp_atr,
                        **result
                    })
                    
                    if count % 50 == 0:
                        print(f"  进度：{count}/{total} ({count/total*100:.1f}%)")
    
    # 排序结果
    results.sort(key=lambda x: x['monthly_return'], reverse=True)
    
    print("\n" + "=" * 70)
    print("🏆 TOP 10 最佳参数组合")
    print("=" * 70)
    print(f"{'排名':<4} {'RSI 买':<8} {'RSI 卖':<8} {'止损':<8} {'止盈':<8} {'月收益':<10} {'胜率':<8} {'交易数':<6}")
    print("-" * 70)
    
    top_10_pass = 0
    for i, r in enumerate(results[:10], 1):
        status = "✅" if r['monthly_return'] > 5 else "⚠️"
        if r['monthly_return'] > 5:
            top_10_pass += 1
        print(f"{i:<4} {r['rsi_buy']:<8} {r['rsi_sell']:<8} {r['sl_atr']:<8} {r['tp_atr']:<8} "
              f"{r['monthly_return']:>6.2f}%    {r['win_rate']:>5.1f}%    {r['total_trades']:>4}")
    
    print("=" * 70)
    
    # 统计达标比例
    pass_count = sum(1 for r in results if r['monthly_return'] > 5)
    print(f"\n📊 统计：{pass_count}/{len(results)} 组参数达标 (>5%/月)，占比 {pass_count/len(results)*100:.1f}%")
    
    if top_10_pass > 0:
        print(f"🎉 TOP10 中有 {top_10_pass} 组参数达标!")
        best = results[0]
        print(f"\n💡 推荐参数:")
        print(f"   RSI 买入阈值：{best['rsi_buy']}")
        print(f"   RSI 卖出阈值：{best['rsi_sell']}")
        print(f"   止损：{best['sl_atr']}x ATR")
        print(f"   止盈：{best['tp_atr']}x ATR")
        print(f"   预期月收益：{best['monthly_return']:.2f}%")
    else:
        print("\n⚠️ 无参数组合达标，需要调整策略逻辑")
    
    print("=" * 70)
