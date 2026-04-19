from binance.spot import Spot
import pandas as pd
import os
from datetime import datetime, timedelta

# 初始化客户端（无需 API 密钥即可获取历史数据）
client = Spot()


def download_kline_data(symbol='BTCUSDT', interval='1h', days=90):
    """
    下载指定交易对的 K 线数据
    
    Args:
        symbol: 交易对，如 'BTCUSDT'
        interval: 时间间隔，如 '1h'
        days: 下载天数
    
    Returns:
        DataFrame with columns: open_time, open, high, low, close, volume
    """
    end_time = int(datetime.now().timestamp() * 1000)
    start_time = int((datetime.now() - timedelta(days=days)).timestamp() * 1000)
    
    # 创建数据目录
    os.makedirs('data/history', exist_ok=True)
    
    print(f"正在下载 {symbol} 历史数据 (最近{days}天)...")
    
    # 使用 klines API，需要分页获取
    all_klines = []
    current_start = start_time
    limit = 1000  # 每次最多获取 1000 条
    
    while current_start < end_time:
        klines = client.klines(symbol, interval, startTime=current_start, endTime=end_time, limit=limit)
        if not klines:
            break
        all_klines.extend(klines)
        # 下一条的起始时间是最后一条 K 线的结束时间
        current_start = klines[-1][0] + 1
    
    if all_klines:
        df = pd.DataFrame(all_klines)
        # 保留前 6 列：open_time, open, high, low, close, volume
        df = df.iloc[:, :6]
        df.columns = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
        # 转换时间戳
        df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
        # 转换数值类型 (API 返回的是字符串，需要转为 float)
        df['open'] = df['open'].astype(float)
        df['high'] = df['high'].astype(float)
        df['low'] = df['low'].astype(float)
        df['close'] = df['close'].astype(float)
        df['volume'] = df['volume'].astype(float)
        # 保存为 CSV
        df.to_csv(f'data/history/{symbol}_1h_recent.csv', index=False)
        print(f"{symbol} 数据已保存，共 {len(df)} 条记录")
        return df
    else:
        print(f"{symbol} 未获取到数据")
        return None


if __name__ == '__main__':
    # 定义交易对和时间范围
    symbols = ['BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'DOGEUSDT', 'ADAUSDT', 'XRPUSDT', 'DOTUSDT', 'BNBUSDT', 'AVAXUSDT', 'LINKUSDT']
    interval = '1h'
    start_time = int(datetime(2023, 1, 1).timestamp() * 1000)
    end_time = int(datetime(2026, 3, 1).timestamp() * 1000)
    
    # 创建数据目录
    os.makedirs('data/history', exist_ok=True)
    
    # 下载数据
    for symbol in symbols:
        print(f"正在下载 {symbol} 历史数据...")
        
        # 使用 klines API，需要分页获取
        all_klines = []
        current_start = start_time
        limit = 1000  # 每次最多获取 1000 条
        
        while current_start < end_time:
            klines = client.klines(symbol, interval, startTime=current_start, endTime=end_time, limit=limit)
            if not klines:
                break
            all_klines.extend(klines)
            # 下一条的起始时间是最后一条 K 线的结束时间
            current_start = klines[-1][0] + 1
            print(f"  已获取 {len(all_klines)} 条 K 线...")
        
        if all_klines:
            df = pd.DataFrame(all_klines)
            # 保留前 6 列：open_time, open, high, low, close, volume
            df = df.iloc[:, :6]
            df.columns = ['open_time', 'open', 'high', 'low', 'close', 'volume']
            # 转换时间戳
            df['open_time'] = pd.to_datetime(df['open_time'], unit='ms')
            # 保存为 CSV
            df.to_csv(f'data/history/{symbol}_1h_2023-2026.csv', index=False)
            print(f"{symbol} 数据已保存，共 {len(df)} 条记录")
        else:
            print(f"{symbol} 未获取到数据")
    
    print("所有数据下载完成！")
