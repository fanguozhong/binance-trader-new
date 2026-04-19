# 策略优化方案 - 2026-03-18

## 当前问题分析

### 回测性能下降
- **3 月 16 日**: +16.22% 收益率，85.71% 胜率
- **3 月 17 日**: +15.91% 收益率，85.71% 胜率
- **3 月 18 日**: +10.92% 收益率，71.43% 胜率 ⚠️

### 问题定位

1. **信号过滤不够严格** - 当前策略评分阈值偏低，导致一些低质量信号被执�的
2. **RSI 参数固定** - RSI 超买超卖阈值 (30/70) 在震荡市容易失效
3. **止损止盈固定** - 基于 ATR*2/*4 的固定比例不够灵活
4. **成交量确认不足** - 成交量确认权重太低
5. **多时间框架权重相同** - 1H/4H/1D 信号权重应该动态调整

## 优化方向

### 1. 动态 RSI 阈值
```python
# 根据市场波动性调整 RSI 阈值
volatility = df['atr'].rolling(20).mean() / df['close']
rsi_oversold = 30 - volatility * 10  # 高波动时降低超卖阈值
rsi_overbought = 70 + volatility * 10  # 高波动时提高超买阈值
```

### 2. 强化信号过滤
```python
# 增加额外确认条件
- MACD 柱状图连续 2 根放大
- 价格突破前高/前低确认
- 成交量连续放大 (volume_ratio > 1.5 持续 2 根 K 线)
```

### 3. 动态止损止盈
```python
# 根据市场状态调整
if trend_strength > 0.7:  # 强趋势
    stop_loss = atr * 1.5  # 收紧止损
    take_profit = atr * 6  # 放宽止盈
elif trend_strength < 0.3:  # 震荡市
    stop_loss = atr * 2.5  # 放宽止损
    take_profit = atr * 3  # 收紧止盈
```

### 4. 增加趋势强度过滤
```python
# ADX 趋势强度指标
def calculate_adx(df, period=14):
    +DI, -DI, ADX 计算
    # 只在 ADX > 25 时执行趋势策略
    # ADX < 20 时切换为震荡策略或观望
```

### 5. 优化多时间框架权重
```python
# 动态权重：大周期信号权重更高
weights = {
    '1h': 0.3,
    '4h': 0.4,  # 提高 4H 权重
    '1d': 0.3   # 提高日线权重
}
```

### 6. 增加市场环境判断
```python
# 识别市场状态
market_regime = classify_market(df)
# 'trending_up', 'trending_down', 'ranging', 'volatile'

# 根据市场状态调整策略
if market_regime == 'ranging':
    # 降低仓位，提高信号阈值
    position_size = 0.1
    signal_threshold = 5
elif market_regime == 'trending':
    # 正常仓位
    position_size = 0.2
    signal_threshold = 3
```

## 预期改进

| 指标 | 当前值 | 目标值 |
|------|--------|--------|
| 月收益率 | 10.92% | >15% |
| 胜率 | 71.43% | >80% |
| 最大回撤 | 0.41% | <0.5% |
| 夏普比率 | ~2.5 | >3.0 |

## 实施步骤

1. ✅ 分析当前策略问题
2. ⏳ 实现动态 RSI 阈值
3. ⏳ 增加 ADX 趋势强度过滤
4. ⏳ 优化止损止盈逻辑
5. ⏳ 实现市场环境识别
6. ⏳ 回测验证优化效果
7. ⏳ 参数微调

## 下一步

创建优化版本的策略文件 `src/strategy/strategy_v2.py`，保留原策略作为对比基准。
