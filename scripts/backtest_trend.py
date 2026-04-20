#!/usr/bin/env python3
"""
趋势跟踪双向回测 - 专为BTCUSDT设计
核心逻辑：
1. 趋势跟踪（不是均值回归）
2. 多空都能做
3. 宽止损 + 移动止盈
4. 只在趋势明确时入场
"""

import requests
import pandas as pd
import numpy as np
from datetime import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

BINANCE_URL = "https://fapi.binance.com/fapi/v1"

def get_klines(symbol='BTCUSDT', interval='1h', limit=2000):
    params = {'symbol': symbol, 'interval': interval, 'limit': limit}
    resp = requests.get(f"{BINANCE_URL}/klines", params=params, timeout=30)
    data = resp.json()
    df = pd.DataFrame(data, columns=[
        'open_time','open','high','low','close','volume',
        '_','_','_','_','_','_'
    ])
    for col in ['open','high','low','close','volume']:
        df[col] = df[col].astype(float)
    df['open_time'] = pd.to_datetime(df['open_time'], unit='ms')
    return df

def calc_indicators(df):
    """计算所有需要的指标"""
    d = df.copy()
    
    # EMA (趋势)
    d['ema_9'] = d['close'].ewm(span=9).mean()
    d['ema_21'] = d['close'].ewm(span=21).mean()
    d['ema_50'] = d['close'].ewm(span=50).mean()
    d['ema_200'] = d['close'].ewm(span=200).mean()
    
    # MACD
    d['macd'] = d['ema_9'] - d['ema_21']
    d['macd_sig'] = d['macd'].ewm(span=9).mean()
    d['macd_hist'] = d['macd'] - d['macd_sig']
    
    # RSI
    delta = d['close'].diff()
    gain = delta.where(delta > 0, 0).rolling(14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
    rs = gain / loss
    d['rsi'] = 100 - (100 / (1 + rs))
    
    # ATR
    tr1 = d['high'] - d['low']
    tr2 = np.abs(d['high'] - d['close'].shift())
    tr3 = np.abs(d['low'] - d['close'].shift())
    d['tr'] = np.maximum(tr1, np.maximum(tr2, tr3))
    d['atr'] = d['tr'].rolling(14).mean()
    d['atr_pct'] = d['atr'] / d['close'] * 100
    
    # 布林带
    d['bb_mid'] = d['close'].rolling(20).mean()
    bb_std = d['close'].rolling(20).std()
    d['bb_upper'] = d['bb_mid'] + bb_std * 2
    d['bb_lower'] = d['bb_mid'] - bb_std * 2
    d['bb_width'] = (d['bb_upper'] - d['bb_lower']) / d['bb_mid']
    
    # 成交量
    d['vol_ma'] = d['volume'].rolling(20).mean()
    d['vol_ratio'] = d['volume'] / d['vol_ma']
    
    # 动量
    d['mom_5'] = d['close'] - d['close'].shift(5)
    d['mom_pct'] = d['mom_5'] / d['close'].shift(5) * 100
    
    # 趋势强度 (简化ADX)
    up_move = d['high'] - d['high'].shift(1)
    down_move = d['low'].shift(1) - d['low']
    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0)
    d['plus_di'] = pd.Series(plus_dm).rolling(14).mean() / d['atr'] * 100
    d['minus_di'] = pd.Series(minus_dm).rolling(14).mean() / d['atr'] * 100
    d['dx'] = np.abs(d['plus_di'] - d['minus_di']) / (d['plus_di'] + d['minus_di']) * 100
    d['adx'] = d['dx'].rolling(14).mean()
    
    return d

def get_trend_direction(d):
    """判断趋势方向和强度"""
    latest = d.iloc[-1]
    
    # 多头条件
    ema_bull = latest['ema_9'] > latest['ema_21']
    price_above_ema50 = latest['close'] > latest['ema_50']
    price_above_ema200 = latest['close'] > latest['ema_200']
    macd_bull = latest['macd'] > latest['macd_sig']
    adx_strong = latest['adx'] > 20
    
    # 空头条件
    ema_bear = latest['ema_9'] < latest['ema_21']
    price_below_ema50 = latest['close'] < latest['ema_50']
    price_below_ema200 = latest['close'] < latest['ema_200']
    macd_bear = latest['macd'] < latest['macd_sig']
    
    # 趋势评分
    up_score = sum([ema_bull, price_above_ema50, macd_bull, adx_strong])
    down_score = sum([ema_bear, price_below_ema50, macd_bear, adx_strong])
    
    if up_score >= 3:
        return 'LONG'
    elif down_score >= 3:
        return 'SHORT'
    else:
        return 'NEUTRAL'

