from binance import Client
import pandas as pd
import os
import time

# 初始化
client = Client()

# 读取交易对列表
with open('data/symbols_usdt.txt', 'r') as f:
    symbols = [line.strip() for line in f.readlines()]

# 创建数据目录
os.makedirs('data/history', exist_ok=True)

# 下载参数
interval = '1h'
start_str = '1 Jan, 2023'
end_str = '1 Mar, 2026'

# 逐个下载
for i, symbol in enumerate(symbols):
    try:
        print(f"[{i+1}/{len(symbols)}] 正在下载 {symbol} 历史数据...")
        klines = client.get_historical_klines(symbol, interval, start_str, end_str)
        
        if len(klines) == 0:
            print(f"{symbol} 无数据，跳过")
            continue
        
        df = pd.DataFrame(klines)
        df = df.iloc[:, :6]  # 只保留前6列
        df.columns = ['open_time', 'open', 'high', 'low', 'close', 'volume']
        df['open_time'] = pd.to_datetime(df['open_time'], unit='ms')
        
        # 保存
        symbol_dir = f'data/history/{symbol}'
        os.makedirs(symbol_dir, exist_ok=True)
        df.to_csv(f'{symbol_dir}/{symbol}_1h_2023-2026.csv', index=False)
        
        print(f"{symbol} 数据已保存")
        
        # 防限流
        time.sleep(0.5)
        
    except Exception as e:
        print(f"下载 {symbol} 时出错: {e}")
        continue

print("所有数据下载完成！")