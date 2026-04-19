#!/bin/bash
# 每小时检查服务
# 自动总结进展、更新记忆、汇报状态

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
LOG_FILE="$PROJECT_DIR/logs/hourly_check.log"

log_msg() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" >> "$LOG_FILE"
}

log_msg "=========================================="
log_msg "🚀 每小时状态检查..."

cd "$PROJECT_DIR"

# 1. 运行标准环境检查
PYTHONPATH=. python3 scripts/check_env.py >> "$LOG_FILE" 2>&1

# 2. 生成并显示每小时报告
PYTHONPATH=. python3 scripts/hourly_report.py >> "$LOG_FILE" 2>&1

# 3. 检查扫描服务状态
SCAN_PIDS=$(pgrep -f "run_spot_scanner" 2>/dev/null | wc -l)
if [ "$SCAN_PIDS" -gt 0 ]; then
    log_msg "✅ 现货扫描服务运行中"
else
    log_msg "⚠️ 现货扫描服务未运行，正在重启..."
    nohup bash "$SCRIPT_DIR/run_spot_scanner.sh" &>/dev/null &
fi

log_msg "✅ 每小时检查完成"
log_msg "=========================================="
