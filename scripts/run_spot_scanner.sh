#!/bin/bash
# 现货暴涨扫描器 - 10分钟定时执行
# 带去重和防重复通知机制

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
LOG_FILE="$PROJECT_DIR/logs/spot_scanner.log"
NOTIFICATION_FILE="$PROJECT_DIR/logs/latest_notification.txt"
STATE_FILE="$PROJECT_DIR/logs/scanner_state.json"

log_msg() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" >> "$LOG_FILE"
}

# 检查是否已有扫描进程在运行
check_running() {
    local count=$(pgrep -f "python3.*spot_scanner.py" 2>/dev/null | wc -l)
    if [ "$count" -gt 1 ]; then
        log_msg "⚠️ 已有 $count 个扫描进程在运行，跳过此次执行"
        return 1
    fi
    return 0
}

# 读取上次通知的hash
get_last_hash() {
    if [ -f "$STATE_FILE" ]; then
        python3 -c "import json; print(json.load(open('$STATE_FILE')).get('last_hash', ''))" 2>/dev/null
    fi
}

# 保存通知hash
save_hash() {
    local hash="$1"
    python3 -c "
import json
state = {'last_hash': '$hash', 'last_scan': '$(date -Iseconds)'}
json.dump(state, open('$STATE_FILE', 'w'))
" 2>/dev/null
}

log_msg "=========================================="
log_msg "🚀 现货扫描服务启动 (10分钟间隔)"

while true; do
    # 检查是否已有进程在运行
    check_running || {
        log_msg "⏰ 等待下一轮..."
        sleep 600
        continue
    }
    
    TIMESTAMP=$(date '+%Y-%m-%d %H:%M:%S')
    log_msg "🔍 [$TIMESTAMP] 开始扫描..."
    
    # 运行扫描 (不发送通知，只保存结果)
    cd "$PROJECT_DIR"
    RESULT=$(PYTHONPATH=. python3 "$SCRIPT_DIR/spot_scanner.py" --no-notify 2>&1)
    
    # 提取通知消息
    NOTIFICATION=$(echo "$RESULT" | grep -A50 "📊 \*\*智能暴涨扫描报告" | head -20)
    
    if [ -n "$NOTIFICATION" ]; then
        # 计算通知内容的hash
        NOTIF_HASH=$(echo "$NOTIFICATION" | md5sum | cut -d' ' -f1)
        
        # 对比上次
        LAST_HASH=$(get_last_hash)
        
        if [ "$NOTIF_HASH" = "$LAST_HASH" ]; then
            log_msg "📊 通知内容与上次相同，跳过"
        else
            # 检查是否有高评分机会
            if echo "$RESULT" | grep -q "极度强势\|强烈买入"; then
                log_msg "🚨 发现高评分机会，保存并标记"
                echo "$NOTIFICATION" > "$NOTIFICATION_FILE"
                save_hash "$NOTIF_HASH"
                
                # 如果是极高评分 (>8分)，标记为需要立即通知
                if echo "$RESULT" | grep -q "11分\|10分"; then
                    log_msg "🚨 极高评分 (>10分)，标记为紧急"
                    echo "URGENT=true" >> "$STATE_FILE"
                fi
            else
                log_msg "📊 机会评分较低，只保存报告"
                echo "$NOTIFICATION" > "$NOTIFICATION_FILE"
            fi
        fi
    else
        log_msg "✅ 扫描完成，暂无明显机会"
    fi
    
    log_msg "⏰ 等待10分钟..."
    sleep 600
done
