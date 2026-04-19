#!/bin/bash
# 币安交易系统每小时检查 - 后台服务
# 每小时执行一次 hourly_check.py

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
LOG_FILE="$PROJECT_DIR/logs/hourly_check.log"

echo "[$(date)] 🚀 启动每小时检查服务..." >> "$LOG_FILE"

while true; do
    TIMESTAMP=$(date '+%Y-%m-%d %H:%M:%S')
    echo "[$TIMESTAMP] 执行检查..." >> "$LOG_FILE"
    
    cd "$PROJECT_DIR"
    PYTHONPATH=. python3 "$SCRIPT_DIR/hourly_check.py" >> "$LOG_FILE" 2>&1
    
    echo "[$TIMESTAMP] ✅ 检查完成，等待下一轮..." >> "$LOG_FILE"
    
    # 等待1小时
    sleep 3600
done
