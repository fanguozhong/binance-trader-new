#!/usr/bin/env python3
"""
V6 趋势跟踪策略 - DOGEUSDT 长期验证 (2-3 年)
"""
import sys
sys.path.insert(0, '/root/.openclaw/workspace/binance-trader-new')

from scripts.download_history import download_kline_data
from scripts.backtest_v6_trend import backtest_v6

print("=" * 70)
print("V6 趋势跟踪策略 - DOGEUSDT 长期验证")
print("=" * 70)

# 测试不同周期
periods = [
    (365, "1 年"),
    (730, "2 年"),
    (1095, "3 年")
]

results = []

for days, label in periods:
    print(f"\n📊 测试周期：{label}...")
    df = download_kline_data(symbol='DOGEUSDT', interval='1h', days=days)
    if df is not None and len(df) > 0:
        result = backtest_v6(df)
        results.append({
            'period': days,
            'label': label,
            'result': result
        })
        
        status = "✅ 达标" if result['monthly_return'] > 5 else "⚠️ 未达标"
        print(f"   {status}: 月收益 {result['monthly_return']:.2f}%, 胜率 {result['win_rate']:.1f}%, 交易 {result['total_trades']} 次")
    else:
        print(f"   ❌ 数据获取失败")

print("\n" + "=" * 70)
print("📈 汇总对比")
print("=" * 70)
print(f"{'周期':<15} {'月收益':<12} {'胜率':<10} {'交易数':<8} {'最大回撤':<10} {'状态':<10}")
print("-" * 70)

all_pass = True
for r in results:
    res = r['result']
    status = "✅ 达标" if res['monthly_return'] > 5 else "⚠️ 未达标"
    if res['monthly_return'] <= 5:
        all_pass = False
    print(f"{r['label']:<15} {res['monthly_return']:>6.2f}%     {res['win_rate']:>5.1f}%     {res['total_trades']:>6}     {res['max_drawdown']:>6.2f}%     {status:<10}")

print("=" * 70)
if all_pass:
    print("🎉 所有周期均达标！策略长期稳定性验证通过！")
    print("\n💡 结论：V6 策略在 DOGEUSDT 上具有长期一致性，可进入实盘准备阶段")
else:
    print("⚠️ 部分周期未达标，需要进一步分析")
    print("   - 短期 (1 年) 达标但长期未达标 → 可能是运气")
    print("   - 长期达标但短期未达标 → 最近市场不适应")
print("=" * 70)
