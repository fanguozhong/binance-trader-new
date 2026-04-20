#!/usr/bin/env python3
"""
纯趋势跟踪策略 v4 - 严格顺势交易
核心规则:
1. 只在趋势明确时入场（EMA50 方向确认）
2. EMA9/21 金叉死叉作为触发信号
3. ADX > 25 过滤震荡市场
4. ATR 动态止损（4x ATR = 给足市场空间）
5. 移动止盈（不止盈到底，用追踪）
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import requests
import pandas as pd
import numpy as np
from datetime import datetime

BINANCE_URL = "https://fapi.binance.com/fapi/v1"

def get_klines(symbol='BTCUSDT', interval='1h', limit=2000):
    import json as _json
    params = {'symbol': symbol, 'interval': interval, 'limit': limit}
    resp = requests.get(f"{BINANCE_URL}/klines", params=params, timeout=30)
    raw_list = _json.loads(resp.text)
    if not raw_list or not isinstance(raw_list, list):
        raise ValueError(f"Invalid response: {raw_list}")
    cols = ['ot','o','h','l','c','v']
    df = pd.DataFrame(raw_list, columns=cols)
    for c in ['o','h','l','c','v']:
        df[c] = pd.to_numeric(df[c])
    df['ot'] = pd.to_datetime(df['ot'], unit='ms')
    return df.reset_index(drop=True)

def calc(df):
    d = df.copy()
    d['ema9'] = d['c'].ewm(span=9).mean()
    d['ema21'] = d['c'].ewm(span=21).mean()
    d['ema50'] = d['c'].ewm(span=50).mean()
    d['ema200'] = d['c'].ewm(span=200).mean()
    d['macd'] = d['ema9'] - d['ema21']
    d['macd_sig'] = d['macd'].ewm(span=9).mean()
    d['macd_hist'] = d['macd'] - d['macd_sig']
    tr1 = d['h'] - d['l']
    tr2 = np.abs(d['h'] - d['c'].shift())
    tr3 = np.abs(d['l'] - d['c'].shift())
    d['tr'] = np.maximum(np.maximum(tr1, tr2), tr3)
    d['atr'] = d['tr'].rolling(14).mean()
    d['atr_pct'] = d['atr'] / d['c'] * 100
    d['vol_ma'] = d['v'].rolling(20).mean()
    d['vol_ratio'] = d['v'] / d['vol_ma']
    delta = d['c'].diff()
    gain = delta.where(delta > 0, 0).rolling(14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
    rs = gain / loss
    d['rsi'] = 100 - (100 / (1 + rs))
    bb_std = d['c'].rolling(20).std()
    d['bb_mid'] = d['c'].rolling(20).mean()
    d['bb_upper'] = d['bb_mid'] + bb_std * 2
    d['bb_lower'] = d['bb_mid'] - bb_std * 2
    up = d['h'].diff()
    dn = -d['l'].diff()
    plus_dm = np.where((up > dn) & (up > 0), up, 0)
    minus_dm = np.where((dn > up) & (dn > 0), dn, 0)
    plus_di = pd.Series(plus_dm).rolling(14).mean() / d['atr'] * 100
    minus_di = pd.Series(minus_dm).rolling(14).mean() / d['atr'] * 100
    dx = np.abs(plus_di - minus_di) / (plus_di + minus_di + 1e-10) * 100
    d['adx'] = dx.rolling(14).mean()
    d['mom5'] = d['c'] - d['c'].shift(5)
    return d

def run(symbol='BTCUSDT', days=60, leverage=5, fee=0.0004):
    print(f"\n{'='*60}")
    print(f"📊 趋势跟踪v4 | {symbol} | {days}天 | {leverage}x")
    print(f"{'='*60}")
    
    limit = min(days * 24 + 300, 2000)
    df = get_klines(symbol, '1h', limit)
    df = calc(df)
    n = len(df)
    
    c = df['c'].values
    h = df['h'].values
    l = df['l'].values
    ema9 = df['ema9'].values
    ema21 = df['ema21'].values
    ema50 = df['ema50'].values
    atr = df['atr'].values
    adx = df['adx'].values
    rsi = df['rsi'].values
    vol_ratio = df['vol_ratio'].values
    ema9_prev = np.roll(ema9, 1)
    ema21_prev = np.roll(ema21, 1)
    ema9_prev[0] = ema9[0]
    ema21_prev[0] = ema21[0]
    
    print(f"📥 {n}条 {str(df['ot'].iloc[0])[:10]}~{str(df['ot'].iloc[-1])[:10]}")
    
    # === 回测参数（严格执行趋势跟踪）===
    initial = 10000.0
    balance = initial
    pos = 0.0      # 持仓数量
    ep = 0.0       # 入场价
    et = None      # 入场时间
    side = None    # 'LONG' or 'SHORT'
    sl = 0.0       # 止损价
    tp = 0.0       # 止盈价
    ts = 0.0       # 追踪止损价
    
    wins, losses = 0, 0
    trades = []
    peak = initial
    max_dd = 0.0
    monthly = {}
    
    for i in range(55, n - 1):
        t = df['ot'].iloc[i]
        month = t.strftime('%Y-%m')
        
        if pos == 0:
            # ============ 无持仓：检查入场 ============
            
            # 趋势判断：必须 EMA50 确认方向
            trend_ok_long = c[i] > ema50[i]      # 上涨趋势
            trend_ok_short = c[i] < ema50[i]     # 下跌趋势
            
            # 入场信号：EMA9/21 金叉/死叉（当日首次）
            gold_cross = (ema9[i] > ema21[i]) and (ema9_prev[i] <= ema21_prev[i])
            death_cross = (ema9[i] < ema21[i]) and (ema9_prev[i] >= ema21_prev[i])
            
            # ADX 过滤：必须有趋势（> 25）
            adx_ok = adx[i] > 25
            
            # === 做多条件：顺势 + 金叉 + ADX确认 ===
            if gold_cross and trend_ok_long and adx_ok:
                side = 'LONG'
                ep = c[i]
                atr_val = max(atr[i], 1)  # ATR至少1U防止除零
                
                # 宽止损：4x ATR（5x杠杆下约0.5%仓位止损 = 正常）
                sl = ep - 4 * atr_val
                # 止盈：6x ATR
                tp = ep + 6 * atr_val
                # 追踪止损：初始在入场价下方3%
                ts = ep * 0.97
                
                # 仓位计算：每笔风险2%资本
                risk_amt = initial * 0.02  # 2% = $200
                stop_dist = ep - sl
                if stop_dist > 0:
                    pos_size = risk_amt / stop_dist
                    pos = pos_size * leverage
                
                et = t
                print(f"\n🟢 [{t.strftime('%m-%d %H:%M')}] LONG @ ${ep:.2f}")
                print(f"   趋势确认 | ADX={adx[i]:.0f} | ATR={atr_val:.1f}")
                print(f"   SL: ${sl:.2f} (-{abs(ep-sl)/ep*100:.1f}%) TP: ${tp:.2f} (+{abs(tp-ep)/ep*100:.1f}%)")
            
            # === 做空条件：顺势 + 死叉 + ADX确认 ===
            elif death_cross and trend_ok_short and adx_ok:
                side = 'SHORT'
                ep = c[i]
                atr_val = max(atr[i], 1)
                
                sl = ep + 4 * atr_val   # 宽止损
                tp = ep - 6 * atr_val  # 止盈
                ts = ep * 1.03          # 追踪止损
                
                risk_amt = initial * 0.02
                stop_dist = sl - ep
                if stop_dist > 0:
                    pos_size = risk_amt / stop_dist
                    pos = pos_size * leverage
                
                et = t
                print(f"\n🔴 [{t.strftime('%m-%d %H:%M')}] SHORT @ ${ep:.2f}")
                print(f"   趋势确认 | ADX={adx[i]:.0f} | ATR={atr_val:.1f}")
                print(f"   SL: ${sl:.2f} (-{abs(sl-ep)/ep*100:.1f}%) TP: ${tp:.2f} (+{abs(ep-tp)/ep*100:.1f}%)")
        
        else:
            # ============ 有持仓：检查出场 ============
            
            if side == 'LONG':
                # 更新追踪止损（只向上）
                if h[i] > ts:
                    ts = h[i] * 0.97
                
                # 出场判断
                hit_sl = l[i] <= sl
                hit_tp = h[i] >= tp
                hit_ts = c[i] < ts  # 收盘价跌破追踪止损才出
                
                if hit_tp:
                    xp = tp
                    reason = '止盈'
                elif hit_ts and ts > ep * 0.98:  # 至少赚2%才用追踪止损
                    xp = ts
                    reason = '追踪止损'
                elif hit_sl:
                    xp = sl
                    reason = '止损'
                else:
                    xp = None
                    
            else:  # SHORT
                if l[i] < ts:
                    ts = l[i] * 1.03
                
                hit_sl = h[i] >= sl
                hit_tp = l[i] <= tp
                hit_ts = c[i] > ts
                
                if hit_tp:
                    xp = tp
                    reason = '止盈'
                elif hit_ts and ts < ep * 1.02:
                    xp = ts
                    reason = '追踪止损'
                elif hit_sl:
                    xp = sl
                    reason = '止损'
                else:
                    xp = None
            
            if xp:
                if side == 'LONG':
                    pnl = (xp - ep) * pos
                    pnl_pct = (xp / ep - 1) * leverage * 100
                else:
                    pnl = (ep - xp) * pos
                    pnl_pct = (1 - xp / ep) * leverage * 100
                
                pnl -= pos * (ep + xp) * fee
                balance += pnl
                is_win = pnl > 0
                if is_win: wins += 1
                else: losses += 1
                
                emoji = '✅' if is_win else '❌'
                print(f"{emoji} [{t.strftime('%m-%d %H:%M')}] {reason} @ ${xp:.2f} {pnl_pct:+.1f}% ${pnl:+,.0f}")
                
                trades.append({'time': t, 'side': side, 'entry': ep, 'exit': xp,
                              'pnl': pnl, 'pnl_pct': pnl_pct, 'reason': reason})
                
                if balance > peak: peak = balance
                dd = (peak - balance) / peak * 100
                if dd > max_dd: max_dd = dd
                
                if month not in monthly:
                    monthly[month] = {'t': 0, 'w': 0, 'p': 0}
                monthly[month]['t'] += 1
                monthly[month]['w'] += 1 if is_win else 0
                monthly[month]['p'] += pnl
                
                pos = 0
                side = None
    
    # 日终
    if pos > 0:
        last_c = c[-1]
        if side == 'LONG':
            pnl = (last_c - ep) * pos
        else:
            pnl = (ep - last_c) * pos
        pnl -= pos * (ep + last_c) * fee
        balance += pnl
        is_win = pnl > 0
        if is_win: wins += 1
        else: losses += 1
        print(f"\n📕 日终平仓 @ ${last_c:.2f} ${pnl:+,.0f}")
    
    # 统计
    total = len(trades)
    wr = wins / total * 100 if total > 0 else 0
    ret = (balance / initial - 1) * 100
    
    days_span = (df['ot'].iloc[-1] - df['ot'].iloc[55]).days
    months = max(days_span / 30, 1)
    monthly_ret = ((balance / initial) ** (1 / months) - 1) * 100
    
    avg_win = np.mean([t['pnl'] for t in trades if t['pnl'] > 0]) if wins > 0 else 0
    avg_loss = np.mean([abs(t['pnl']) for t in trades if t['pnl'] < 0]) if losses > 0 else 0
    pf = avg_win / avg_loss if avg_loss > 0 else 0
    
    print(f"\n{'='*60}")
    print(f"📊 月度")
    print(f"{'='*60}")
    for m, s in sorted(monthly.items()):
        wr_m = s['w']/s['t']*100 if s['t'] > 0 else 0
        print(f"  {m}: {s['t']}笔({wr_m:.0f}%胜) {s['p']:+,.0f}U")
    
    print(f"\n{'='*60}")
    print(f"📊 总体")
    print(f"{'='*60}")
    print(f"  总交易：{total} | 盈{wins}亏{losses} | 胜率{wr:.1f}%")
    print(f"  总收益：{balance-initial:+,.0f}U ({ret:+.1f}%)")
    print(f"  月均收益：{monthly_ret:+.1f}%")
    print(f"  最大回撤：{max_dd:.1f}%")
    print(f"  盈亏比：{pf:.2f}")
    print(f"  最终资金：${balance:,.0f}")
    print(f"{'='*60}")
    
    score = 0
    if monthly_ret >= 5: score += 1
    if monthly_ret >= 10: score += 1
    if wr >= 40: score += 1
    if wr >= 50: score += 1
    if max_dd < 10: score += 1
    if pf >= 1.5: score += 1
    if total >= 10: score += 1
    print(f"  综合评分：{'⭐'*score} ({score}/7)")
    
    return {
        'trades': total, 'wins': wins, 'losses': losses,
        'win_rate': wr, 'total_return': ret,
        'monthly': monthly_ret, 'max_dd': max_dd,
        'profit_factor': pf, 'final': balance, 'score': score
    }

if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument('--days', type=int, default=60)
    p.add_argument('--symbol', default='BTCUSDT')
    p.add_argument('--leverage', type=int, default=5)
    a = p.parse_args()
    r = run(a.symbol, a.days, a.leverage)
    
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    os.makedirs('backtest', exist_ok=True)
    fn = f'backtest/result_v4_{a.symbol}_{ts}.txt'
    with open(fn, 'w') as f:
        f.write(f"趋势跟踪v4 {a.symbol} ({a.days}天)\n")
        f.write(f"交易数：{r['trades']}\n胜率：{r['win_rate']:.1f}%\n月收益：{r['monthly']:+.1f}%\n最大回撤：{r['max_dd']:.1f}%\n评分：{r['score']}/7\n")
    print(f"\n📄 {fn}")
