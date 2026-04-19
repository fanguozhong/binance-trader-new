"""
市场数据采集模块
功能：
- 从 Binance API 获取实时行情
- 获取 K 线数据
- 获取交易对信息
- 情绪分析数据采集
"""

import requests
import pandas as pd
from datetime import datetime, timedelta
import time
import logging
import json

logger = logging.getLogger(__name__)

class MarketData:
    def __init__(self, api_key=None, testnet=False):
        self.api_key = api_key
        self.testnet = testnet
        
        if testnet:
            self.base_url = "https://testnet.binancefuture.com/api/v3"
            self.futures_url = "https://testnet.binancefuture.com/fapi/v1"
        else:
            self.base_url = "https://api.binance.com/api/v3"
            self.futures_url = "https://fapi.binance.com/fapi/v1"
        
    def get_symbol_info(self, symbol='BTCUSDT'):
        """获取交易对信息"""
        try:
            url = f"{self.futures_url}/exchangeInfo"
            response = requests.get(url)
            data = response.json()
            
            for sym in data['symbols']:
                if sym['symbol'] == symbol:
                    return sym
            
            logger.warning(f"未找到交易对：{symbol}")
            return None
            
        except Exception as e:
            logger.error(f"获取交易对信息失败：{e}")
            return None
    
    def get_klines(self, symbol='BTCUSDT', interval='1h', limit=100):
        """获取 K 线数据"""
        try:
            url = f"{self.futures_url}/klines"
            params = {
                'symbol': symbol,
                'interval': interval,
                'limit': limit
            }
            
            response = requests.get(url, params=params)
            data = response.json()
            
            # 转换为 DataFrame
            df = pd.DataFrame(data, columns=[
                'open_time', 'open', 'high', 'low', 'close', 'volume',
                'close_time', 'quote_asset_volume', 'number_of_trades',
                'taker_buy_base_asset_volume', 'taker_buy_quote_asset_volume', 'ignore'
            ])
            
            # 转换时间戳
            df['open_time'] = pd.to_datetime(df['open_time'], unit='ms')
            df['close_time'] = pd.to_datetime(df['close_time'], unit='ms')
            
            # 转换数值类型
            numeric_columns = ['open', 'high', 'low', 'close', 'volume']
            for col in numeric_columns:
                df[col] = pd.to_numeric(df[col])
                
            return df
            
        except Exception as e:
            logger.error(f"获取 K 线数据失败：{e}")
            return None
    
    def get_ticker(self, symbol='BTCUSDT'):
        """获取实时行情"""
        try:
            url = f"{self.futures_url}/ticker/24hr"
            params = {'symbol': symbol}
            
            response = requests.get(url, params=params)
            data = response.json()
            
            return data
            
        except Exception as e:
            logger.error(f"获取实时行情失败：{e}")
            return None
    
    def get_funding_rate(self, symbol='BTCUSDT'):
        """获取资金费率"""
        try:
            url = f"{self.futures_url}/premiumIndex"
            params = {'symbol': symbol}
            
            response = requests.get(url, params=params)
            data = response.json()
            
            return data
            
        except Exception as e:
            logger.error(f"获取资金费率失败：{e}")
            return None
    
    def scrape_crypto_news(self, query='bitcoin', limit=50):
        """
        获取加密货币相关新闻（已切换为技术指标模式）
        
        由于 Twitter/外部新闻 API 存在 SSL 或认证问题，
        现在直接使用技术指标作为市场情绪的主要来源。
        
        Returns:
            list: 空列表，信号生成将依赖技术指标
        """
        logger.info("📊 使用技术指标作为市场情绪来源（外部新闻 API 不可用）")
        return []
    
    def get_sentiment_analysis(self, texts, market_data=None):
        """
        情绪分析（使用外部 API + 技术指标备选）
        
        Args:
            texts: 新闻文本列表
            market_data: 可选的技术指标数据，用于备选情绪判断
        
        Returns:
            list: 情绪分析结果
        """
        if not texts:
            # 无文本时，使用技术指标作为备选
            if market_data is not None and not market_data.empty:
                logger.info("📊 无新闻数据，使用技术指标计算情绪")
                return self._get_technical_sentiment(market_data)
            logger.info("📊 无新闻数据也无技术指标，返回中性情绪")
            return [{'text': '', 'sentiment': '3', 'confidence': 0.5, 'source': 'none'}]
        
        try:
            # 使用您配置的 AI 模型 API
            api_url = "https://aigw-gzgy2.cucloud.cn:8443/v1/chat/completions"
            
            # 合并文本
            combined_text = " | ".join([t[:200] for t in texts[:5]])  # 限制长度
            
            payload = {
                "model": "qwen-plus",
                "messages": [
                    {"role": "system", "content": "你是一个专业的金融情绪分析 AI，分析以下加密货币新闻的情绪倾向。只返回一个数字：1=极度看涨，2=看涨，3=中性，4=看跌，5=极度看跌"},
                    {"role": "user", "content": combined_text}
                ],
                "temperature": 0.1
            }
            
            response = requests.post(
                api_url,
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=30
            )
            
            if response.status_code == 200:
                sentiment_score = response.json()['choices'][0]['message']['content'].strip()
                # 提取数字
                import re
                match = re.search(r'\d', sentiment_score)
                if match:
                    sentiment_score = match.group()
                
                results = [{
                    'text': combined_text[:100],
                    'sentiment': sentiment_score,
                    'confidence': 0.8,
                    'source': 'ai_api'
                }]
                logger.info(f"📊 AI 情绪分析结果: {sentiment_score}")
                return results
            else:
                logger.warning(f"⚠️ AI API 错误: {response.status_code}，使用技术指标")
                if market_data is not None and not market_data.empty:
                    return self._get_technical_sentiment(market_data)
                return [{'text': '', 'sentiment': '3', 'confidence': 0.5, 'source': 'api_error'}]
            
        except Exception as e:
            logger.warning(f"⚠️ 情绪分析失败: {e}，使用技术指标备选")
            if market_data is not None and not market_data.empty:
                return self._get_technical_sentiment(market_data)
            return [{'text': '', 'sentiment': '3', 'confidence': 0.5, 'error': str(e), 'source': 'error'}]

    def _get_technical_sentiment(self, df):
        """
        基于技术指标计算市场情绪
        
        Args:
            df: K线数据 DataFrame，包含 RSI, MACD 等指标
        
        Returns:
            list: 技术指标情绪评分
        """
        try:
            if df.empty or len(df) < 2:
                return [{'text': '技术指标数据不足', 'sentiment': '3', 'confidence': 0.5, 'source': 'technical'}]
            
            latest = df.iloc[-1]
            prev = df.iloc[-2]
            
            sentiment_scores = []
            
            # RSI 情绪
            rsi = latest.get('rsi', 50)
            if rsi < 30:
                rsi_sentiment = '1'  # 超卖，看涨
            elif rsi > 70:
                rsi_sentiment = '4'  # 超买，看跌
            else:
                rsi_sentiment = '3'  # 中性
            
            # MACD 情绪
            macd = latest.get('macd', 0)
            macd_signal = latest.get('macd_signal', 0)
            if macd > macd_signal and prev.get('macd', 0) <= prev.get('macd_signal', 0):
                macd_sentiment = '2'  # 金叉，看涨
            elif macd < macd_signal and prev.get('macd', 0) >= prev.get('macd_signal', 0):
                macd_sentiment = '4'  # 死叉，看跌
            else:
                macd_sentiment = '3'  # 中性
            
            # 布林带情绪
            close = latest.get('close', 0)
            bb_upper = latest.get('bb_upper', close * 1.05)
            bb_lower = latest.get('bb_lower', close * 0.95)
            if close <= bb_lower:
                bb_sentiment = '1'  # 触及下轨，超卖
            elif close >= bb_upper:
                bb_sentiment = '4'  # 触及上轨，超买
            else:
                bb_sentiment = '3'
            
            # 综合评分
            scores = [int(rsi_sentiment), int(macd_sentiment), int(bb_sentiment)]
            avg_score = sum(scores) / len(scores)
            
            # 转换为 sentiment 格式
            if avg_score <= 1.5:
                final_sentiment = '1'  # 极度看涨
            elif avg_score <= 2.5:
                final_sentiment = '2'  # 看涨
            elif avg_score <= 3.5:
                final_sentiment = '3'  # 中性
            elif avg_score <= 4.5:
                final_sentiment = '4'  # 看跌
            else:
                final_sentiment = '5'  # 极度看跌
            
            result = [{
                'text': f'RSI:{rsi:.1f} MACD:{"金叉" if macd > macd_signal else "死叉"}',
                'sentiment': final_sentiment,
                'confidence': 0.6,  # 技术指标置信度较低
                'source': 'technical',
                'rsi': rsi,
                'macd': float(macd),
                'bb_position': 'lower' if close <= bb_lower else ('upper' if close >= bb_upper else 'middle')
            }]
            
            logger.info(f"📊 技术指标情绪: RSI={rsi:.1f}, MACD={'金叉' if macd > macd_signal else '死叉'}, 最终情绪={final_sentiment}")
            return result
            
        except Exception as e:
            logger.error(f"技术指标情绪计算失败: {e}")
            return [{'text': '', 'sentiment': '3', 'confidence': 0.5, 'error': str(e), 'source': 'technical_error'}]
    
    def get_market_summary(self, symbol='BTCUSDT'):
        """获取市场综合信息"""
        summary = {
            'symbol': symbol,
            'timestamp': datetime.now().isoformat(),
            'ticker': self.get_ticker(symbol),
            'funding_rate': self.get_funding_rate(symbol),
            'klines_1h': self.get_klines(symbol, '1h', 50),
            'klines_4h': self.get_klines(symbol, '4h', 50),
            'klines_1d': self.get_klines(symbol, '1d', 30)
        }
        
        return summary
