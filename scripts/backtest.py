"""
回测脚本 - 下载历史数据并运行回测
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import datetime, timedelta
import pandas as pd
from config.config import CONFIG
from src.data_collector import DataCollector
from src.backtester import Backtester


def download_history_data(symbol: str, days: int = 30) -> pd.DataFrame:
    """
    下载历史 K 线数据
    
    Args:
        symbol: 交易对
        days: 下载天数
    
    Returns:
        DataFrame with OHLCV data
    """
    print(f"\n📥 下载 {symbol} 历史数据 ({days}天)...")
    
    # 初始化数据收集器（使用实盘 API 获取历史数据）
    dc = DataCollector(CONFIG['api_key'], CONFIG['api_secret'], testnet=False)
    
    # Binance 期货历史数据 API
    all_klines = []
    
    # 每次获取 1000 条 1 小时 K 线
    limit = 1000
    interval = '1h'
    end_time = int(datetime.now().timestamp() * 1000)
    start_time = end_time - (days * 24 * 60 * 60 * 1000)
    
    current_time = start_time
    while current_time < end_time:
        try:
            klines = dc.client.futures_klines(
                symbol=symbol,
                interval=interval,
                limit=limit,
                startTime=int(current_time),
                endTime=int(current_time + (limit * 60 * 60 * 1000))
            )
            
            if not klines:
                break
            
            all_klines.extend(klines)
            current_time = int(klines[-1][0]) + 60000  # 下一条 K 线的时间
            print(f"   已下载 {len(all_klines)} 条...")
            
        except Exception as e:
            print(f"   下载出错：{e}")
            break
    
    if not all_klines:
        print("   ❌ 未获取到数据")
        return pd.DataFrame()
    
    # 转换为 DataFrame
    df = pd.DataFrame(all_klines)
    df = df[[0, 1, 2, 3, 4, 5]]
    df.columns = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
    df['close'] = pd.to_numeric(df['close'])
    df['open'] = pd.to_numeric(df['open'])
    df['high'] = pd.to_numeric(df['high'])
    df['low'] = pd.to_numeric(df['low'])
    df['volume'] = pd.to_numeric(df['volume'])
    df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
    
    print(f"   ✅ 下载完成：{len(df)} 条 K 线")
    print(f"   时间范围：{df['timestamp'].iloc[0]} 至 {df['timestamp'].iloc[-1]}")
    
    return df


def run_backtest(symbol: str = 'BTCUSDT', days: int = 30, 
                 sentiment_score: float = 0.6):
    """
    运行回测
    
    Args:
        symbol: 交易对
        days: 回测天数
        sentiment_score: 情绪分数 (0-1)
    """
    print(f"\n{'='*60}")
    print(f"🧪 Binance 交易系统 - 历史回测")
    print(f"{'='*60}")
    print(f"   交易对：{symbol}")
    print(f"   回测天数：{days}")
    print(f"   情绪分数：{sentiment_score}")
    print(f"{'='*60}")
    
    # 下载历史数据
    df = download_history_data(symbol, days)
    
    if df.empty:
        print("❌ 无数据，回测终止")
        return
    
    # 保存数据到本地
    os.makedirs('data', exist_ok=True)
    data_file = f"data/{symbol}_history_{datetime.now().strftime('%Y%m%d')}.csv"
    df.to_csv(data_file, index=False)
    print(f"\n💾 数据已保存：{data_file}")
    
    # 运行回测
    backtester = Backtester(initial_balance=10000.0)
    report = backtester.run_backtest(df, symbol, sentiment_score)
    
    return report


def compare_strategies():
    """比较不同参数策略"""
    symbols = ['BTCUSDT', 'ETHUSDT']
    sentiment_scores = [0.5, 0.6, 0.7]
    
    print(f"\n{'='*60}")
    print(f"📊 策略对比测试")
    print(f"{'='*60}")
    
    results = []
    
    for symbol in symbols:
        for sentiment in sentiment_scores:
            print(f"\n--- {symbol} - 情绪分数 {sentiment} ---")
            report = run_backtest(symbol, days=30, sentiment_score=sentiment)
            if report and 'performance' in report:
                results.append({
                    'symbol': symbol,
                    'sentiment': sentiment,
                    'return': report['performance']['total_return'],
                    'max_drawdown': report['performance']['max_drawdown'],
                    'win_rate': report['trades']['win_rate'],
                    'sharpe': report['performance']['sharpe_ratio']
                })
    
    # 打印对比表
    print(f"\n{'='*60}")
    print(f"📈 策略对比结果")
    print(f"{'='*60}")
    print(f"{'交易对':<12} {'情绪':<8} {'收益率':<12} {'回撤':<12} {'胜率':<10} {'夏普':<8}")
    print(f"{'-'*60}")
    
    for r in results:
        print(f"{r['symbol']:<12} {r['sentiment']:<8} {r['return']:>+11.2f}% "
              f"{r['max_drawdown']:>11.2f}% {r['win_rate']:>9.1f}% {r['sharpe']:>7.2f}")
    
    print(f"{'='*60}\n")
    
    return results


if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='Binance 交易系统回测')
    parser.add_argument('--symbol', type=str, default='BTCUSDT', help='交易对')
    parser.add_argument('--days', type=int, default=30, help='回测天数')
    parser.add_argument('--sentiment', type=float, default=0.6, help='情绪分数 (0-1)')
    parser.add_argument('--compare', action='store_true', help='运行策略对比')
    
    args = parser.parse_args()
    
    if args.compare:
        compare_strategies()
    else:
        run_backtest(args.symbol, args.days, args.sentiment)
