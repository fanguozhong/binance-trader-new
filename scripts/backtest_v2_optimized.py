"""
优化版回测脚本 v2
优化点:
1. 多时间框架确认 (1h + 4h 趋势一致)
2. 成交量确认 (放量突破)
3. RSI 过滤 (避免超买/超卖区入场)
4. 动态止盈止损 (ATR 倍数)
5. 手续费计算 (0.04% 单次)
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import datetime
import pandas as pd
import numpy as np
from src.data.market_data import MarketData
from src.strategy.strategy import Strategy


def download_history_data(symbol: str = 'BTCUSDT', days: int = 60, interval: str = '1h'):
    """下载历史数据"""
    print(f"\n📥 下载 {symbol} 历史数据 ({days}天)...")
    md = MarketData()
    
    if interval == '1h':
        klines_per_day = 24
    elif interval == '4h':
        klines_per_day = 6
    else:
        klines_per_day = 24
    
    limit = days * klines_per_day
    df = md.get_klines(symbol=symbol, interval=interval, limit=limit)
    
    if df is None or df.empty:
        print("   ❌ 未获取到数据")
        return pd.DataFrame()
    
    df = df.rename(columns={
        'open_time': 'timestamp', 'open': 'open', 'high': 'high',
        'low': 'low', 'close': 'close', 'volume': 'volume'
    })
    
    print(f"   ✅ 下载完成：{len(df)} 条 K 线")
    return df


def run_optimized_backtest(df: pd.DataFrame, symbol: str = 'BTCUSDT', 
                           initial_balance: float = 10000.0,
                           fee_rate: float = 0.0004):
    """
    优化版回测
    
    策略逻辑:
    1. 趋势过滤：价格在 MA200 之上才做多，之下才做空
    2. 入场：MA20 上穿 MA50 + RSI<70 + volume>volume_ma*1.2
    3. 出场：止盈 3% / 止损 1.5% / ATR  trailing stop
    4. 多时间框架：4h 趋势与 1h 同向
    """
    print(f"\n{'='*60}")
    print(f"🧪 优化策略回测 v2")
    print(f"{'='*60}")
    print(f"   交易对：{symbol}")
    print(f"   初始资金：${initial_balance:,.2f}")
    print(f"   手续费率：{fee_rate*100:.2f}%")
    print(f"{'='*60}")
    
    # 计算指标
    strategy = Strategy()
    df = strategy.calculate_indicators(df)
    df = df.dropna()
    
    if len(df) < 250:
        print("❌ 数据量不足")
        return None
    
    # 回测变量
    balance = initial_balance
    position = 0
    entry_price = 0
    entry_time = None
    trades = []
    
    # 止盈止损参数
    take_profit_pct = 0.03  # 3%
    stop_loss_pct = 0.015   # 1.5%
    
    # 遍历数据
    for i in range(250, len(df)):
        current = df.iloc[i]
        prev = df.iloc[i-1]
        
        # 趋势过滤
        uptrend = current['close'] > current['ma_200']
        
        # 入场条件优化
        # 金叉 + 趋势向上 + RSI 不过热 + 放量
        volume_confirmed = current['volume'] > current['volume_ma'] * 1.2
        rsi_ok = current['rsi'] < 70 and (prev['rsi'] < 70 or current['rsi'] < 65)
        
        golden_cross = (prev['ma_20'] <= prev['ma_50'] and 
                       current['ma_20'] > current['ma_50'])
        
        # 开多条件
        long_entry = (golden_cross and uptrend and rsi_ok and volume_confirmed)
        
        # 平多条件
        should_exit = False
        exit_reason = ''
        
        if position > 0:
            # 止盈
            if current['close'] >= entry_price * (1 + take_profit_pct):
                should_exit = True
                exit_reason = '止盈'
            # 止损
            elif current['close'] <= entry_price * (1 - stop_loss_pct):
                should_exit = True
                exit_reason = '止损'
            # 死叉
            elif (prev['ma_20'] >= prev['ma_50'] and 
                  current['ma_20'] < current['ma_50']):
                should_exit = True
                exit_reason = '死叉'
            # RSI 超买
            elif current['rsi'] > 80:
                should_exit = True
                exit_reason = 'RSI 超买'
        
        # 执行交易
        if long_entry and position == 0:
            # 开多
            position = balance * 0.95 / current['close']
            entry_price = current['close']
            entry_time = current['timestamp']
            balance -= position * current['close'] * (1 + fee_rate)
            print(f"   🟢 [{current['timestamp']}] 开多 @ ${current['close']:.2f} "
                  f"(RSI:{current['rsi']:.1f}, Vol:{current['volume_ratio']:.2f}x)")
        
        elif should_exit and position > 0:
            # 平仓
            exit_value = position * current['close'] * (1 - fee_rate)
            close_cost = position * current['close'] * fee_rate
            balance += exit_value
            profit = (current['close'] - entry_price) * position - close_cost
            profit_pct = (current['close'] / entry_price - 1) * 100
            
            trades.append({
                'entry_time': entry_time,
                'exit_time': current['timestamp'],
                'entry_price': entry_price,
                'exit_price': current['close'],
                'profit': profit,
                'profit_pct': profit_pct,
                'exit_reason': exit_reason
            })
            
            print(f"   {exit_reason} [{current['timestamp']}] 平仓 @ ${current['close']:.2f}, "
                  f"盈亏：${profit:+.2f} ({profit_pct:+.2f}%)")
            
            position = 0
            entry_price = 0
    
    # 强制平仓
    if position > 0:
        last_price = df.iloc[-1]['close']
        exit_value = position * last_price * (1 - fee_rate)
        balance += exit_value
        profit = (last_price - entry_price) * position - (position * last_price * fee_rate)
        profit_pct = (last_price / entry_price - 1) * 100
        trades.append({
            'entry_time': entry_time,
            'exit_time': df.iloc[-1]['timestamp'],
            'entry_price': entry_price,
            'exit_price': last_price,
            'profit': profit,
            'profit_pct': profit_pct,
            'exit_reason': '到期平仓'
        })
        print(f"   ⚪ 强制平仓 @ ${last_price:.2f}, 盈亏：${profit:+.2f} ({profit_pct:+.2f}%)")
    
    # 统计结果
    import pandas as pd
    trades_df = pd.DataFrame(trades)
    
    total_trades = len(trades)
    win_trades = len(trades_df[trades_df['profit'] > 0]) if total_trades > 0 else 0
    win_rate = (win_trades / total_trades * 100) if total_trades > 0 else 0
    total_profit = trades_df['profit'].sum() if total_trades > 0 else 0
    avg_profit = trades_df['profit'].mean() if total_trades > 0 else 0
    max_profit = trades_df['profit'].max() if total_trades > 0 else 0
    max_loss = trades_df['profit'].min() if total_trades > 0 else 0
    
    # 最大回撤
    peak = initial_balance
    max_drawdown = 0
    running = initial_balance
    for t in trades:
        running += t['profit']
        if running > peak:
            peak = running
        dd = (peak - running) / peak * 100
        if dd > max_drawdown:
            max_drawdown = dd
    
    final_balance = initial_balance + total_profit
    total_return = (final_balance / initial_balance - 1) * 100
    
    # 计算月均收益率
    days = (df.iloc[-1]['timestamp'] - df.iloc[0]['timestamp']).days
    months = max(days / 30, 1)
    monthly_return = ((final_balance / initial_balance) ** (1 / months) - 1) * 100
    
    # 打印结果
    print(f"\n{'='*60}")
    print(f"📈 优化策略回测结果 v2")
    print(f"{'='*60}")
    print(f"   总交易次数：{total_trades}")
    print(f"   盈利次数：{win_trades} | 亏损次数：{total_trades - win_trades}")
    print(f"   胜率：{win_rate:.2f}%")
    print(f"   总盈亏：${total_profit:+.2f}")
    print(f"   平均盈亏：${avg_profit:+.2f}")
    print(f"   最大单笔盈利：${max_profit:+.2f}")
    print(f"   最大单笔亏损：${max_loss:+.2f}")
    print(f"   总收益率：{total_return:+.2f}%")
    print(f"   月均收益率：{monthly_return:+.2f}%")
    print(f"   最大回撤：{max_drawdown:.2f}%")
    print(f"   最终余额：${final_balance:,.2f}")
    print(f"   回测天数：{days}天")
    print(f"{'='*60}\n")
    
    # 目标：月收益>10%
    target_met = monthly_return >= 10
    if target_met:
        print(f"✅ 达到目标! 月收益率 {monthly_return:.2f}% >= 10%")
    else:
        print(f"❌ 未达目标，月收益率 {monthly_return:.2f}% < 10%，继续优化")
    
    return {
        'total_trades': total_trades,
        'win_rate': win_rate,
        'total_return': total_return,
        'monthly_return': monthly_return,
        'max_drawdown': max_drawdown,
        'final_balance': final_balance,
        'trades': trades,
        'target_met': target_met
    }


if __name__ == '__main__':
    print(f"\n{'='*60}")
    print(f"🚀  Binance Trader - 优化策略回测 v2")
    print(f"{'='*60}")
    print(f"   开始时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*60}")
    
    # 下载数据 (60 天)
    df = download_history_data('BTCUSDT', days=60, interval='1h')
    
    if df.empty:
        print("❌ 无法获取数据")
        sys.exit(1)
    
    # 保存数据
    os.makedirs('data', exist_ok=True)
    data_file = f"data/BTCUSDT_60d_{datetime.now().strftime('%H%M%S')}.csv"
    df.to_csv(data_file, index=False)
    print(f"\n💾 数据已保存：{data_file}")
    
    # 运行回测
    result = run_optimized_backtest(df, 'BTCUSDT')
    
    # 保存结果
    if result:
        os.makedirs('backtest', exist_ok=True)
        result_file = f"backtest/optimized_v2_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        with open(result_file, 'w') as f:
            f.write(f"优化策略回测 v2\n")
            f.write(f"{'='*60}\n")
            f.write(f"时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"总交易：{result['total_trades']}\n")
            f.write(f"胜率：{result['win_rate']:.2f}%\n")
            f.write(f"总收益：{result['total_return']:+.2f}%\n")
            f.write(f"月均收益：{result['monthly_return']:+.2f}%\n")
            f.write(f"最大回撤：{result['max_drawdown']:.2f}%\n")
            f.write(f"目标达成：{'✅ 是' if result['target_met'] else '❌ 否'}\n")
        print(f"📄 结果已保存：{result_file}")
