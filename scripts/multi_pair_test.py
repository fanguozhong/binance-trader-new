#!/usr/bin/env python3
"""
V5 策略多交易对回测
"""
import sys
sys.path.insert(0, '/root/.openclaw/workspace/binance-trader-new')

from scripts.download_history import download_kline_data
from scripts.backtest_v5_optimized import backtest_v5

pairs = ['BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'BNBUSDT', 'DOGEUSDT']
results = []

print("=" * 60)
print("V5 策略多交易对回测 (90 天)")
print("=" * 60)

for pair in pairs:
    print(f"\n📊 测试 {pair}...")
    df = download_kline_data(symbol=pair, interval='1h', days=90)
    if df is not None and len(df) > 0:
        result = backtest_v5(df)
        results.append((pair, result))
        status = "✅ 达标" if result['monthly_return'] > 5 else "⚠️ 未达标"
        print(f"   {status}: 月收益 {result['monthly_return']:.2f}%, 胜率 {result['win_rate']:.1f}%")
    else:
        print(f"   ❌ 数据获取失败")

print("\n" + "=" * 60)
print("📈 汇总结果")
print("=" * 60)
达标 = []
未达标 = []
for pair, result in results:
    line = f"{pair}: {result['monthly_return']:.2f}%/月, 胜率 {result['win_rate']:.1f}%, 交易 {result['total_trades']} 次"
    if result['monthly_return'] > 5:
        达标.append(line)
        print(f"✅ {line}")
    else:
        未达标.append(line)
        print(f"⚠️  {line}")

print("\n" + "=" * 60)
if 达标:
    print(f"🎯 达标交易对：{len(达标)} 个")
    for line in 达标:
        print(f"   {line}")
else:
    print("❌ 无交易对达标 (>5%/月)")
    if 未达标:
        best = max(未达标, key=lambda x: float(x.split(':')[1].split('%')[0]))
        print(f"   最佳表现：{best}")
print("=" * 60)
