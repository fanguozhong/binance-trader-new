"""
交易策略模块 v2 - 优化版
功能:
- 动态 RSI 阈值 (根据波动率调整)
- ADX 趋势强度过滤
- 智能止损止盈 (根据市场状态)
- 市场环境识别
- 多时间框架动态权重
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple
import logging

logger = logging.getLogger(__name__)


class StrategyV2:
    """优化版交易策略"""
    
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.indicators = {}
        
        # 可配置的参数
        self.params = {
            # RSI 动态调整
            'rsi_base_oversold': 30,
            'rsi_base_overbought': 70,
            'volatility_adjustment': True,
            
            # ADX 趋势强度
            'adx_trend_threshold': 25,
            'adx_strong_trend': 40,
            
            # 信号阈值
            'signal_threshold_buy': 4,
            'signal_threshold_sell': -4,
            
            # 多时间框架权重
            'weight_1h': 0.3,
            'weight_4h': 0.4,
            'weight_1d': 0.3,
            
            # 仓位管理
            'base_position_size': 0.2,
            'high_confidence_size': 0.3,
            
            # 止损止盈
            'atr_stop_multiplier': 2.0,
            'atr_tp_multiplier': 4.0,
        }
        
        # 允许覆盖默认参数
        if config:
            self.params.update(config)
    
    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算技术指标 - 增加 ADX 和更多工具"""
        data = df.copy()
        
        # === 基础指标 ===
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
        data['bb_width'] = (data['bb_upper'] - data['bb_lower']) / data['bb_mid']  # 带宽
        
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
        data['volume_trend'] = data['volume_ratio'].rolling(3).mean()  # 成交量趋势
        
        # === 新增指标 ===
        # ADX (趋势强度)
        data = self._calculate_adx(data)
        
        # 波动率 (用于动态调整 RSI 阈值)
        data['volatility'] = data['close'].pct_change().rolling(20).std()
        
        # 动量指标
        data['momentum'] = data['close'] - data['close'].shift(10)
        data['momentum_rate'] = data['momentum'] / data['close'].shift(10)
        
        # 价格位置 (相对于布林带)
        data['bb_position'] = (data['close'] - data['bb_lower']) / (data['bb_upper'] - data['bb_lower'])
        
        return data
    
    def _calculate_adx(self, df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
        """计算 ADX 趋势强度指标"""
        data = df.copy()
        
        # 计算 +DM 和 -DM
        high_diff = data['high'].diff()
        low_diff = -data['low'].diff()
        
        plus_dm = np.where((high_diff > low_diff) & (high_diff > 0), high_diff, 0)
        minus_dm = np.where((low_diff > high_diff) & (low_diff > 0), low_diff, 0)
        
        # 计算 +DI 和 -DI
        tr = data['true_range'] if 'true_range' in data.columns else data['high'] - data['low']
        atr = pd.Series(tr).rolling(period).mean()
        
        plus_di = 100 * pd.Series(plus_dm).rolling(period).mean() / atr
        minus_di = 100 * pd.Series(minus_dm).rolling(period).mean() / atr
        
        # 计算 DX 和 ADX
        dx = 100 * np.abs(plus_di - minus_di) / (plus_di + minus_di)
        data['adx'] = dx.rolling(period).mean()
        data['plus_di'] = plus_di
        data['minus_di'] = minus_di
        
        return data
    
    def _classify_market_regime(self, df: pd.DataFrame) -> str:
        """识别市场环境"""
        if len(df) < 50:
            return 'unknown'
        
        latest = df.iloc[-1]
        
        # 趋势强度
        adx = latest.get('adx', 20)
        
        # 价格位置
        price_vs_ma200 = (latest['close'] - latest['ma_200']) / latest['ma_200'] if 'ma_200' in latest else 0
        ma_alignment = 1 if (latest['ma_20'] > latest['ma_50'] > latest['ma_200']) else (-1 if latest['ma_20'] < latest['ma_50'] < latest['ma_200'] else 0)
        
        # 波动率
        volatility = latest.get('volatility', 0.02)
        
        # 分类逻辑
        if adx < 20:
            return 'ranging'  # 震荡市
        elif adx > 40 and ma_alignment > 0:
            return 'trending_up'  # 强上涨趋势
        elif adx > 40 and ma_alignment < 0:
            return 'trending_down'  # 强下跌趋势
        elif adx > 25 and price_vs_ma200 > 0.05:
            return 'trending_up'
        elif adx > 25 and price_vs_ma200 < -0.05:
            return 'trending_down'
        else:
            return 'transitioning'  # 过渡期
    
    def _get_dynamic_rsi_thresholds(self, volatility: float) -> Tuple[float, float]:
        """根据波动率动态调整 RSI 阈值"""
        if not self.params['volatility_adjustment']:
            return self.params['rsi_base_oversold'], self.params['rsi_base_overbought']
        
        # 波动率高时，调整阈值避免频繁信号
        adjustment = volatility * 100  # 调整系数
        
        oversold = self.params['rsi_base_oversold'] - adjustment
        overbought = self.params['rsi_base_overbought'] + adjustment
        
        # 限制阈值范围
        oversold = max(20, min(40, oversold))
        overbought = max(60, min(80, overbought))
        
        return oversold, overbought
    
    def _calculate_stop_loss_tp(self, latest: pd.Series, signal: str, market_regime: str) -> Tuple[Optional[float], Optional[float]]:
        """智能止损止盈计算"""
        atr = latest['atr']
        close = latest['close']
        
        # 根据市场状态调整倍数
        if market_regime in ['trending_up', 'trending_down']:
            # 趋势市：收紧��损，放宽止盈
            stop_mult = 1.5
            tp_mult = 5.0
        elif market_regime == 'ranging':
            # 震荡市：放宽止损，收紧止盈
            stop_mult = 2.5
            tp_mult = 2.5
        else:
            stop_mult = self.params['atr_stop_multiplier']
            tp_mult = self.params['atr_tp_multiplier']
        
        if signal in ['strong_buy', 'buy']:
            stop_loss = close - (atr * stop_mult)
            take_profit = close + (atr * tp_mult)
        elif signal in ['strong_sell', 'sell']:
            stop_loss = close + (atr * stop_mult)
            take_profit = close - (atr * tp_mult)
        else:
            stop_loss = None
            take_profit = None
        
        return stop_loss, take_profit
    
    def generate_signal(self, data: Dict[str, pd.DataFrame], sentiment_data: Optional[List] = None) -> Dict:
        """
        生成交易信号 - 优化版
        
        Args:
            data: 多时间框架数据 {'1h': df_1h, '4h': df_4h, '1d': df_1d}
            sentiment_data: 情绪分析数据
        
        Returns:
            交易信号字典
        """
        try:
            signal = {
                'signal': 'hold',
                'confidence': 0.5,
                'reasons': [],
                'position_size': 0.1,
                'stop_loss': None,
                'take_profit': None,
                'market_regime': 'unknown',
                'trend_strength': 0
            }
            
            df_1h = data.get('1h', pd.DataFrame())
            df_4h = data.get('4h', pd.DataFrame())
            df_1d = data.get('1d', pd.DataFrame())
            
            if df_1h.empty or len(df_1h) < 200:
                signal['reasons'].append('数据不足')
                return signal
            
            latest_1h = df_1h.iloc[-1]
            prev_1h = df_1h.iloc[-2]
            
            # === 1. 市场环境识别 ===
            market_regime = self._classify_market_regime(df_1h)
            signal['market_regime'] = market_regime
            signal['reasons'].append(f'市场环境：{market_regime}')
            
            # === 2. 趋势强度 (ADX) ===
            adx = latest_1h.get('adx', 20)
            signal['trend_strength'] = adx
            
            if adx < 20:
                signal['reasons'].append('ADX<20, 市场无趋势')
                trend_score = 0
            else:
                trend_score = (adx - 20) / 20  # 归一化到 0-1 范围
            
            # === 3. 动态 RSI 阈值 ===
            volatility = latest_1h.get('volatility', 0.02)
            rsi_oversold, rsi_overbought = self._get_dynamic_rsi_thresholds(volatility)
            
            rsi = latest_1h['rsi']
            rsi_score = 0
            if rsi < rsi_oversold:
                rsi_score = 1
                signal['reasons'].append(f'RSI 超卖 ({rsi:.1f} < {rsi_oversold:.1f})')
            elif rsi > rsi_overbought:
                rsi_score = -1
                signal['reasons'].append(f'RSI 超买 ({rsi:.1f} > {rsi_overbought:.1f})')
            
            # === 4. 多时间框架分析 (动态权重) ===
            multi_timeframe_score = 0
            
            # 1H 周期
            if latest_1h['close'] > latest_1h['ma_200']:
                multi_timeframe_score += self.params['weight_1h'] * 2
            else:
                multi_timeframe_score -= self.params['weight_1h'] * 2
            
            # 4H 周期 (权重更高)
            if not df_4h.empty and len(df_4h) >= 50:
                latest_4h = df_4h.iloc[-1]
                if latest_4h['close'] > latest_4h['ma_200']:
                    multi_timeframe_score += self.params['weight_4h'] * 2
                else:
                    multi_timeframe_score -= self.params['weight_4h'] * 2
            
            # 1D 周期 (权重最高)
            if not df_1d.empty and len(df_1d) >= 30:
                latest_1d = df_1d.iloc[-1]
                if latest_1d['close'] > latest_1d['ma_200']:
                    multi_timeframe_score += self.params['weight_1d'] * 2
            
            # === 5. MACD 信号 ===
            macd_score = 0
            if latest_1h['macd'] > latest_1h['macd_signal']:
                if prev_1h['macd'] <= prev_1h['macd_signal']:
                    macd_score = 1
                    signal['reasons'].append('MACD 金叉')
            elif latest_1h['macd'] < latest_1h['macd_signal']:
                if prev_1h['macd'] >= prev_1h['macd_signal']:
                    macd_score = -1
                    signal['reasons'].append('MACD 死叉')
            
            # === 6. 成交量确认 ===
            volume_score = 0
            if latest_1h['volume_ratio'] > 1.5:
                volume_score = 1
                signal['reasons'].append('成交量放大')
            elif latest_1h['volume_ratio'] < 0.7:
                volume_score = -0.5
                signal['reasons'].append('成交量萎��')
            
            # === 7. 均线排列 ===
            ma_alignment_score = 0
            if latest_1h['ma_20'] > latest_1h['ma_50'] > latest_1h['ma_200']:
                ma_alignment_score = 2
                signal['reasons'].append('均线多头排列')
            elif latest_1h['ma_20'] < latest_1h['ma_50'] < latest_1h['ma_200']:
                ma_alignment_score = -2
                signal['reasons'].append('均线空头排列')
            
            # === 8. 综合评分 ===
            total_score = (
                trend_score * 2 +  # ADX 趋势强度
                multi_timeframe_score +  # 多时间框架
                macd_score +  # MACD
                rsi_score +  # RSI
                volume_score +  # 成交量
                ma_alignment_score  # 均线排列
            )
            
            # 根据市场环境调整阈值
            if market_regime == 'ranging':
                threshold = self.params['signal_threshold_buy'] + 1  # 提高阈值
            elif market_regime in ['trending_up', 'trending_down']:
                threshold = self.params['signal_threshold_buy'] - 1  # 降低阈值
            else:
                threshold = self.params['signal_threshold_buy']
            
            # === 9. 生成最终信号 ===
            if total_score >= threshold:
                signal['signal'] = 'strong_buy' if total_score >= threshold + 2 else 'buy'
                signal['confidence'] = min(0.9, 0.5 + abs(total_score) * 0.08)
                signal['position_size'] = self.params['high_confidence_size'] if total_score >= threshold + 2 else 0.2
            elif total_score <= -threshold:
                signal['signal'] = 'strong_sell' if total_score <= -threshold - 2 else 'sell'
                signal['confidence'] = min(0.9, 0.5 + abs(total_score) * 0.08)
                signal['position_size'] = self.params['high_confidence_size'] if total_score <= -threshold - 2 else 0.2
            else:
                signal['signal'] = 'hold'
                signal['confidence'] = 0.5
                signal['position_size'] = 0.1
            
            # 设置止损止盈
            if signal['signal'] != 'hold':
                stop_loss, take_profit = self._calculate_stop_loss_tp(
                    latest_1h, signal['signal'], market_regime
                )
                signal['stop_loss'] = stop_loss
                signal['take_profit'] = take_profit
            
            return signal
            
        except Exception as e:
            logger.error(f"生成信号失败：{e}")
            return {
                'signal': 'hold',
                'confidence': 0.5,
                'reasons': [f'计算错误：{str(e)}'],
                'position_size': 0,
                'stop_loss': None,
                'take_profit': None
            }
    
    def get_params(self) -> Dict:
        """获取当前参数配置"""
        return self.params.copy()
    
    def update_params(self, new_params: Dict):
        """更新参数配置"""
        self.params.update(new_params)
        logger.info(f"策略参数已更新：{new_params}")


# 兼容旧版本的别名
Strategy = StrategyV2
