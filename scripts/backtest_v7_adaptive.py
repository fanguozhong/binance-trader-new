#!/usr/bin/env python3
"""
策略 V7 - 自适应趋势跟踪
根据波动性动态调整参数
"""
import sys
import os
import pandas as pd
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def backtest_v7(df, symbol="DOGEUSDT", initial_balance=10000, fee=0.0004):
    """
    自适应策略:
    - 根据 ATR% 动态调整止损
    - 根据 ADX 动态调整仓位
    - 高波动币种使用更宽松参数
    """
    df = df.copy()
    
    # 计算指标
    df['ema12'] = df['close'].ewm(span=12).mean()
    df['ema26'] = df['close'].ewm(span=26).mean()
    df['ema50'] = df['close'].ewm(span=50).mean()
    df['ema200'] = df['close'].rolling(window=200).mean()
    
    # ATR
    df['tr'] = np.maximum(
        df['high'] - df['low'],
        np.maximum(abs(df['high'] - df['close'].shift()), abs(df['low'] - df['close'].shift()))
    )
    df['atr'] = df['tr'].rolling(14).mean()
    df['atr_pct'] = df['atr'] / df['close']  # ATR 百分比 (波动性指标)
    
    # ADX
    df['plus_dm'] = np.where((df['high'] - df['high'].shift()) > (df['low'].shift() - df['low']),
                              np.maximum(df['high'] - df['high'].shift(), 0), 0)
    df['minus_dm'] = np.where((df['low'].shift() - df['low']) > (df['high'] - df['high'].shift()),
                               np.maximum(df['low'].shift() - df['low'], 0), 0)
    df['+di'] = 100 * (df['plus_dm'].rolling(14).mean() / df['atr'])
    df['-di'] = 100 * (df['minus_dm'].rolling(14).mean() / df['atr'])
    df['dx'] = 100 * abs(df['+di'] - df['-di']) / (df['+di'] + df['-di'])
    df['adx'] = df['dx'].rolling(14).mean()
    
    # 金叉死叉
    df['golden_cross'] = (df['ema12'] > df['ema26']) & (df['ema12'].shift(1) <= df['ema26'].shift(1))
    df['death_cross'] = (df['ema12'] < df['ema26']) & (df['ema12'].shift(1) >= df['ema26'].shift(1))
    
    # 动态参数
    avg_atr_pct = df['atr_pct'].dropna().mean()
    adx_threshold = 20 if avg_atr_pct > 0.03 else 25  # 高波动降低 ADX 门槛
    sl_multiplier = 2.5 if avg_atr_pct > 0.03 else 2.0  # 高波动放宽止损
    
    balance = initial_balance
    position = None
    trades = 0
    wins = 0
    total_pnl = 0
    max_drawdown = 0
    peak = balance
    
    print(f"\n{'='*60}")
    print(f"策略 V7 - 自适应趋势跟踪 ({symbol})")
    print(f"{'='*60}")
    print(f"   数据：{len(df)}条")
    print(f"   波动性 (ATR%): {avg_atr_pct*100:.2f}%")
    print(f"   ADX 门槛：{adx_threshold} (动态)")
    print(f"   止损倍数：{sl_multiplier}x ATR")
    
    for i in range(200, len(df)):
        curr = df.iloc[i]
        if pd.isna(curr['ema12']) or pd.isna(curr['adx']):
            continue
        
        if position is None:
            # 买入条件
            if curr['golden_cross'] and curr['adx'] > adx_threshold and curr['close'] > curr['ema200']:
                entry = curr['close']
                sl = entry - sl_multiplier * curr['atr']
                position = {'entry': entry, 'sl': sl, 'atr': curr['atr'], 'bar': i}
        else:
            # 检查止损
            if curr['close'] <= position['sl']:
                pnl = -(sl_multiplier * curr['atr'] / position['entry']) * balance
                balance += pnl
                total_pnl += pnl
                trades += 1
                if pnl > 0: wins += 1
                position = None
            
            # 检查死叉
            elif curr['death_cross']:
                pnl = (curr['close'] - position['entry']) / position['entry'] * balance
                balance += pnl
                total_pnl += pnl
                trades += 1
                if pnl > 0: wins += 1
                position = None
            
            # 追踪回撤
            if balance > peak: peak = balance
            dd = (peak - balance) / peak
            if dd > max_drawdown: max_drawdown = dd
    
    total_return = (total_pnl / initial_balance) * 100
    monthly_return = (1 + total_pnl/initial_balance) ** (12/12) - 1  # 1 年数据
    win_rate = (wins/trades*100) if trades > 0 else 0
    
    print(f"\n{'='*60}")
    print(f"📊 V7 结果 ({symbol})")
    print(f"{'='*60}")
    print(f"   初始资金：${initial_balance:.2f}")
    print(f"   最终资金：${balance:.2f}")
    print(f"   总收益率：{total_return:.2f}%")
    print(f"   月均收益：{monthly_return*100:.2f}%")
    print(f"   交易次数：{trades}")
    print(f"   胜率：{win_rate:.1f}% ({wins}/{trades})")
    print(f"   最大回撤：{max_drawdown*100:.2f}%")
    print(f"   {'✅ 达标' if monthly_return > 0.05 else '⚠️ 未达标'}: 月收益 {monthly_return*100:.2f}%")
    
    return {
        'symbol': symbol,
        'monthly_return': monthly_return * 100,
        'win_rate': win_rate,
        'trades': trades,
        'max_drawdown': max_drawdown * 100,
        'status': '✅' if monthly_return > 0.05 else '⚠️'
    }


def load_data(symbol):
    """加载或下载数据"""
    data_dir = '/root/.openclaw/workspace/binance-trader-new/data'
    os.makedirs(data_dir, exist_ok=True)
    file_path = os.path.join(data_dir, f'{symbol}.csv')
    
    if os.path.exists(file_path):
        df = pd.read_csv(file_path)
    else:
        from src.data.market_data import MarketData
        md = MarketData()
        df = md.fetch_kline(symbol, '1h', limit=5000)
        df.to_csv(file_path, index=False)
    
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    return df


if __name__ == '__main__':
    symbols = ['DOGEUSDT', 'BTCUSDT', 'ETHUSDT', 'BNBUSDT', 'SOLUSDT']
    results = []
    
    for symbol in symbols:
        try:
            df = load_data(symbol)
            result = backtest_v7(df, symbol)
            results.append(result)
        except Exception as e:
            print(f"❌ {symbol} 失败：{e}")
            results.append({'symbol': symbol, 'status': '❌', 'monthly_return': 0})
    
    # 汇总
    print(f"\n{'='*70}")
    print("📈 V7 汇总结果")
    print(f"{'='*70}")
    print(f"{'交易对':<12} {'月收益':<12} {'胜率':<10} {'交易数':<10} {'回撤':<10} {'状态'}")
    print("-"*70)
    for r in results:
        status = r.get('status', '❌')
        ret = r.get('monthly_return', 0)
        wr = r.get('win_rate', 0)
        tr = r.get('trades', 0)
        md = r.get('max_drawdown', 0)
        mark = '✅ 达标' if ret > 5 else '⚠️ 未达标' if status != '❌' else '❌ 失败'
        print(f"{r['symbol']:<12} {ret:>8.2f}%    {wr:>6.1f}%    {tr:>6}    {md:>6.2f}%    {mark}")
    
    success_count = sum(1 for r in results if r.get('monthly_return', 0) > 5)
    print(f"\n🎯 达标交易对：{success_count}/{len(symbols)}")