def check_entry_long(d, idx):
    """检查是否可以做多"""
    if idx < 50:
        return False, {}
    
    curr = d.iloc[idx]
    prev = d.iloc[idx-1]
    prev2 = d.iloc[idx-2]
    
    reasons = []
    score = 0
    
    # 1. EMA9 上穿 EMA21 (金叉) - 刚发生
    if prev['ema_9'] <= prev['ema_21'] and curr['ema_9'] > curr['ema_21']:
        score += 3
        reasons.append('EMA金叉')
    
    # 2. RSI 从超卖反弹
    if curr['rsi'] < 40 and prev['rsi'] < prev2['rsi']:
        score += 2
        reasons.append(f'RSI超卖({curr["rsi"]:.0f})')
    elif curr['rsi'] < 50 and curr['rsi'] > prev['rsi']:
        score += 1
        reasons.append(f'RSI回升({curr["rsi"]:.0f})')
    
    # 3. MACD 柱状图由负转正
    if curr['macd_hist'] > 0 and prev['macd_hist'] <= 0:
        score += 2
        reasons.append('MACD转正')
    
    # 4. 成交量放大
    if curr['vol_ratio'] > 1.5:
        score += 1
        reasons.append(f'量增({curr["vol_ratio"]:.1f}x)')
    
    # 5. 趋势确认：价格 > EMA50
    if curr['close'] > curr['ema_50']:
        score += 1
        reasons.append('站上EMA50')
    
    # 6. ADX 趋势强度
    if curr['adx'] > 25:
        score += 1
        reasons.append(f'ADX强({curr["adx"]:.0f})')
    
    # 7. 布林下轨支撑
    bb_pos = (curr['close'] - curr['bb_lower']) / (curr['bb_upper'] - curr['bb_lower'])
    if bb_pos < 0.2:
        score += 1
        reasons.append(f'触及布林下轨({bb_pos:.0%})')
    
    enter = score >= 5
    return enter, {'score': score, 'reasons': reasons}

def check_entry_short(d, idx):
    """检查是否可以做空"""
    if idx < 50:
        return False, {}
    
    curr = d.iloc[idx]
    prev = d.iloc[idx-1]
    prev2 = d.iloc[idx-2]
    
    reasons = []
    score = 0
    
    # 1. EMA9 下穿 EMA21 (死叉) - 刚发生
    if prev['ema_9'] >= prev['ema_21'] and curr['ema_9'] < curr['ema_21']:
        score += 3
        reasons.append('EMA死叉')
    
    # 2. RSI 从超买回落
    if curr['rsi'] > 60 and prev['rsi'] > prev2['rsi']:
        score += 2
        reasons.append(f'RSI超买({curr["rsi"]:.0f})')
    elif curr['rsi'] > 50 and curr['rsi'] < prev['rsi']:
        score += 1
        reasons.append(f'RSI回落({curr["rsi"]:.0f})')
    
    # 3. MACD 柱状图由正转负
    if curr['macd_hist'] < 0 and prev['macd_hist'] >= 0:
        score += 2
        reasons.append('MACD转负')
    
    # 4. 成交量放大
    if curr['vol_ratio'] > 1.5:
        score += 1
        reasons.append(f'量增({curr["vol_ratio"]:.1f}x)')
    
    # 5. 趋势确认：价格 < EMA50
    if curr['close'] < curr['ema_50']:
        score += 1
        reasons.append('跌破EMA50')
    
    # 6. ADX 趋势强度
    if curr['adx'] > 25:
        score += 1
        reasons.append(f'ADX强({curr["adx"]:.0f})')
    
    # 7. 布林上轨压力
    bb_pos = (curr['close'] - curr['bb_lower']) / (curr['bb_upper'] - curr['bb_lower'])
    if bb_pos > 0.8:
        score += 1
        reasons.append(f'触及布林上轨({bb_pos:.0%})')
    
    enter = score >= 5
    return enter, {'score': score, 'reasons': reasons}

