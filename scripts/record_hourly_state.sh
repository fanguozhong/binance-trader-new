#!/bin/bash
# Binance Trader 每小时状态记录脚本
# 用于 cron 定时任务，记录当前项目状态供 AI 读取

set -e

PROJECT_DIR="/root/.openclaw/workspace/binance-trader-new"
STATE_FILE="$PROJECT_DIR/logs/hourly_state.json"
TIMESTAMP=$(date '+%Y-%m-%d %H:00:00')

cd "$PROJECT_DIR"

# 生成状态快照
cat > "$STATE_FILE" << EOF
{
  "timestamp": "$TIMESTAMP",
  "last_backtest": "$(ls -t backtest/result_*.txt 2>/dev/null | head -1 | xargs -I {} basename {} 2>/dev/null || echo 'none')",
  "last_backtest_time": "$(stat -c %Y backtest/result_*.txt 2>/dev/null | head -1 || echo '0')",
  "logs_modified": "$(stat -c %Y logs/ 2>/dev/null || echo '0')",
  " Scripts_count": "$(ls scripts/*.py 2>/dev/null | wc -l)",
  "cron_status": "running",
  "hour": "$(date '+%H')"
}
EOF

echo "[$TIMESTAMP] 状态已记录到 $STATE_FILE"
