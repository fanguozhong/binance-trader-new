#!/usr/bin/env python3
"""
策略对比回测 - V1 vs V2
比较原策略和优化策略的表现
"""

import sys
import os
sys.path.insert(0, '/root/.openclaw/workspace/binance-trader-new')
os.chdir('/root/.openclaw/workspace/binance-trader-new')

from datetime import datetime
import pandas as pd
import numpy as np
from src.data.market_data import MarketData
from src.strategy.strategy import Strategy as StrategyV1
from src.strategy.strategy_v2 import StrategyV2

def run_comparison_backtest(symbol='BTCUSDT', days=30, interval='1h'):
    """运行策略对比回测"""
    
    print("\n" + "="*80)
    print("📊 策略对比回测 - V1 vs V2")
    print("="*80)
    
    # 下载数据
    print(f"\n📥 下载 {symbol} 历史数据 ({days}天)...")
    md = MarketData()
    klines_per_day = 24
    df = md.get_klines(symbol=symbol, interval=interval, limit=days * klines_per_day)
    
    if df is None or df.empty:
        print("❌ 数据获取失败")
        return
    
    df = df.rename(columns={
        'open_time': 'timestamp',
        'open': 'open', 'high': 'high',
        'low': 'low', 'close': 'close', 'volume': 'volume'
    })
    
    print(f"✅ 数据量：{len(df)} 条 K 线")
    print(f"   时间范围：{df['timestamp'].min()} 至 {df['timestamp'].max()}")
    
    # 初始化策略
    strategy_v1 = StrategyV1()
    strategy_v2 = StrategyV2()
    
    # 计算指标
    print("\n🔧 计算技术指标...")
    df_v1 = strategy_v1.calculate_indicators(df.copy())
    df_v2 = strategy_v2.calculate_indicators(df.copy())
    
    df_v1 = df_v1.dropna().reset_index(drop=True)
    df_v2 = df_v2.dropna().reset_index(drop=True)
    
    print(f"✅ 有效数据：{len(df_v1)} 条")
    
    # 运行回测
    def backtest_strategy(df, strategy, strategy_name):
        print(f"\n{'='*60}")
        print(f"🧪 回测：{strategy_name}")
        print(f"{'='*60}")
        
        initial_balance = 10000.0
        balance = initial_balance
        position = 0
        entry_price = 0
        trades = []
        win_count = 0
        loss_count = 0
        
        # 准备多时间框架数据 (这里简化为单一周期)
        data = {
            '1h': df,
            '4h': df,  # 简化处理
            '1d': df
        }
        
        for i in range(200, len(df) - 1):
            current_data = {k: v.iloc[:i+1] for k, v in data.items()}
            latest = df.iloc[i]
            
            signal = strategy.generate_signal(current_data)
            
            if position == 0:
                # 开仓信号
                if signal['signal'] in ['buy', 'strong_buy']:
                    position_size = balance * signal['position_size']
                    position = position_size / latest['close']
                    entry_price = latest['close']
                    stop_loss = signal.get('stop_loss')
                    take_profit = signal.get('take_profit')
                    
                    trades.append({
                        'entry_idx': i,
                        'entry_price': entry_price,
                        'entry_time': latest['timestamp'],
                        'signal': signal['signal'],
                        'stop_loss': stop_loss,
                        'take_profit': take_profit
                    })
            
            elif position > 0:
                # 检查止损止盈
                trade = trades[-1]
                stop_loss = trade.get('stop_loss')
                take_profit = trade.get('take_profit')
                
                # 强制平仓信号
                close_signal = False
                close_reason = ''
                
                if stop_loss and latest['close'] <= stop_loss:
                    close_signal = True
                    close_reason = '止损'
                elif take_profit and latest['close'] >= take_profit:
                    close_signal = True
                    close_reason = '止盈'
                elif signal['signal'] in ['sell', 'strong_sell']:
                    close_signal = True
                    close_reason = '信号反转'
                
                if close_signal:
                    exit_price = latest['close']
                    pnl = (exit_price - entry_price) * position
                    pnl_pct = (exit_price - entry_price) / entry_price * 100
                    
                    balance += pnl
                    
                    if pnl > 0:
                        win_count += 1
                    else:
                        loss_count += 1
                    
                    trade['exit_idx'] = i
                    trade['exit_price'] = exit_price
                    trade['exit_time'] = latest['timestamp']
                    trade['pnl'] = pnl
                    trade['pnl_pct'] = pnl_pct
                    trade['close_reason'] = close_reason
                    
                    print(f"   {'🟢' if pnl > 0 else '🔴'} [{latest['timestamp']}] {close_reason} "
                          f"@ ${exit_price:.2f} | 盈亏：${pnl:+.2f} ({pnl_pct:+.2f}%)")
                    
                    position = 0
        
        # 统计结果
        final_balance = balance
        total_return = (final_balance - initial_balance) / initial_balance * 100
        total_trades = win_count + loss_count
        win_rate = (win_count / total_trades * 100) if total_trades > 0 else 0
        
        print(f"\n{'='*60}")
        print(f"📈 回测结果 - {strategy_name}")
        print(f"{'='*60}")
        print(f"   初始资金：${initial_balance:,.2f}")
        print(f"   最终余额：${final_balance:,.2f}")
        print(f"   总收益率：{total_return:+.2f}%")
        print(f"   交易次数：{total_trades}")
        print(f"   胜率：{win_rate:.2f}% ({win_count}胜/{loss_count}负)")
        print(f"{'='*60}")
        
        return {
            'initial_balance': initial_balance,
            'final_balance': final_balance,
            'total_return': total_return,
            'total_trades': total_trades,
            'win_count': win_count,
            'loss_count': loss_count,
            'win_rate': win_rate,
            'trades': trades
        }
    
    # 运行两个策略的回测
    result_v1 = backtest_strategy(df_v1, strategy_v1, "Strategy V1 (原版)")
    result_v2 = backtest_strategy(df_v2, strategy_v2, "Strategy V2 (优化版)")
    
    # 对比分析
    print(f"\n{'='*80}")
    print("📊 策略对比分析")
    print(f"{'='*80}")
    
    metrics = [
        ('总收益率', f"{result_v1['total_return']:+.2f}%", f"{result_v2['total_return']:+.2f}%",
         f"{result_v2['total_return'] - result_v1['total_return']:+.2f}%"),
        ('胜率', f"{result_v1['win_rate']:.2f}%", f"{result_v2['win_rate']:.2f}%",
         f"{result_v2['win_rate'] - result_v1['win_rate']:+.2f}%"),
        ('交易次数', f"{result_v1['total_trades']}", f"{result_v2['total_trades']}",
         f"{result_v2['total_trades'] - result_v1['total_trades']:+d}"),
        ('最终余额', f"${result_v1['final_balance']:,.2f}", f"${result_v2['final_balance']:,.2f}",
         f"${result_v2['final_balance'] - result_v1['final_balance']:+,.2f}"),
    ]
    
    print(f"\n{'指标':<15} {'V1 原版':<18} {'V2 优化版':<18} {'差异':<15}")
    print("-" * 80)
    for metric_name, v1_val, v2_val, diff in metrics:
        print(f"{metric_name:<15} {v1_val:<18} {v2_val:<18} {diff:<15}")
    
    # 优势判断
    print(f"\n{'='*80}")
    if result_v2['total_return'] > result_v1['total_return']:
        print("✅ 优化版策略表现更优!")
    else:
        print("⚠️  原版策略表现更优，需要进一步优化")
    
    if result_v2['win_rate'] > result_v1['win_rate']:
        print("✅ 优化版胜率更高")
    else:
        print("⚠️  原版胜率更高")
    
    print(f"{'='*80}\n")
    
    # 保存结果
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"backtest/comparison_{timestamp}.txt"
    
    with open(filename, 'w') as f:
        f.write("策略对比回测报告\n")
        f.write("="*80 + "\n\n")
        f.write(f"回测时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"交易对：{symbol}\n")
        f.write(f"周期：{interval}\n")
        f.write(f"天数：{days}\n\n")
        
        f.write("V1 原版策略:\n")
        f.write(f"  收益率：{result_v1['total_return']:+.2f}%\n")
        f.write(f"  胜率：{result_v1['win_rate']:.2f}%\n")
        f.write(f"  交易次数：{result_v1['total_trades']}\n\n")
        
        f.write("V2 优化版策略:\n")
        f.write(f"  收益率：{result_v2['total_return']:+.2f}%\n")
        f.write(f"  胜率：{result_v2['win_rate']:.2f}%\n")
        f.write(f"  交易次数：{result_v2['total_trades']}\n\n")
        
        f.write("对比分析:\n")
        for metric_name, v1_val, v2_val, diff in metrics:
            f.write(f"  {metric_name}: {v1_val} → {v2_val} ({diff})\n")
    
    print(f"💾 报告已保存：{filename}\n")


if __name__ == '__main__':
    try:
        run_comparison_backtest()
    except KeyboardInterrupt:
        print("\n❌ 用户中断")
    except Exception as e:
        print(f"\n❌ 回测失败：{e}")
        import traceback
        traceback.print_exc()