def run_backtest(symbol='BTCUSDT', days=30, leverage=5, fee=0.0004):
    """趋势跟踪回测"""
    print(f"\n{'='*60}")
    print(f"📊 趋势跟踪双向回测 | {symbol} | {days}天 | {leverage}x杠杆")
    print(f"{'='*60}")
    
    limit = min(days * 24 + 300, 2000)
    df = get_klines(symbol, '1h', limit)
    if df is None or len(df) < 100:
        print("❌ 数据获取失败")
        return
    df = calc_indicators(df)
    
    if len(df) < 100:
        print(f"❌ 数据不足: {len(df)} 条")
        return
    
    print(f"📥 {len(df)} 条 K 线 {df['open_time'].iloc[0].date()} ~ {df['open_time'].iloc[-1].date()}")
    
    # === 回测参数 ===
    initial = 10000.0
    balance = initial
    position = 0.0  # 持仓数量
    entry_price = 0.0
    entry_time = None
    side = None  # 'LONG' or 'SHORT'
    
    # 止损止盈
    stop_loss = 0.0
    take_profit = 0.0
    trailing_stop = 0.0
    
    # 统计
    trades = []
    wins = 0
    losses = 0
    peak = initial
    max_dd = 0.0
    
    # 月度统计
    monthly = {}
    
    print(f"\n{'='*60}")
    print(f"开始回测...")
    print(f"{'='*60}")
    
    for i in range(50, len(df)):
        curr = d = df.iloc[i]
        curr_time = df.iloc[i]['open_time']
        month_key = curr_time.strftime('%Y-%m')
        
        if position == 0:
            # === 无持仓：检查入场 ===
            
            # 检查做多
            enter_long, long_info = check_entry_long(df, i)
            if enter_long:
                side = 'LONG'
                entry_price = curr['close']
                
                # 止损：3x ATR (宽止损，让利润跑)
                stop_loss = entry_price * (1 - 0.03)  # 3% 固定止损
                # 止盈：6% (1:2 盈亏比)
                take_profit = entry_price * (1 + 0.06)
                # 追踪止损起点（初始在入场价下方3%，价格没涨过入场价不会触发）
                trailing_stop = entry_price * 0.97
                
                position = (balance * 0.2 / entry_price) * leverage  # 20%仓位
                
                print(f"\n🟢 [{curr_time.strftime('%m-%d %H:%M')}] LONG @ ${entry_price:.2f}")
                print(f"   SL: ${stop_loss:.2f} ({0.03*100:.1f}%) | TP: ${take_profit:.2f} ({0.06*100:.1f}%)")
                print(f"   评分{long_info['score']}: {', '.join(long_info['reasons'][:3])}")
            
            # 检查做空
            else:
                enter_short, short_info = check_entry_short(df, i)
                if enter_short:
                    side = 'SHORT'
                    entry_price = curr['close']
                    
                    stop_loss = entry_price * (1 + 0.03)  # 3% 固定止损
                    take_profit = entry_price * (1 - 0.06)  # 6% 止盈
                    trailing_stop = entry_price * 1.03
                    
                    position = (balance * 0.2 / entry_price) * leverage
                    
                    print(f"\n🔴 [{curr_time.strftime('%m-%d %H:%M')}] SHORT @ ${entry_price:.2f}")
                    print(f"   SL: ${stop_loss:.2f} ({0.03*100:.1f}%) | TP: ${take_profit:.2f} ({0.06*100:.1f}%)")
                    print(f"   评分{short_info['score']}: {', '.join(short_info['reasons'][:3])}")
        
        else:
            # === 有持仓：检查出场 ===
            
            # 更新追踪止损 (只向上移动)
            if side == 'LONG':
                # 做多：追踪止损跟踪价格高点，只向上移动
                if curr['high'] > trailing_stop:
                    trailing_stop = curr['high'] * 0.97  # 高点下方3%作为追踪止损
                
                # 检查出场
                hit_sl = curr['low'] <= stop_loss
                hit_tp = curr['high'] >= take_profit
                hit_ts = curr['close'] < trailing_stop
                
                if hit_tp:
                    exit_price = take_profit
                    exit_reason = '止盈'
                elif hit_ts:
                    exit_price = trailing_stop
                    exit_reason = '追踪止损'
                elif hit_sl:
                    exit_price = stop_loss
                    exit_reason = '止损'
                else:
                    exit_price = None
                    
            else:  # SHORT
                # 做空：追踪止损跟踪价格低点，只向下移动
                if curr['low'] < trailing_stop:
                    trailing_stop = min(curr['low'] * 1.03, trailing_stop)  # 做空时追踪止损只向下移
                
                hit_sl = curr['high'] >= stop_loss
                hit_tp = curr['low'] <= take_profit
                hit_ts = curr['close'] > trailing_stop
                
                if hit_tp:
                    exit_price = take_profit
                    exit_reason = '止盈'
                elif hit_ts:
                    exit_price = trailing_stop
                    exit_reason = '追踪止损'
                elif hit_sl:
                    exit_price = stop_loss
                    exit_reason = '止损'
                else:
                    exit_price = None
            
            if exit_price:
                # 计算PnL
                if side == 'LONG':
                    pnl = (exit_price - entry_price) * position
                    pnl_pct = (exit_price / entry_price - 1) * leverage * 100
                else:
                    pnl = (entry_price - exit_price) * position
                    pnl_pct = (1 - exit_price / entry_price) * leverage * 100
                
                # 扣手续费
                pnl -= position * entry_price * fee  # 开仓
                pnl -= position * exit_price * fee    # 平仓
                balance += pnl
                
                is_win = pnl > 0
                if is_win:
                    wins += 1
                else:
                    losses += 1
                
                trades.append({
                    'time': curr_time, 'side': side,
                    'entry': entry_price, 'exit': exit_price,
                    'pnl': pnl, 'pnl_pct': pnl_pct,
                    'reason': exit_reason
                })
                
                emoji = '✅' if is_win else '❌'
                print(f"{emoji} [{curr_time.strftime('%m-%d %H:%M')}] {exit_reason} @ ${exit_price:.2f} {pnl_pct:+.1f}% ${pnl:+,.2f}")
                
                # 回撤
                if balance > peak:
                    peak = balance
                dd = (peak - balance) / peak * 100
                if dd > max_dd:
                    max_dd = dd
                
                # 月度统计
                if month_key not in monthly:
                    monthly[month_key] = {'trades': 0, 'wins': 0, 'pnl': 0}
                monthly[month_key]['trades'] += 1
                monthly[month_key]['wins'] += 1 if is_win else 0
                monthly[month_key]['pnl'] += pnl
                
                position = 0
                side = None
    
    # === 日终强平 ===
    if position > 0:
        last = df.iloc[-1]
        if side == 'LONG':
            pnl = (last['close'] - entry_price) * position
            pnl -= position * (entry_price + last['close']) * fee
        else:
            pnl = (entry_price - last['close']) * position
            pnl -= position * (entry_price + last['close']) * fee
        balance += pnl
        is_win = pnl > 0
        if is_win: wins += 1
        else: losses += 1
        print(f"\n📕 [{last['open_time'].strftime('%m-%d %H:%M')}] 日终平仓 @ ${last['close']:.2f} ${pnl:+,.2f}")
    
    # === 统计 ===
    total = len(trades)
    win_rate = wins / total * 100 if total > 0 else 0
    total_return = (balance / initial - 1) * 100
    total_pnl = balance - initial
    
    period_days = (df['open_time'].iloc[-1] - df['open_time'].iloc[0]).days
    months = max(period_days / 30, 1)
    monthly_return = ((balance / initial) ** (1 / months) - 1) * 100
    
    avg_win = sum(t['pnl'] for t in trades if t['pnl'] > 0) / max(wins, 1)
    avg_loss = sum(abs(t['pnl']) for t in trades if t['pnl'] < 0) / max(losses, 1)
    profit_factor = avg_win / avg_loss if avg_loss > 0 else 0
    
    # 月度分解
    print(f"\n{'='*60}")
    print(f"📊 月度表现")
    print(f"{'='*60}")
    for m, s in sorted(monthly.items()):
        wr = s['wins'] / s['trades'] * 100 if s['trades'] > 0 else 0
        print(f"  {m}: {s['trades']}笔({wr:.0f}%胜率) {s['pnl']:+,.0f}U")
    
    print(f"\n{'='*60}")
    print(f"📊 总体统计")
    print(f"{'='*60}")
    print(f"  总交易次数：{total}")
    print(f"  盈利/亏损：{wins}/{losses}")
    print(f"  胜率：{win_rate:.1f}%")
    print(f"  总收益：{total_pnl:+,.2f} USDT ({total_return:+.2f}%)")
    print(f"  月均收益：{monthly_return:+.2f}%")
    print(f"  最大回撤：{max_dd:.2f}%")
    print(f"  盈亏比：{profit_factor:.2f}")
    print(f"  最终资金：${balance:,.2f}")
    print(f"{'='*60}")
    
    # 综合评分
    score = 0
    if monthly_return >= 5: score += 1
    if monthly_return >= 10: score += 1
    if win_rate >= 40: score += 1
    if win_rate >= 50: score += 1
    if max_dd < 10: score += 1
    if max_dd < 5: score += 1
    if profit_factor >= 1.5: score += 1
    print(f"  综合评分：{'⭐' * score} ({score}/7)")
    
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
    fn = f'backtest/result_trend_{args.symbol}_{ts}.txt'
    with open(fn, 'w') as f:
        f.write(f"趋势跟踪双向回测 {args.symbol} ({args.days}天)\n")
        f.write(f"交易数：{result['trades']}\n")
        f.write(f"胜率：{result['win_rate']:.1f}%\n")
        f.write(f"月收益：{result['monthly']:+.2f}%\n")
        f.write(f"最大回撤：{result['max_dd']:.2f}%\n")
        f.write(f"评分：{result['score']}/7\n")
    print(f"\n📄 已保存：{fn}")
