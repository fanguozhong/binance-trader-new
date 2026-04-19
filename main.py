"""
主程序入口
"""

import sys
import os
import time
import logging
from datetime import datetime
import json
import pandas as pd

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 导入模块
from config.config import Config
from src import MarketData, Strategy, RiskManager, Trader

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(f"logs/trading_{datetime.now().strftime('%Y%m%d')}.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def main():
    """主函数"""
    logger.info("🚀 启动 Binance Trader 系统")
    
    try:
        # 加载配置
        config = Config.from_env()
        logger.info(f"加载配置: 交易对={config.symbol}, 杠杆={config.leverage}, 测试模式={config.test_mode}")
        
        # 检测是否使用测试网
        use_testnet = os.getenv('BINANCE_TESTNET', 'false').lower() == 'true'
        logger.info(f"🌐 使用测试网：{use_testnet}")
        
        # 初始化模块
        market_data = MarketData(testnet=use_testnet)
        strategy = Strategy()
        risk_manager = RiskManager(
            config={
                'daily_loss_limit': config.daily_loss_limit,
                'max_position_size': config.max_position_size,
                'max_risk_per_trade': config.max_risk_per_trade
            }
        )
        trader = Trader(
            client=None,  # 这里需要实际的Binance客户端
            symbol=config.symbol,
            leverage=config.leverage,
            test_mode=config.test_mode,
            webhook_url=config.webhook_url
        )
        
        logger.info("✅ 模块初始化完成")
        
        # 主循环
        while True:
            try:
                logger.info("🔄 开始新交易循环")
                
                # 1. 获取市场数据
                logger.info("📊 获取市场数据...")
                data_1h = market_data.get_klines(config.symbol, '1h', 200)
                data_4h = market_data.get_klines(config.symbol, '4h', 50)
                data_1d = market_data.get_klines(config.symbol, '1d', 30)
                
                if data_1h is None or len(data_1h) < 100:
                    logger.error("数据获取失败或数据不足，等待重试...")
                    time.sleep(60)
                    continue
                
                # 计算技术指标
                data_1h = strategy.calculate_indicators(data_1h)
                data_4h = strategy.calculate_indicators(data_4h) if data_4h is not None else pd.DataFrame()
                data_1d = strategy.calculate_indicators(data_1d) if data_1d is not None else pd.DataFrame()
                
                # 2. 获取情绪分析数据
                logger.info("💭 获取情绪分析数据...")
                tweets = market_data.scrape_crypto_news('BTC,ETH,SOL', 20)
                tweet_texts = [tweet['content'] for tweet in tweets[:5]] if tweets else []
                
                # 传递 1h 数据用于技术指标备选
                sentiment_data = market_data.get_sentiment_analysis(tweet_texts, market_data=data_1h)
                
                # 3. 生成交易信号
                logger.info("🎯 生成交易信号...")
                market_data_dict = {
                    '1h': data_1h,
                    '4h': data_4h,
                    '1d': data_1d
                }
                signal = strategy.generate_signal(market_data_dict, sentiment_data)
                
                logger.info(f"信号: {signal['signal']}, 置信度: {signal['confidence']:.2f}")
                
                # 4. 风险管理检查
                logger.info("🛡️ 风险管理检查...")
                
                # 检查每日亏损限制
                if not risk_manager.check_daily_loss_limit():
                    logger.warning("⚠️ 已超过每日亏损限制，暂停交易")
                    time.sleep(300)  # 等待5分钟
                    continue
                
                # 5. 检查当前持仓状态
                logger.info("📊 检查当前持仓状态...")
                current_position = trader.get_position()
                has_pos = current_position['amount'] > 0
                current_side = current_position['side']
                
                # 6. 执行交易逻辑
                should_trade = False
                trade_action = None  # 'OPEN_LONG', 'OPEN_SHORT', 'CLOSE_LONG', 'CLOSE_SHORT'
                
                if signal['signal'] in ['strong_buy', 'buy']:
                    if not has_pos:
                        # 无持仓，可以开多
                        trade_action = 'OPEN_LONG'
                        should_trade = True
                    elif current_side == 'SHORT':
                        # 有空仓，平空并开多
                        trade_action = 'CLOSE_SHORT'
                        should_trade = True
                    else:
                        logger.info(f"📊 已有LONG持仓({current_position['amount']}), 跳过买入信号")
                        
                elif signal['signal'] in ['strong_sell', 'sell']:
                    if not has_pos:
                        # 无持仓，可以开空
                        trade_action = 'OPEN_SHORT'
                        should_trade = True
                    elif current_side == 'LONG':
                        # 有多仓，平多并开空
                        trade_action = 'CLOSE_LONG'
                        should_trade = True
                    else:
                        logger.info(f"📊 已有SHORT持仓({current_position['amount']}), 跳过卖出信号")
                
                # 执行交易
                if should_trade and trade_action:
                    logger.info(f"📈 执行交易: {trade_action}")
                    
                    latest_price = data_1h['close'].iloc[-1]
                    
                    if trade_action in ['OPEN_LONG', 'OPEN_SHORT']:
                        # 开仓
                        position_size = risk_manager.calculate_position_size(
                            signal, 
                            latest_price, 
                            signal['stop_loss']
                        )
                        
                        if position_size > 0:
                            order_type = 'limit' if signal['signal'] in ['strong_buy', 'strong_sell'] else 'market'
                            price = signal['stop_loss'] if order_type == 'limit' else None
                            
                            order = trader.place_order(
                                signal=signal['signal'],
                                amount=position_size,
                                order_type=order_type,
                                price=price
                            )
                            
                            if order:
                                if signal['take_profit'] and signal['stop_loss']:
                                    trader.set_stop_loss_take_profit(
                                        order_id=order['orderId'],
                                        entry_price=latest_price,
                                        side='BUY' if trade_action == 'OPEN_LONG' else 'SELL',
                                        sl_percent=2,
                                        tp_percent=4
                                    )
                        else:
                            logger.warning("计算仓位为0，不执行交易")
                            
                    elif trade_action in ['CLOSE_LONG', 'CLOSE_SHORT']:
                        # 平仓
                        logger.info(f"😐 平仓了结: {trade_action}")
                        trader.close_position()
                else:
                    logger.info("📊 无持仓变化，保持观望")
                
                # 6. 等待下一次循环
                logger.info("💤 等待下一次循环...")
                time.sleep(300)  # 5分钟
                
            except Exception as e:
                logger.error(f"交易循环错误: {e}")
                time.sleep(60)  # 出错后等待1分钟
                
    except KeyboardInterrupt:
        logger.info("👋 系统被用户中断")
    except Exception as e:
        logger.critical(f"系统致命错误: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()