#!/usr/bin/env python3
"""
V6 策略 - 最近 30 天验证 (测试网前最后验证)
"""
import sys
sys.path.insert(0, '/root/.openclaw/workspace/binance-trader-new')

from scripts.download_history import download_kline_data
from scripts.backtest_v6_trend import backtest_v6

print("=" * 70)
print("V6 趋势跟踪策略 - 最近 30 天验证 (测试网前最后检查)")
print("=" * 70)

# 下载最近 30 天数据
print("\n📥 下载 DOGEUSDT 最近 30 天数据...")
df = download_kline_data(symbol='DOGEUSDT', interval='1h', days=30)

if df is not None and len(df) > 0:
    print(f"✅ 数据加载完成：{len(df)}条 K 线")
    result = backtest_v6(df)
    
    print("\n" + "=" * 70)
    print("📊 验证结论")
    print("=" * 70)
    
    monthly = result['monthly_return']
    if monthly > 5:
        print(f"✅ 优秀：月收益 {monthly:.2f}% > 5%，可以进入测试网")
    elif monthly > 2:
        print(f"✅ 良好：月收益 {monthly:.2f}%，可以进入测试网 (预期保守)")
    elif monthly > 0:
        print(f"⚠️ 一般：月收益 {monthly:.2f}%，建议观察，降低仓位")
    else:
        print(f"❌ 亏损：月收益 {monthly:.2f}%，暂不上实盘，需要调整策略")
    
    print("=" * 70)
else:
    print("❌ 数据下载失败")
