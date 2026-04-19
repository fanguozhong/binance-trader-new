# Binance Trader - 加密货币自动交易系统

一个基于Python的加密货币自动交易系统，支持Binance期货合约交易。

## 项目特点

- **多时间框架分析**：支持1小时、4小时、日线等多个时间框架
- **技术指标丰富**：包含MACD、RSI、布林带、ATR等常用指标
- **风险管理**：内置每日亏损限制、最大仓位控制
- **情绪分析**：集成社交媒体情绪分析
- **Webhook通知**：交易各环节实时通知
- **市商模式**：支持Maker/Taker订单类型

## 项目结构

```
binance-trader/
├── config/           # 配置文件
├── src/              # 源代码
│   ├── data/         # 数据采集
│   ├── strategy/     # 交易策略
│   ├── risk/         # 风控模块
│   └── trader.py     # 交易执行
├── tests/            # 测试代码
├── scripts/          # 脚本
├── logs/             # 日志文件
└── data/             # 数据存储
```

## 安装依赖

```bash
pip install -r requirements.txt
```

## 配置

1. 复制 `.env.example` 为 `.env`
2. 填写Binance API密钥
3. 配置其他参数

## 运行

```bash
# 运行主程序
python main.py

# 运行环境检查
python scripts/check_env.py
```

## 风险提示

- 本系统为实验性质，不保证盈利
- 使用前请充分测试
- 建议从小资金开始
- 交易有风险，入市需谨慎
