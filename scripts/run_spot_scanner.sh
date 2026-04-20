#!/bin/bash
# Pro 现货扫描器 - 每10分钟执行（含异步Tavily社交热度）
cd /root/.openclaw/workspace/binance-trader-new
LOG="/root/.openclaw/workspace/binance-trader-new/logs/spot_scanner.log"

echo "[$(date)] 🚀 Pro 扫描服务启动" >> "$LOG"

while true; do
    echo "[$(date)] 🔍 开始Pro扫描..." >> "$LOG"
    
    OUTPUT=$(PYTHONPATH=. python3 scripts/spot_scanner.py 2>&1)
    
    # 检查是否发现高评分机会
    if echo "$OUTPUT" | grep -q "HIGH_SCORE_ALERT"; then
        SCORE=$(echo "$OUTPUT" | grep "HIGH_SCORE_ALERT" | grep -oE "[0-9]+\.[0-9]+" | head -1 || echo "")
        echo "[$(date)] 🚨 发现高评分机会: $SCORE 分" >> "$LOG"
    else
        echo "[$(date)] 扫描完成" >> "$LOG"
    fi
    
    echo "[$(date)] ⏰ 等待10分钟..." >> "$LOG"
    sleep 600
done
