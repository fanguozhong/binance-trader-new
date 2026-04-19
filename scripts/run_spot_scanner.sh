#!/bin/bash
# 现货暴涨扫描器 - 10分钟定时执行
# 自动保存通知到文件，供飞书发送

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
LOG_FILE="$PROJECT_DIR/logs/spot_scanner.log"
NOTIFICATION_FILE="$PROJECT_DIR/logs/latest_notification.txt"
LAST_NOTIFICATION_HASH=""

log_msg() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" >> "$LOG_FILE"
}

# 发送通知（写入待发送队列）
queue_notification() {
    local message="$1"
    local hash=$(echo "$message" | md5sum | cut -d' ' -f1)
    
    # 检查是否与上次通知相同
    if [ "$hash" = "$LAST_NOTIFICATION_HASH" ]; then
        log_msg "通知内容相同，跳过"
        return 1
    fi
    
    # 保存到通知文件
    echo "$message" > "$NOTIFICATION_FILE"
    echo "NOTIFICATION_HASH=$hash" >> "$NOTIFICATION_FILE"
    
    log_msg "✅ 通知已保存到队列"
    return 0
}

log_msg "=========================================="
log_msg "🚀 现货扫描服务启动 (10分钟间隔)"

while true; do
    TIMESTAMP=$(date '+%Y-%m-%d %H:%M:%S')
    log_msg "🔍 [$TIMESTAMP] 开始扫描..."
    
    # 运行扫描
    cd "$PROJECT_DIR"
    RESULT=$(PYTHONPATH=. python3 "$SCRIPT_DIR/spot_scanner.py" 2>&1)
    
    # 提取通知消息
    NOTIFICATION=$(echo "$RESULT" | grep -A50 "📊 \*\*现货暴涨扫描报告" | head -20)
    
    if [ -n "$NOTIFICATION" ]; then
        # 检查是否有值得通知的机会
        if echo "$RESULT" | grep -q "建议关注\|强烈买入"; then
            log_msg "📊 发现机会，保存通知"
            queue_notification "$NOTIFICATION"
        else
            log_msg "📊 暂无强烈机会，跳过通知"
        fi
    else
        log_msg "✅ 扫描完成，暂无明显机会"
    fi
    
    log_msg "⏰ 等待10分钟..."
    
    # 等待10分钟 (600秒)
    sleep 600
done
