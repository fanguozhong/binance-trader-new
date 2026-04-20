#!/bin/bash
# 每小时主动检查脚本 - 简化版，不依赖 openclaw cli
# crontab: 5 * * * * bash /root/.openclaw/workspace/binance-trader-new/scripts/proactive_check.sh

PROJECT_DIR="/root/.openclaw/workspace/binance-trader-new"
LOG="$PROJECT_DIR/logs/proactive_check.log"

exec >> "$LOG" 2>&1

echo "[$(date '+%Y-%m-%d %H:%M')] 🚀 开始主动检查"

cd "$PROJECT_DIR"

# 1. 检查现货扫描服务
if ! pgrep -f "bash.*run_spot_scanner" > /dev/null; then
    echo "[$(date)] ⚠️ 现货扫描服务已停止，正在重启..."
    cd "$PROJECT_DIR" && nohup bash scripts/run_spot_scanner.sh >> logs/spot_scanner.log 2>&1 &
    sleep 2
    echo "[$(date)] ✅ 现货扫描服务已重启"
else
    echo "[$(date)] ✅ 现货扫描服务运行中"
fi

# 2. 检查高评分通知文件 - 写入队列让 OpenClaw 下次心跳时发送
NOTIF_FILE="$PROJECT_DIR/logs/high_score_notification.txt"
QUEUE_FILE="$PROJECT_DIR/logs/pending_notifications.txt"

if [ -f "$NOTIF_FILE" ] && [ -s "$NOTIF_FILE" ]; then
    echo "[$(date)] 🚨 发现高评分机会，加入发送队列"
    # 追加到待发送队列
    {
        echo "=== $(date '+%Y-%m-%d %H:%M') ==="
        cat "$NOTIF_FILE"
        echo ""
    } >> "$QUEUE_FILE"
    
    # 清空通知文件（避免重复发送）
    > "$NOTIF_FILE"
    echo "[$(date)] ✅ 已加入队列"
fi

# 3. 写一个标记文件，告知 OpenClaw 有待处理事项
echo "$(date '+%Y-%m-%d %H:%M')" > "$PROJECT_DIR/logs/last_proactive_check.txt"

echo "[$(date)] ✅ 主动检查完成"
echo "---"
