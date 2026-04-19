# 🚀 Binance Trader 预启动检查清单

**创建时间**: 2026-03-18 21:45 UTC  
**目的**: 确保测试网启动前所有配置正确无误

---

## 📋 启动前检查 (Pre-Launch)

### 1️⃣ API 配置验证

- [ ] **Binance 测试网 API Key**
  - [ ] 已注册 https://testnet.binancefuture.com
  - [ ] API Key 已复制到 `.env.testnet.active`
  - [ ] API Secret 已正确配置
  - [ ]  permissions: 读取 + 交易 (不需要提现权限)

- [ ] **API 连接测试**
  ```bash
  cd /root/.openclaw/workspace/binance-trader-new
  python3 scripts/test_testnet.py
  ```
  - [ ] 服务器时间同步 ✅
  - [ ] 账户信息查询成功 ✅
  - [ ] K 线数据获取正常 ✅

### 2️⃣ 风控参数确认

- [ ] **每日亏损限制**: `DAILY_LOSS_LIMIT=0.05` (5%)
- [ ] **最大仓位**: `MAX_POSITION_SIZE=0.3` (30%)
- [ ] **单笔风险**: `MAX_RISK_PER_TRADE=0.02` (2%)
- [ ] **杠杆倍数**: `LEVERAGE=5`

> ⚠️ **提醒**: 测试网使用模拟资金，但参数应与实盘一致

### 3️⃣ 交易对选择

- [ ] **主要交易对**: BTCUSDT (推荐初次测试)
- [ ] **备选交易对**: ETHUSDT, DOGEUSDT
- [ ] **确认**: 已了解所选交易对的波动特性

### 4️⃣ 监控系统准备

- [ ] **日志目录**: `logs/` 可写
- [ ] **数据目录**: `data/` 可写
- [ ] **回测目录**: `backtest/` 可写

### 5️⃣ 通知配置 (可选)

- [ ] **飞书 Webhook**: 已配置 (可选)
- [ ] **测试通知**: 发送测试消息验证

---

## 🧪 启动流程 (Launch Sequence)

### Step 1: 激活测试网配置

```bash
cd /root/.openclaw/workspace/binance-trader-new

# 备份当前配置
cp .env .env.backup

# 激活测试网配置
cp .env.testnet.active .env
```

### Step 2: 验证配置

```bash
# 检查环境变量加载
python3 -c "from config.config import CONFIG; print(CONFIG.to_dict())"

# 验证输出包含:
# - test_mode: true
# - API key 非空
# - BINANCE_TESTNET: true
```

### Step 3: 运行连接测试

```bash
python3 scripts/test_testnet.py
```

**期望输出**:
```
✅ 测试网连接成功
✅ 账户余额查询正常
✅ 市场数据获取正常
```

### Step 4: 启动交易系统

```bash
# 方式 1: 使用启动脚本
./scripts/run_trader.sh

# 方式 2: 直接运行
python3 main.py
```

### Step 5: 监控运行状态

```bash
# 查看最新日志
tail -f logs/trading_*.log

# 检查活跃进程
ps aux | grep python3 | grep trader
```

---

## 📊 运行中监控 (During Operation)

### 每小时检查

- [ ] 日志无 ERROR 级别错误
- [ ] 正常获取 K 线数据
- [ ] 无频繁报错或重连
- [ ] 账户余额变化符合预期

### 每日检查

- [ ] 交易记录审核
- [ ] 收益率 vs 回测对比
- [ ] 风险评估 (回撤是否在范围内)
- [ ] 系统资源使用正常

---

## 🛑 紧急停止程序

如遇到异常情况，立即执行:

```bash
# 1. 停止交易进程
pkill -f "python3 main.py"

# 2. 或停止所有 Python 交易进程
ps aux | grep "binance-trader" | grep -v grep | awk '{print $2}' | xargs kill

# 3. 验证已停止
ps aux | grep trader
```

---

## ✅ 成功标准

测试网运行成功的标志:

- [ ] 连续运行 24 小时无崩溃
- [ ] 至少执行 1 次完整交易循环 (开仓 → 平仓)
- [ ] 日志清晰记录所有操作
- [ ] 风险控制参数有效执行
- [ ] 收益率曲线与回测趋势相近

---

## 📝 测试网运行记录模板

```markdown
### 测试网运行日志

**启动日期**: YYYY-MM-DD HH:MM  
**初始资金**: 10,000 USDT (模拟)

#### Day 1 (YYYY-MM-DD)
- 交易次数: X
- 收益率: X.XX%
- 最大回撤: X.XX%
- 备注: ...

#### Day 2 (YYYY-MM-DD)
...

#### 周总结 (Day 7)
- 总收益率: XX.XX%
- 总交易次数: XX
- 胜率: XX.XX%
- 是否准备进入实盘：是/否
```

---

## 🎯 下一步：实盘准备

测试网验证通过 (14 天稳定运行) 后:

1. [ ] 申请 Binance 实盘 API Key
2. [ ] 更新 `.env` 为实盘配置
3. [ ] 设置更严格的风控参数 (建议降低杠杆)
4. [ ] 小资金测试 (建议 < 100 USDT 起步)
5. [ ] 逐步增加资金

---

**文档版本**: 1.0  
**最后更新**: 2026-03-18 21:45 UTC  
**状态**: 等待 API 配置完成后执行
