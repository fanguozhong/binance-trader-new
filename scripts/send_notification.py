#!/usr/bin/env python3
"""
飞书通知发送脚本
用于定时任务中发送飞书通知
"""

import sys
import os

# 读取通知内容
notification_file = '/root/.openclaw/workspace/binance-trader-new/logs/latest_notification.txt'
user_id = 'ou_d0263fe15ea63d08304b09b2f9131a51'

def send_feishu_message(message: str, user_id: str) -> bool:
    """通过 openclaw 发送飞书消息"""
    try:
        # 使用 openclaw 的 message 工具
        from openclaw_tools import message
        
        result = message(
            action='send',
            channel='feishu',
            target=f'user:{user_id}',
            message=message
        )
        print(f"消息发送结果: {result}")
        return True
    except Exception as e:
        print(f"发送失败: {e}")
        
        # 备选：写入日志
        log_file = '/root/.openclaw/workspace/binance-trader-new/logs/notification_log.txt'
        with open(log_file, 'a') as f:
            f.write(f"[pending] {message}\n")
        return False

def main():
    if len(sys.argv) > 1:
        message = sys.argv[1]
    else:
        # 从文件读取
        if os.path.exists(notification_file):
            with open(notification_file, 'r') as f:
                message = f.read()
        else:
            print("没有待发送的通知")
            return
    
    send_feishu_message(message, user_id)

if __name__ == "__main__":
    main()
