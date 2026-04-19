#!/usr/bin/env python3
"""
DOGEUSDT 长期回测验证 - 180 天/1 年
"""
import sys
sys.path.insert(0, '/root/.openclaw/workspace/binance-trader-new')

from scripts.download_history import download_kline_data
from scripts.backtest_v5_optimized import backtest_v5

print("=" * 60)
print("DOGEUSDT 长期回测验证 (V5 策略)")
print("=" * 60)

# 测试不同周期
periods = [
    (90, "90 天 (3 个月)"),
    (180, "180 天 (6 个月)"),
    (365, "365 天 (1 年)")
]

results = []

for days, label in periods:
    print(f"\n📊 测试周期：{label}...")
    df = download_kline_data(symbol='DOGEUSDT', interval='1h', days=days)
    if df is not None and len(df) > 0:
        result = backtest_v5(df)
        results.append({
            'period': days,
            'label': label,
            'result': result
        })
        
        status = "✅ 达标" if result['monthly_return'] > 5 else "⚠️ 未达标"
        print(f"   {status}: 月收益 {result['monthly_return']:.2f}%, 胜率 {result['win_rate']:.1f}%, 交易 {result['total_trades']} 次")
    else:
        print(f"   ❌ 数据获取失败")

print("\n" + "=" * 60)
print("📈 汇总对比")
print("=" * 60)
print(f"{'周期':<15} {'月收益':<12} {'胜率':<10} {'交易数':<8} {'状态':<10}")
print("-" * 60)

all_pass = True
for r in results:
    res = r['result']
    status = "✅ 达标" if res['monthly_return'] > 5 else "⚠️ 未达标"
    if res['monthly_return'] <= 5:
        all_pass = False
    print(f"{r['label']:<15} {res['monthly_return']:>6.2f}%     {res['win_rate']:>5.1f}%     {res['total_trades']:>6}     {status:<10}")

print("=" * 60)
if all_pass:
    print("🎉 所有周期均达标！策略稳定性验证通过！")
else:
    print("⚠️ 部分周期未达标，需要进一步优化参数")
print("=" * 60)
