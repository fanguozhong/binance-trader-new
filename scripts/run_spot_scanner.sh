#!/bin/bash
# 现货暴涨扫描器 - 10分钟定时执行
# 发现机会时发送飞书通知

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
LOG_FILE="$PROJECT_DIR/logs/spot_scanner.log"

# 飞书 webhook 配置 (可选)
FEISHU_WEBHOOK=""

log_msg() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" >> "$LOG_FILE"
}

send_notification() {
    local message="$1"
    
    # 如果配置了飞书 webhook，发送通知
    if [ -n "$FEISHU_WEBHOOK" ]; then
        curl -s -X POST "$FEISHU_WEBHOOK" \
            -H "Content-Type: application/json" \
            -d "{\"msg_type\":\"text\",\"content\":{\"text\":\"$message\"}}" \
            >> "$LOG_FILE" 2>&1
    fi
    
    log_msg "通知已发送"
}

log_msg "=========================================="
log_msg "🚀 现货扫描服务启动 (10分钟间隔)"

while true; do
    TIMESTAMP=$(date '+%Y-%m-%d %H:%M:%S')
    log_msg "🔍 开始扫描..."
    
    # 运行扫描
    cd "$PROJECT_DIR"
    RESULT=$(PYTHONPATH=. python3 "$SCRIPT_DIR/spot_scanner.py" 2>&1)
    
    # 提取推荐结果
    if echo "$RESULT" | grep -q "强烈买入"; then
        # 发现强烈推荐机会，发送通知
        RECOMMENDATION=$(echo "$RESULT" | grep -A5 "🏆 Top 机会" | head -10)
        MESSAGE="🚨 发现暴涨机会！

$RECOMMENDATION

查看详情: binance-trader-new/logs/spot_scanner.log"
        
        log_msg "🚨 发现推荐机会！"
        echo "$RESULT" | grep -A5 "🏆 Top 机会" >> "$LOG_FILE"
        
        # 尝试发送通知
        if [ -n "$FEISHU_WEBHOOK" ]; then
            send_notification "$MESSAGE"
        fi
        
    elif echo "$RESULT" | grep -q "建议关注"; then
        # 有建议关注的，显示但不一定要通知
        OPPORTUNITIES=$(echo "$RESULT" | grep -E "^\d+\." | head -3)
        log_msg "📊 发现机会: $OPPORTUNITIES"
        
    else
        log_msg "✅ 暂无明显机会"
    fi
    
    log_msg "⏰ 等待10分钟..."
    
    # 等待10分钟 (600秒)
    sleep 600
done
