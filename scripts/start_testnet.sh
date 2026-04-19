#!/bin/bash
# Binance Trader 测试网启动脚本

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_DIR"

echo "=================================================="
echo "🚀 Binance Trader - 测试网启动"
echo "=================================================="
echo ""

# 检查 Python 环境
echo "📌 检查 Python 环境..."
python3 --version

# 检查依赖
echo "📌 检查依赖包..."
python3 -c "import binance, ta, pandas, requests; print('✅ 依赖包检查通过')"

# 测试测试网连接
echo "📌 测试测试网连接..."
python3 scripts/test_testnet.py

if [ $? -ne 0 ]; then
    echo "❌ 测试网连接失败，请检查网络"
    exit 1
fi

echo ""
echo "=================================================="
echo "✅ 准备就绪！准备启动交易系统..."
echo "=================================================="
echo ""

# 询问是否启动
echo "⚠️  即将启动测试网交易"
echo "   - 交易对：BTCUSDT (可修改.env.testnet.active 配置)"
echo "   - 杠杆：5x"
echo "   - 每日亏损限制：5%"
echo ""
read -p "是否继续？(y/n): " CONFIRM
if [ "$CONFIRM" != "y" ] && [ "$CONFIRM" != "Y" ]; then
    echo "❌ 已取消"
    exit 0
fi

# 启动主程序
echo ""
echo "🚀 启动 Binance Trader..."
echo ""

# 加载测试网环境变量
set -a
source .env.testnet.active
set +a

# 运行主程序
python3 main.py
