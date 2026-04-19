#!/bin/bash
# Binance Trader - 监控系统状态

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_DIR"

echo "=================================================="
echo "📊 Binance Trader - 系统状态监控"
echo "时间：$(date '+%Y-%m-%d %H:%M:%S')"
echo "=================================================="
echo ""

# 检查进程
echo "📌 运行中的进程:"
pgrep -f "python3 main.py" && echo "✅ 交易系统正在运行" || echo "❌ 交易系统未运行"
echo ""

# 检查最新日志
if [ -d "logs" ]; then
    LATEST_LOG=$(ls -t logs/*.log 2>/dev/null | head -1)
    if [ -n "$LATEST_LOG" ]; then
        echo "📄 最新日志：$LATEST_LOG"
        echo ""
        echo "最近 10 行日志:"
        tail -10 "$LATEST_LOG"
    else
        echo "⚠️  暂无日志文件"
    fi
else
    echo "⚠️  日志目录不存在"
fi

echo ""
echo "=================================================="
echo "📈 最新回测结果:"
echo "=================================================="
if [ -d "backtest" ]; then
    LATEST_RESULT=$(ls -t backtest/result_*.txt 2>/dev/null | head -1)
    if [ -n "$LATEST_RESULT" ]; then
        cat "$LATEST_RESULT"
    else
        echo "⚠️  暂无回测结果"
    fi
fi
