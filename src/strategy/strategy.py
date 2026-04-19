"""
交易策略模块
功能：
- 技术指标计算
- 交易信号生成
- 多时间框架分析
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional
import logging

logger = logging.getLogger(__name__)

class Strategy:
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.indicators = {}
    
    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算技术指标"""
        data = df.copy()
        
        # 移动平均线
        data['ma_20'] = data['close'].rolling(window=20).mean()
        data['ma_50'] = data['close'].rolling(window=50).mean()
        data['ma_200'] = data['close'].rolling(window=200).mean()
        
        # 指数移动平均线
        data['ema_12'] = data['close'].ewm(span=12).mean()
        data['ema_26'] = data['close'].ewm(span=26).mean()
        
        # MACD
        data['macd'] = data['ema_12'] - data['ema_26']
        data['macd_signal'] = data['macd'].ewm(span=9).mean()
        data['macd_hist'] = data['macd'] - data['macd_signal']
        
        # RSI
        delta = data['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / loss
        data['rsi'] = 100 - (100 / (1 + rs))
        
        # 布林带
        data['bb_mid'] = data['close'].rolling(window=20).mean()
        bb_std = data['close'].rolling(window=20).std()
        data['bb_upper'] = data['bb_mid'] + (bb_std * 2)
        data['bb_lower'] = data['bb_mid'] - (bb_std * 2)
        
        # ATR
        high_low = data['high'] - data['low']
        high_close = np.abs(data['high'] - data['close'].shift())
        low_close = np.abs(data['low'] - data['close'].shift())
        ranges = pd.concat([high_low, high_close, low_close], axis=1)
        data['true_range'] = np.max(ranges, axis=1)
        data['atr'] = data['true_range'].rolling(window=14).mean()
        
        # 成交量指标
        data['volume_ma'] = data['volume'].rolling(window=20).mean()
        data['volume_ratio'] = data['volume'] / data['volume_ma']
        
        return data
    
    def generate_signal(self, data: Dict[str, pd.DataFrame], sentiment_data: Optional[List] = None) -> Dict:
        """
        生成交易信号（优化版 - 减少虚假信号）
        
        改进点：
        1. 更高的信号阈值（避免噪音）
        2. 需要多时间框架确认
        3. 需要趋势方向一致
        4. 添加成交量确认
        5. 信号需要持续确认（非仅一次交叉）
        
        Args:
            data: 多时间框架数据 {'1h': df_1h, '4h': df_4h, '1d': df_1d}
            sentiment_data: 情绪分析数据
        
        Returns:
            交易信号字典
        """
        try:
            # 默认信号
            signal = {
                'signal': 'hold',
                'confidence': 0.5,
                'reasons': [],
                'position_size': 0.1,
                'stop_loss': None,
                'take_profit': None
            }
            
            # 获取数据
            df_1h = data.get('1h', pd.DataFrame())
            df_4h = data.get('4h', pd.DataFrame())
            df_1d = data.get('4h', pd.DataFrame())
            
            if df_1h.empty or len(df_1h) < 200:
                signal['reasons'].append('数据不足')
                return signal
            
            latest = df_1h.iloc[-1]
            prev = df_1h.iloc[-2]
            prev2 = df_1h.iloc[-3] if len(df_1h) >= 3 else prev
            
            # ========== 趋势判断 ==========
            trend_score = 0
            buy_signals = 0
            sell_signals = 0
            
            # 1. 价格与 MA200 关系 (基础趋势)
            if latest['close'] > latest['ma_200']:
                trend_score += 1
                buy_signals += 1
            elif latest['close'] < latest['ma_200']:
                trend_score -= 1
                sell_signals += 1
            
            # 2. 均线多头排列 (看涨) / 空头排列 (看跌)
            if latest['ma_20'] > latest['ma_50'] > latest['ma_200']:
                trend_score += 2
                buy_signals += 2
                signal['reasons'].append('均线多头排列')
            elif latest['ma_20'] < latest['ma_50'] < latest['ma_200']:
                trend_score -= 2
                sell_signals += 2
                signal['reasons'].append('均线空头排列')
            
            # 3. MACD 信号 (需要持续确认，不只是一次交叉)
            macd_bullish = latest['macd'] > latest['macd_signal']
            macd_prev_bullish = prev['macd'] > prev['macd_signal']
            macd_prev2_bullish = prev2['macd'] > prev2['macd_signal'] if len(df_1h) >= 3 else macd_prev_bullish
            
            if macd_bullish and macd_prev_bullish:  # 持续在零轴上方
                trend_score += 1
                buy_signals += 1
                if macd_prev_bullish and not macd_prev2_bullish:  # 刚金叉
                    signal['reasons'].append('MACD金叉确认')
            elif not macd_bullish and not macd_prev_bullish:  # 持续在零轴下方
                trend_score -= 1
                sell_signals += 1
                if not macd_prev_bullish and macd_prev2_bullish:  # 刚死叉
                    signal['reasons'].append('MACD死叉确认')
            
            # 4. RSI 信号 (只在超卖/超买区域且与趋势一致时有效)
            rsi = latest['rsi']
            if rsi < 35:  # 提高超卖阈值到35
                trend_score += 1
                buy_signals += 1
                signal['reasons'].append(f'RSI超卖({rsi:.1f})')
            elif rsi > 65:  # 提高超买阈值到65
                trend_score -= 1
                sell_signals += 1
                signal['reasons'].append(f'RSI超买({rsi:.1f})')
            
            # 5. 布林带信号
            bb_position = (latest['close'] - latest['bb_lower']) / (latest['bb_upper'] - latest['bb_lower'])
            if bb_position < 0.15:  # 接近下轨
                trend_score += 1
                buy_signals += 1
                signal['reasons'].append('布林带超卖')
            elif bb_position > 0.85:  # 接近上轨
                trend_score -= 1
                sell_signals += 1
                signal['reasons'].append('布林带超买')
            
            # 6. 成交量确认 (成交量放大确认趋势)
            volume_ratio = latest.get('volume_ratio', 1)
            if volume_ratio > 1.3:  # 成交量明显放大
                signal['reasons'].append(f'成交量放大({volume_ratio:.1f}x)')
                if buy_signals > sell_signals:
                    trend_score += 0.5
                elif sell_signals > buy_signals:
                    trend_score -= 0.5
            
            # ========== 多时间框架确认 ==========
            multi_timeframe_confirm = 0
            
            # 4H 周期确认
            if not df_4h.empty and len(df_4h) >= 50:
                latest_4h = df_4h.iloc[-1]
                if latest_4h['close'] > latest_4h['ma_200'] and latest['close'] > latest['ma_200']:
                    multi_timeframe_confirm += 1
                    signal['reasons'].append('4H周期确认上涨')
                elif latest_4h['close'] < latest_4h['ma_200'] and latest['close'] < latest['ma_200']:
                    multi_timeframe_confirm -= 1
                    signal['reasons'].append('4H周期确认下跌')
            
            # 日线周期确认
            if not df_1d.empty and len(df_1d) >= 30:
                latest_1d = df_1d.iloc[-1]
                if latest_1d['close'] > latest_1d['ma_200'] and latest['close'] > latest['ma_200']:
                    multi_timeframe_confirm += 2  # 日线权重更高
                    signal['reasons'].append('日线周期确认上涨')
                elif latest_1d['close'] < latest_1d['ma_200'] and latest['close'] < latest['ma_200']:
                    multi_timeframe_confirm -= 2
                    signal['reasons'].append('日线周期确认下跌')
            
            # ========== 情绪分析 ==========
            if sentiment_data:
                sentiment_score = self._analyze_sentiment(sentiment_data)
                trend_score += sentiment_score
            
            # ========== 生成最终信号 ==========
            # 更严格的阈值
            strong_threshold = 4  # 强信号需要 4 分
            normal_threshold = 2  # 普通信号需要 2 分
            
            # 多时间框架不确认时提高阈值
            effective_threshold = strong_threshold if abs(multi_timeframe_confirm) >= 2 else strong_threshold + 1
            normal_effective = normal_threshold if abs(multi_timeframe_confirm) >= 1 else normal_threshold + 1
            
            # 买单需要趋势向上 + 足够多的买入信号
            if trend_score >= effective_threshold and buy_signals >= 3:
                signal['signal'] = 'strong_buy'
                signal['confidence'] = min(0.9, 0.5 + trend_score * 0.08)
                signal['position_size'] = 0.25
            elif trend_score >= normal_effective and buy_signals >= 2:
                signal['signal'] = 'buy'
                signal['confidence'] = min(0.7, 0.5 + trend_score * 0.08)
                signal['position_size'] = 0.15
            elif trend_score <= -effective_threshold and sell_signals >= 3:
                signal['signal'] = 'strong_sell'
                signal['confidence'] = min(0.9, 0.5 + abs(trend_score) * 0.08)
                signal['position_size'] = 0.25
            elif trend_score <= -normal_effective and sell_signals >= 2:
                signal['signal'] = 'sell'
                signal['confidence'] = min(0.7, 0.5 + abs(trend_score) * 0.08)
                signal['position_size'] = 0.15
            else:
                signal['signal'] = 'hold'
                signal['confidence'] = 0.5
                signal['position_size'] = 0.0  # hold 时不开仓
            
            # 设置止损和止盈
            signal['stop_loss'] = self._calculate_stop_loss(latest, signal['signal'])
            signal['take_profit'] = self._calculate_take_profit(latest, signal['signal'])
            
            # 添加调试信息
            signal['debug'] = {
                'trend_score': trend_score,
                'buy_signals': buy_signals,
                'sell_signals': sell_signals,
                'multi_tf_confirm': multi_timeframe_confirm,
                'rsi': rsi,
                'volume_ratio': volume_ratio
            }
            
            return signal
            
        except Exception as e:
            logger.error(f"生成信号失败: {e}")
            signal['reasons'].append(f'计算错误: {str(e)}')
            return signal
    
    def _analyze_sentiment(self, sentiment_data: List) -> float:
        """分析情绪数据"""
        if not sentiment_data:
            return 0
        
        # 计算平均情绪分数
        scores = []
        for item in sentiment_data:
            try:
                score = float(item.get('sentiment', '3'))
                # 转换为趋势分数：1=+2, 2=+1, 3=0, 4=-1, 5=-2
                if score == 1:
                    scores.append(2)
                elif score == 2:
                    scores.append(1)
                elif score == 4:
                    scores.append(-1)
                elif score == 5:
                    scores.append(-2)
                else:
                    scores.append(0)
            except:
                continue
        
        if scores:
            avg_score = sum(scores) / len(scores)
            return avg_score
        else:
            return 0
    
    def _calculate_stop_loss(self, latest, signal: str) -> float:
        """计算止损价格"""
        if signal in ['strong_buy', 'buy']:
            # 基于ATR的止损
            atr = latest['atr']
            return latest['close'] - (atr * 2)
        elif signal in ['strong_sell', 'sell']:
            atr = latest['atr']
            return latest['close'] + (atr * 2)
        else:
            return None
    
    def _calculate_take_profit(self, latest, signal: str) -> float:
        """计算止盈价格"""
        if signal in ['strong_buy', 'buy']:
            atr = latest['atr']
            return latest['close'] + (atr * 4)
        elif signal in ['strong_sell', 'sell']:
            atr = latest['atr']
            return latest['close'] - (atr * 4)
        else:
            return None