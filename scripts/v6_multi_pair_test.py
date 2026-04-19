#!/usr/bin/env python3
"""
V6 趋势跟踪策略 - 多交易对验证
"""
import sys
sys.path.insert(0, '/root/.openclaw/workspace/binance-trader-new')

from scripts.download_history import download_kline_data
from scripts.backtest_v6_trend import backtest_v6

pairs = ['DOGEUSDT', 'BTCUSDT', 'ETHUSDT', 'BNBUSDT', 'SOLUSDT']
results = []

print("=" * 70)
print("V6 趋势跟踪策略 - 多交易对验证 (365 天)")
print("=" * 70)

for pair in pairs:
    print(f"\n📊 测试 {pair}...")
    df = download_kline_data(symbol=pair, interval='1h', days=365)
    if df is not None and len(df) > 0:
        result = backtest_v6(df)
        results.append((pair, result))
        status = "✅ 达标" if result['monthly_return'] > 5 else "⚠️ 未达标"
        print(f"   {status}: 月收益 {result['monthly_return']:.2f}%, 胜率 {result['win_rate']:.1f}%, 交易 {result['total_trades']} 次")
    else:
        print(f"   ❌ 数据获取失败")

print("\n" + "=" * 70)
print("📈 汇总结果")
print("=" * 70)
print(f"{'交易对':<12} {'月收益':<12} {'胜率':<10} {'交易数':<8} {'最大回撤':<10} {'状态':<10}")
print("-" * 70)

达标 = []
未达标 = []
for pair, result in results:
    status = "✅ 达标" if result['monthly_return'] > 5 else "⚠️ 未达标"
    line = f"{pair:<12} {result['monthly_return']:>6.2f}%     {result['win_rate']:>5.1f}%     {result['total_trades']:>4}     {result['max_drawdown']:>6.2f}%     {status}"
    if result['monthly_return'] > 5:
        达标.append(line)
        print(f"✅ {line}")
    else:
        未达标.append(line)
        print(f"⚠️  {line}")

print("=" * 70)
if 达标:
    print(f"🎉 达标交易对：{len(达标)} 个")
    for line in 达标:
        print(f"   {line}")
    print(f"\n💡 建议：优先在 {', '.join([r.split()[0] for r in 达标])} 上部署策略")
else:
    print("⚠️ 无交易对达标，需要进一步分析")
print("=" * 70)
