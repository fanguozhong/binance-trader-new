"""
可恢复的历史数据下载脚本
- 自动跳过已存在的文件
- 支持断点续传
"""
from binance import Client
import pandas as pd
import os
import time
import json

client = Client()

# 读取交易对
with open('data/symbols_usdt.txt', 'r') as f:
    symbols = [line.strip() for line in f.readlines()]

os.makedirs('data/history', exist_ok=True)
os.makedirs('logs', exist_ok=True)

# 加载进度
progress_file = 'logs/download_progress.json'
if os.path.exists(progress_file):
    with open(progress_file) as f:
        progress = json.load(f)
else:
    progress = {'completed': [], 'failed': []}

# 统计
total = len(symbols)
done_count = len(progress['completed'])
print(f"总交易对: {total}, 已完成: {done_count}, 剩余: {total - done_count}")

# 下载
for i, symbol in enumerate(symbols):
    # 跳过已完成的
    if symbol in progress['completed']:
        continue
        
    try:
        # 检查是否已有CSV
        if os.path.exists(f'data/history/{symbol}/{symbol}_1h_2023-2026.csv'):
            progress['completed'].append(symbol)
            continue
            
        print(f"[{i+1}/{total}] 正在下载 {symbol}...")
        klines = client.get_historical_klines(symbol, '1h', '1 Jan, 2023', '1 Mar, 2026')
        
        if len(klines) == 0:
            print(f"{symbol} 无数据")
            progress['completed'].append(symbol)
            continue
        
        df = pd.DataFrame(klines)
        df = df.iloc[:, :6]
        df.columns = ['open_time', 'open', 'high', 'low', 'close', 'volume']
        df['open_time'] = pd.to_datetime(df['open_time'], unit='ms')
        
        # 保存
        symbol_dir = f'data/history/{symbol}'
        os.makedirs(symbol_dir, exist_ok=True)
        df.to_csv(f'{symbol_dir}/{symbol}_1h_2023-2026.csv', index=False)
        
        progress['completed'].append(symbol)
        print(f"✓ {symbol} 已保存 ({len(df)} 条)")
        
        # 保存进度
        with open(progress_file, 'w') as f:
            json.dump(progress, f)
            
        time.sleep(0.3)
        
    except Exception as e:
        print(f"✗ {symbol} 失败: {e}")
        progress['failed'].append({'symbol': symbol, 'error': str(e)})
        with open(progress_file, 'w') as f:
            json.dump(progress, f)
        continue

print("=== 下载完成 ===")
print(f"成功: {len(progress['completed'])}")
print(f"失败: {len(progress['failed'])}")