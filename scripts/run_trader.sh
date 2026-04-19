#!/bin/bash
# Binance Trader - 自动运行脚本 (可用于 cron)

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_DIR"

# 加载环境变量
set -a
source .env.testnet.active 2>/dev/null || source .env 2>/dev/null || true
set +a

# 设置日志文件
LOG_FILE="logs/trader_$(date +%Y%m%d_%H%M%S).log"

# 确保日志目录存在
mkdir -p logs

echo "=================================================="
echo "🚀 Binance Trader 启动"
echo "时间：$(date '+%Y-%m-%d %H:%M:%S')"
echo "日志：$LOG_FILE"
echo "=================================================="
echo ""

# 运行主程序 (后台运行)
nohup python3 main.py > "$LOG_FILE" 2>&1 &
PID=$!

echo "✅ 交易系统已启动 (PID: $PID)"
echo "📄 日志文件：$LOG_FILE"
echo ""
echo "使用以下命令查看日志:"
echo "  tail -f $LOG_FILE"
echo ""
echo "使用以下命令停止:"
echo "  kill $PID"
