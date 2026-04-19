"""
简化的回测脚本 - 用于历史数据回测
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import datetime, timedelta
import pandas as pd
import numpy as np
from src.data.market_data import MarketData
from src.strategy.strategy import Strategy
from src.risk.risk_manager import RiskManager


def download_history_data(symbol: str = 'BTCUSDT', days: int = 30, interval: str = '1h'):
    """
    从 Binance 下载历史 K 线数据
    """
    print(f"\n📥 下载 {symbol} 历史数据 ({days}天, {interval})...")
    
    md = MarketData()
    
    # 计算需要获取的 K 线数量
    if interval == '1h':
        klines_per_day = 24
    elif interval == '4h':
        klines_per_day = 6
    elif interval == '1d':
        klines_per_day = 1
    else:
        klines_per_day = 24
    
    limit = days * klines_per_day
    
    # 获取 K 线数据
    df = md.get_klines(symbol=symbol, interval=interval, limit=limit)
    
    if df is None or df.empty:
        print("   ❌ 未获取到数据")
        return pd.DataFrame()
    
    # 重命名列以匹配策略需要
    df = df.rename(columns={
        'open_time': 'timestamp',
        'open': 'open',
        'high': 'high',
        'low': 'low',
        'close': 'close',
        'volume': 'volume'
    })
    
    print(f"   ✅ 下载完成：{len(df)} 条 K 线")
    print(f"   时间范围：{df['timestamp'].iloc[0]} 至 {df['timestamp'].iloc[-1]}")
    
    return df


def run_backtest(df: pd.DataFrame, symbol: str = 'BTCUSDT', initial_balance: float = 10000.0):
    """
    优化回测 - 多因子策略
    
    策略逻辑:
    - 入场：MA 金叉 + MACD 确认 + 成交量放大 + RSI 适中
    - 出场：死叉 / 止损 / 止盈 / RSI 超买
    - 风控：ATR 动态止损，固定止盈
    - 成本：0.1% 手续费 (Binance 费率)
    """
    print(f"\n{'='*60}")
    print(f"🧪 优化策略回测")
    print(f"{'='*60}")
    print(f"   交易对：{symbol}")
    print(f"   初始资金：${initial_balance:,.2f}")
    print(f"   数据条数：{len(df)}")
    print(f"   手续费率：0.1%")
    print(f"{'='*60}")
    
    # 计算技术指标
    strategy = Strategy()
    df = strategy.calculate_indicators(df)
    
    # 移除 NaN 值
    df = df.dropna()
    
    if len(df) < 200:
        print("❌ 数据量不足，回测终止")
        return None
    
    # 回测变量
    balance = initial_balance
    position = 0  # 持仓数量
    entry_price = 0
    entry_time = None
    trades = []
    
    # 策略参数
    FEE_RATE = 0.001  # 0.1% 手续费
    STOP_LOSS_PCT = 0.02  # 2% 止损 (严格)
    TAKE_PROFIT_PCT = 0.12  # 12% 止盈 (让利润奔跑)
    ENTRY_SCORE_THRESHOLD = 4  # 入场分数阈值 (保持 4 分高质量)
    VOLUME_RATIO_THRESHOLD = 1.3  # 成交量阈值
    
    # 遍历数据 (从第 200 条开始，确保指标计算完整)
    for i in range(200, len(df)):
        current = df.iloc[i]
        prev = df.iloc[i-1]
        
        # ============ 入场条件 (多因子确认) ============
        if position == 0:
            score = 0
            reasons = []
            
            # 条件 1: MA 金叉 (MA20 上穿 MA50) +2 分
            if prev['ma_20'] <= prev['ma_50'] and current['ma_20'] > current['ma_50']:
                score += 2
                reasons.append('MA 金叉')
            
            # 条件 2: MACD 金叉 +1 分
            if prev['macd'] <= prev['macd_signal'] and current['macd'] > current['macd_signal']:
                score += 1
                reasons.append('MACD 金叉')
            
            # 条件 3: 价格 > MA200 (长期趋势向上) +1 分
            if current['close'] > current['ma_200']:
                score += 1
                reasons.append('价格在 MA200 上方')
            
            # 条件 4: 成交量放大 (>阈值倍均量) +1 分
            if current['volume_ratio'] > VOLUME_RATIO_THRESHOLD:
                score += 1
                reasons.append('成交量放大')
            
            # 条件 5: RSI 适中 (30-70) +1 分
            if 30 < current['rsi'] < 70:
                score += 1
                reasons.append('RSI 适中')
            
            # 条件 6: MACD 柱状图转正 +1 分
            if current['macd_hist'] > 0 and (len(df) > i+1 and df.iloc[i-1]['macd_hist'] <= 0):
                score += 1
                reasons.append('MACD 柱转正')
            
            # 入场决策：分数 >= 阈值开仓
            if score >= ENTRY_SCORE_THRESHOLD:
                # 正确的会计逻辑：用 balance 买币，扣除本金 + 手续费
                position_cost = balance * 0.95  # 使用 95% 资金
                position = position_cost / current['close']  # 能买多少币
                entry_price = current['close']
                entry_time = current['timestamp']
                entry_fee = position * current['close'] * FEE_RATE  # 开仓手续费
                balance = balance - position_cost - entry_fee  # 扣除本金和手续费
                print(f"   🟢 [{current['timestamp']}] 开多 @ ${current['close']:.2f} | 分数:{score} | {' + '.join(reasons)} | 仓位:{position:.6f} | 余额:${balance:.2f}")
        
        # ============ 出场条件 ============
        elif position > 0:
            unrealized_pnl = (current['close'] - entry_price) / entry_price * 100
            
            # 出场 1: MA 死叉 - 趋势反转
            if prev['ma_20'] >= prev['ma_50'] and current['ma_20'] < current['ma_50']:
                exit_value = position * current['close'] * (1 - FEE_RATE)  # 卖出所得
                profit = exit_value - entry_price * position  # 盈亏 = 卖出所得 - 开仓成本
                profit_pct = profit / (entry_price * position) * 100
                balance += exit_value  # 加回卖出所得
                trades.append({
                    'entry_time': entry_time,
                    'exit_time': current['timestamp'],
                    'entry_price': entry_price,
                    'exit_price': current['close'],
                    'profit': profit,
                    'profit_pct': profit_pct,
                    'reason': 'MA 死叉'
                })
                print(f"   🔴 [{current['timestamp']}] MA 死叉平仓 @ ${current['close']:.2f} | 盈亏：${profit:+.2f} ({profit_pct:+.2f}%) | 余额:${balance:.2f}")
                position = 0
            
            # 出场 2: 止损 (价格 < 入场价 * 0.98)
            elif current['close'] <= entry_price * (1 - STOP_LOSS_PCT):
                exit_value = position * current['close'] * (1 - FEE_RATE)
                profit = exit_value - entry_price * position
                profit_pct = profit / (entry_price * position) * 100
                balance += exit_value
                trades.append({
                    'entry_time': entry_time,
                    'exit_time': current['timestamp'],
                    'entry_price': entry_price,
                    'exit_price': current['close'],
                    'profit': profit,
                    'profit_pct': profit_pct,
                    'reason': '止损'
                })
                print(f"   ⛔ [{current['timestamp']}] 止损平仓 @ ${current['close']:.2f} | 盈亏：${profit:+.2f} ({profit_pct:+.2f}%) | 余额:${balance:.2f}")
                position = 0
            
            # 出场 3: 止盈 (价格 > 入场价 * 1.05)
            elif current['close'] >= entry_price * (1 + TAKE_PROFIT_PCT):
                exit_value = position * current['close'] * (1 - FEE_RATE)
                profit = exit_value - entry_price * position
                profit_pct = profit / (entry_price * position) * 100
                balance += exit_value
                trades.append({
                    'entry_time': entry_time,
                    'exit_time': current['timestamp'],
                    'entry_price': entry_price,
                    'exit_price': current['close'],
                    'profit': profit,
                    'profit_pct': profit_pct,
                    'reason': '止盈'
                })
                print(f"   ✅ [{current['timestamp']}] 止盈平仓 @ ${current['close']:.2f} | 盈亏：${profit:+.2f} ({profit_pct:+.2f}%) | 余额:${balance:.2f}")
                position = 0
            
            # 出场 4: RSI 超买平仓 (RSI > 75)
            elif current['rsi'] > 75:
                exit_value = position * current['close'] * (1 - FEE_RATE)
                profit = exit_value - entry_price * position
                profit_pct = profit / (entry_price * position) * 100
                balance += exit_value
                trades.append({
                    'entry_time': entry_time,
                    'exit_time': current['timestamp'],
                    'entry_price': entry_price,
                    'exit_price': current['close'],
                    'profit': profit,
                    'profit_pct': profit_pct,
                    'reason': 'RSI 超买'
                })
                print(f"   🟡 [{current['timestamp']}] RSI 超买平仓 @ ${current['close']:.2f} | 盈亏：${profit:+.2f} ({profit_pct:+.2f}%) | 余额:${balance:.2f}")
                position = 0
    
    # 如果还有持仓，按最后价格平仓
    if position > 0:
        last_price = df.iloc[-1]['close']
        balance += position * last_price
        profit = (last_price - entry_price) * position
        profit_pct = (last_price / entry_price - 1) * 100
        trades.append({
            'entry_time': entry_time,
            'exit_time': df.iloc[-1]['timestamp'],
            'entry_price': entry_price,
            'exit_price': last_price,
            'profit': profit,
            'profit_pct': profit_pct
        })
        print(f"   ⚪ 强制平仓 @ ${last_price:.2f}, 盈亏：${profit:+.2f} ({profit_pct:+.2f}%)")
    
    # 计算回测统计
    trades_df = pd.DataFrame(trades)
    total_trades = len(trades)
    win_trades = len(trades_df[trades_df['profit'] > 0]) if total_trades > 0 else 0
    win_rate = (win_trades / total_trades * 100) if total_trades > 0 else 0
    total_profit = trades_df['profit'].sum() if total_trades > 0 else 0
    avg_profit = trades_df['profit'].mean() if total_trades > 0 else 0
    max_profit = trades_df['profit'].max() if total_trades > 0 else 0
    max_loss = trades_df['profit'].min() if total_trades > 0 else 0
    
    # 计算最大回撤
    peak = initial_balance
    max_drawdown = 0
    running_balance = initial_balance
    
    for trade in trades:
        running_balance += trade['profit']
        if running_balance > peak:
            peak = running_balance
        drawdown = (peak - running_balance) / peak * 100
        if drawdown > max_drawdown:
            max_drawdown = drawdown
    
    final_balance = initial_balance + total_profit
    total_return = (final_balance / initial_balance - 1) * 100
    
    # 打印回测结果
    print(f"\n{'='*60}")
    print(f"📈 回测结果")
    print(f"{'='*60}")
    print(f"   总交易次数：{total_trades}")
    print(f"   盈利次数：{win_trades}")
    print(f"   亏损次数：{total_trades - win_trades}")
    print(f"   胜率：{win_rate:.2f}%")
    print(f"   总盈亏：${total_profit:+.2f}")
    print(f"   平均盈亏：${avg_profit:+.2f}")
    print(f"   最大单笔盈利：${max_profit:+.2f}")
    print(f"   最大单笔亏损：${max_loss:+.2f}")
    print(f"   总收益率：{total_return:+.2f}%")
    print(f"   最大回撤：{max_drawdown:.2f}%")
    print(f"   最终余额：${final_balance:,.2f}")
    print(f"{'='*60}\n")
    
    return {
        'initial_balance': initial_balance,
        'final_balance': final_balance,
        'total_return': total_return,
        'max_drawdown': max_drawdown,
        'total_trades': total_trades,
        'win_rate': win_rate,
        'trades': trades
    }


if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='Binance 交易系统 - 简化回测')
    parser.add_argument('--symbol', type=str, default='BTCUSDT', help='交易对')
    parser.add_argument('--days', type=int, default=30, help='回测天数')
    parser.add_argument('--interval', type=str, default='1h', help='K 线周期')
    
    args = parser.parse_args()
    
    print(f"\n{'='*60}")
    print(f"🚀 Binance 交易系统 - 历史回测")
    print(f"{'='*60}")
    print(f"   开始时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*60}")
    
    # 下载历史数据
    df = download_history_data(args.symbol, args.days, args.interval)
    
    if df.empty:
        print("❌ 无法获取数据，退出")
        sys.exit(1)
    
    # 保存数据
    os.makedirs('data', exist_ok=True)
    data_file = f"data/{args.symbol}_history_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    df.to_csv(data_file, index=False)
    print(f"\n💾 数据已保存：{data_file}")
    
    # 运行回测
    result = run_backtest(df, args.symbol)
    
    if result:
        print(f"✅ 回测完成!")
        
        # 保存回测结果
        result_file = f"backtest/result_{args.symbol}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        os.makedirs('backtest', exist_ok=True)
        with open(result_file, 'w') as f:
            f.write(f"Binance Trader 回测报告\n")
            f.write(f"{'='*60}\n")
            f.write(f"交易对：{args.symbol}\n")
            f.write(f"回测天数：{args.days}\n")
            f.write(f"K 线周期：{args.interval}\n")
            f.write(f"回测时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"{'='*60}\n\n")
            f.write(f"初始资金：${result['initial_balance']:,.2f}\n")
            f.write(f"最终余额：${result['final_balance']:,.2f}\n")
            f.write(f"总收益率：{result['total_return']:+.2f}%\n")
            f.write(f"最大回撤：{result['max_drawdown']:+.2f}%\n")
            f.write(f"总交易次数：{result['total_trades']}\n")
            f.write(f"胜率：{result['win_rate']:.2f}%\n")
