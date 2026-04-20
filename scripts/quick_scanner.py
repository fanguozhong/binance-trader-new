#!/usr/bin/env python3
"""
极速现货扫描器 - 只分析Top Gainers
"""

import requests
import pandas as pd
import numpy as np
from datetime import datetime

BINANCE_URL = "https://api.binance.com/api/v3"

def main():
    print("🚀 快速现货扫描器")
    
    # 1. 获取24h涨跌幅Top
    resp = requests.get(f"{BINANCE_URL}/ticker/24hr", timeout=10)
    tickers = [t for t in resp.json() if t['symbol'].endswith('USDT')]
    
    # 排序获取涨幅最大的
    gainers = sorted(tickers, key=lambda x: float(x.get('priceChangePercent', 0)), reverse=True)
    top_gainers = [t for t in gainers if float(t.get('priceChangePercent', 0)) >= 5][:20]  # 只分析Top20
    
    print(f"📊 分析 {len(top_gainers)} 个高涨幅币种")
    
    opportunities = []
    for ticker in top_gainers:
        symbol = ticker['symbol']
        change = float(ticker.get('priceChangePercent', 0))
        volume = float(ticker.get('quoteVolume', 0))
        
        if change < 5 or volume < 500000:
            continue
        
        # 获取K线
        try:
            resp = requests.get(f"{BINANCE_URL}/klines", 
                              params={'symbol': symbol, 'interval': '1h', 'limit': '50'},
                              timeout=5)
            data = resp.json()
            if not data or len(data) < 30:
                continue
            
            df = pd.DataFrame(data, columns=['open_time', 'open', 'high', 'low', 'close', 'volume'] + ['_']*6)
            for col in ['open', 'high', 'low', 'close', 'volume']:
                df[col] = pd.to_numeric(df[col])
        except:
            continue
        
        # 技术指标
        ma20 = df['close'].rolling(20).mean().iloc[-1]
        rsi = 100 - 100 / (1 + df['close'].diff().where(df['close'].diff() > 0, 0).rolling(14).mean() / 
                  (-df['close'].diff().where(df['close'].diff() < 0, 0)).rolling(14).mean()).iloc[-1]
        
        ema12 = df['close'].ewm(span=12).mean().iloc[-1]
        ema26 = df['close'].ewm(span=26).mean().iloc[-1]
        macd = ema12 - ema26
        
        close = df['close'].iloc[-1]
        vol_ratio = df['volume'].iloc[-1] / df['volume'].rolling(20).mean().iloc[-1]
        
        # 评分
        score = 0
        reasons = []
        
        if change >= 20: score += 3; reasons.append(f"+{change:.0f}%")
        elif change >= 10: score += 2; reasons.append(f"+{change:.0f}%")
        else: score += 1; reasons.append(f"+{change:.0f}%")
        
        if close > ma20: score += 2; reasons.append("MA多头")
        
        if rsi < 40: score += 2; reasons.append(f"RSI低({rsi:.0f})")
        elif rsi > 70: score -= 1; reasons.append(f"RSI高({rsi:.0f})")
        
        if macd > 0: score += 2; reasons.append("MACD正")
        else: score -= 1
        
        if vol_ratio > 2: score += 1; reasons.append(f"量升{vol_ratio:.0f}x")
        
        if score >= 4:
            rec = "⭐⭐⭐⭐⭐" if score >= 7 else "⭐⭐⭐⭐" if score >= 5 else "⭐⭐⭐"
            opportunities.append({
                'symbol': symbol,
                'change': change,
                'score': score,
                'reasons': reasons,
                'recommendation': rec
            })
            print(f"✅ {symbol}: {score}分")
    
    opportunities.sort(key=lambda x: x['score'], reverse=True)
    
    print(f"\n🏆 发现 {len(opportunities)} 个机会:")
    for i, opp in enumerate(opportunities[:5], 1):
        print(f"  {i}. {opp['symbol']} {opp['recommendation']} +{opp['change']:.1f}% ({opp['score']}分)")
    
    # 生成并保存报告
    if opportunities:
        top = opportunities[0]
        report = f"""📊 **快速现货扫描**

⏰ {datetime.now().strftime('%H:%M')}

🏆 Top机会:

"""
        for i, opp in enumerate(opportunities[:5], 1):
            report += f"{i}. **{opp['symbol']}** {opp['recommendation']}\n"
            report += f"   📈 +{opp['change']:.1f}% | 💰 {opp['score']}分\n"
            report += f"   {', '.join(opp['reasons'][:2])}\n\n"
        
        report += "---\n🤖 极速扫描"
        
        with open('/root/.openclaw/workspace/binance-trader-new/logs/high_score_notification.txt', 'w') as f:
            f.write(report)
        
        print(f"\n📤 通知已保存: {top['symbol']} {top['score']}分")
        
    return opportunities

if __name__ == "__main__":
    main()
