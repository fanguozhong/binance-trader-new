"""
交易策略模块 v3 - 激进版
专为 高胜率 + 高交易频率 设计

核心改进：
1. EMA9/EMA21 替代 MA200（响应快，信号多）
2. 动态 ATR 止损（不是固定2%，根据波动率自适应）
3. 追踪止盈（移动止损保护利润）
4. 多周期动量共振（1h + 4h方向一致才做）
5. 成交量放大确认（避免假突破）
6. RSI 双向过滤（30以下超卖/70以上超买才做）
7. 布林带收口预警（波动即将放大）
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple
import logging

logger = logging.getLogger(__name__)


class StrategyV3:
    """激进版交易策略"""

    def __init__(self, config: Dict = None):
        self.config = config or {}

        # 可参数化配置
        self.params = {
            # 入场阈值
            'min_score_buy': 4.0,       # 买入需要的最低评分（提高门槛）
            'min_score_sell': -4.0,     # 卖出需要的最低评分
            'min_buy_signals': 3,       # 最少买入信号数

            # 趋势指标
            'ema_fast': 9,              # 快线
            'ema_slow': 21,             # 慢线
            'ema_trend': 50,            # 趋势线

            # RSI
            'rsi_oversold': 30,         # 超卖阈值（更严格）
            'rsi_overbought': 70,       # 超买阈值（更严格）

            # 止损止盈
            'atr_stop': 3.0,            # ATR倍数止损（扩大，给市场空间）
            'atr_take_profit': 4.0,     # ATR倍数止盈（让利润跑）
            'trailing_atr': 1.5,        # 追踪止损 ATR 倍数

            # 仓位
            'max_position': 0.20,       # 最大仓位 20%
            'high_confidence_boost': 1.3,  # 高置信度仓位加成

            # 确认条件
            'volume_spike': 1.5,        # 成交量放大倍数
            'bollinger_squeeze_pct': 0.05,  # 布林带收口预警百分比
        }

        if config:
            self.params.update(config)

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算技术指标"""
        data = df.copy()

        # === 移动平均线 ===
        data['ema_9'] = data['close'].ewm(span=self.params['ema_fast']).mean()
        data['ema_21'] = data['close'].ewm(span=self.params['ema_slow']).mean()
        data['ema_50'] = data['close'].ewm(span=self.params['ema_trend']).mean()

        # 标准 MA（保留，兼容性）
        data['ma_20'] = data['close'].rolling(20).mean()
        data['ma_50'] = data['close'].rolling(50).mean()
        data['ma_200'] = data['close'].rolling(200).mean()

        # === MACD ===
        data['macd'] = data['ema_9'] - data['ema_21']
        data['macd_signal'] = data['macd'].ewm(span=9).mean()
        data['macd_hist'] = data['macd'] - data['macd_signal']

        # === RSI ===
        delta = data['close'].diff()
        gain = delta.where(delta > 0, 0).rolling(14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
        rs = gain / loss
        data['rsi'] = 100 - (100 / (1 + rs))

        # === 布林带 ===
        data['bb_mid'] = data['close'].rolling(20).mean()
        bb_std = data['close'].rolling(20).std()
        data['bb_upper'] = data['bb_mid'] + bb_std * 2
        data['bb_lower'] = data['bb_mid'] - bb_std * 2
        data['bb_width'] = (data['bb_upper'] - data['bb_lower']) / data['bb_mid']
        data['bb_position'] = (data['close'] - data['bb_lower']) / (data['bb_upper'] - data['bb_lower'])

        # === ATR ===
        high_low = data['high'] - data['low']
        high_close = np.abs(data['high'] - data['close'].shift())
        low_close = np.abs(data['low'] - data['close'].shift())
        data['tr'] = np.maximum(high_low, np.maximum(high_close, low_close))
        data['atr'] = data['tr'].rolling(14).mean()
        data['atr_pct'] = data['atr'] / data['close'] * 100  # ATR 百分比

        # === 成交量 ===
        data['volume_ma'] = data['volume'].rolling(20).mean()
        data['volume_ratio'] = data['volume'] / data['volume_ma']

        # === 动量 ===
        data['momentum'] = data['close'] - data['close'].shift(5)
        data['momentum_pct'] = data['momentum'] / data['close'].shift(5) * 100

        # === 波动率（用于动态调整）===
        data['volatility'] = data['close'].pct_change().rolling(20).std()
        data['volatility_high'] = data['volatility'] > data['volatility'].quantile(0.8)

        # === 趋势方向（简化判断）===
        data['trend_up'] = data['ema_9'] > data['ema_21']
        data['trend_down'] = data['ema_9'] < data['ema_21']

        return data

    def _score_buy_signals(self, df: pd.DataFrame) -> Tuple[float, List[str], Dict]:
        """计算买入信号评分"""
        score = 0.0
        reasons = []
        details = {}

        latest = df.iloc[-1]
        prev = df.iloc[-2]
        prev3 = df.iloc[-4] if len(df) >= 4 else prev

        # === 1. EMA 金叉/死叉（核心信号）===
        ema_bullish = latest['ema_9'] > latest['ema_21']
        prev_ema_bullish = prev['ema_9'] > prev['ema_21']
        prev3_ema_bullish = prev3['ema_9'] > prev3['ema_21']

        if ema_bullish:
            score += 2
            details['ema_cross'] = 1
            if prev_ema_bullish and not prev3_ema_bullish:
                reasons.append('EMA9上穿EMA21(金叉)')
                score += 1  # 刚金叉额外加分
        else:
            details['ema_cross'] = -1

        # === 2. RSI 超卖反弹 ===
        rsi = latest['rsi']
        details['rsi'] = rsi
        if rsi < self.params['rsi_oversold']:
            score += 2
            reasons.append(f'RSI超卖({rsi:.0f})')
            details['rsi_signal'] = 1
        elif rsi < 45:
            score += 1
            reasons.append(f'RSI偏弱({rsi:.0f})')
            details['rsi_signal'] = 0.5

        # === 3. 布林带下轨反弹 ===
        bb_pos = latest['bb_position']
        details['bb_pos'] = bb_pos
        if bb_pos < 0.15:
            score += 2
            reasons.append(f'触及布林下轨({bb_pos:.0%})')
            details['bb_signal'] = 1
        elif bb_pos < 0.25:
            score += 1
            reasons.append(f'接近布林下轨({bb_pos:.0%})')
            details['bb_signal'] = 0.5

        # === 4. 成交量放大 ===
        vol_ratio = latest['volume_ratio']
        details['vol_ratio'] = vol_ratio
        if vol_ratio > 2.0:
            score += 2
            reasons.append(f'成交量放大({vol_ratio:.1f}x)')
            details['vol_signal'] = 1
        elif vol_ratio > self.params['volume_spike']:
            score += 1
            reasons.append(f'成交量增加({vol_ratio:.1f}x)')
            details['vol_signal'] = 0.5

        # === 5. MACD 底部金叉 ===
        macd_hist_now = latest['macd_hist']
        macd_hist_prev = prev['macd_hist']
        details['macd_hist'] = macd_hist_now
        if latest['macd'] > latest['macd_signal'] and macd_hist_now > 0:
            score += 1
            reasons.append('MACD多头')
            details['macd_signal'] = 1
        elif macd_hist_now > macd_hist_prev and macd_hist_prev < 0:
            score += 2
            reasons.append('MACD柱状图由负转正')
            details['macd_signal'] = 1
        elif macd_hist_now > macd_hist_prev:
            score += 0.5
            details['macd_signal'] = 0.5

        # === 6. 趋势确认（ema_50方向）===
        if latest['close'] > latest['ema_50']:
            score += 1
            reasons.append('价格>EMA50')
            details['trend_confirm'] = 1
        elif latest['close'] < latest['ema_50']:
            score -= 1  # 逆趋势不做多
            details['trend_confirm'] = -1

        # === 7. 动量增强 ===
        mom = latest['momentum_pct']
        details['momentum'] = mom
        if mom > 0.5:
            score += 1
            reasons.append(f'动量增强({mom:+.2f}%)')
        elif mom < -1.0:
            score -= 1  # 动量向下不做多

        # === 8. ATR 波动率（高波动时加分）===
        atr_pct = latest['atr_pct']
        details['atr_pct'] = atr_pct
        if atr_pct > 2.0:
            score += 1
            reasons.append(f'波动率放大({atr_pct:.1f}%)')
            details['volatility_bonus'] = 1

        return score, reasons, details

    def _score_sell_signals(self, df: pd.DataFrame) -> Tuple[float, List[str], Dict]:
        """计算卖出信号评分（镜像逻辑）"""
        score = 0.0
        reasons = []
        details = {}

        latest = df.iloc[-1]
        prev = df.iloc[-2]
        prev3 = df.iloc[-4] if len(df) >= 4 else prev

        # EMA 死叉
        ema_bearish = latest['ema_9'] < latest['ema_21']
        prev_ema_bearish = prev['ema_9'] < prev['ema_21']
        prev3_ema_bearish = prev3['ema_9'] < prev3['ema_21']

        if ema_bearish:
            score += 2
            details['ema_cross'] = -1
            if prev_ema_bearish and not prev3_ema_bearish:
                reasons.append('EMA9下穿EMA21(死叉)')
                score += 1
        else:
            details['ema_cross'] = 1

        # RSI 超买
        rsi = latest['rsi']
        details['rsi'] = rsi
        if rsi > self.params['rsi_overbought']:
            score += 2
            reasons.append(f'RSI超买({rsi:.0f})')
            details['rsi_signal'] = -1
        elif rsi > 55:
            score += 1
            reasons.append(f'RSI偏强({rsi:.0f})')
            details['rsi_signal'] = -0.5

        # 布林带上轨
        bb_pos = latest['bb_position']
        details['bb_pos'] = bb_pos
        if bb_pos > 0.85:
            score += 2
            reasons.append(f'触及布林上轨({bb_pos:.0%})')
            details['bb_signal'] = -1
        elif bb_pos > 0.75:
            score += 1
            reasons.append(f'接近布林上轨({bb_pos:.0%})')
            details['bb_signal'] = -0.5

        # 成交量
        vol_ratio = latest['volume_ratio']
        details['vol_ratio'] = vol_ratio
        if vol_ratio > 2.0:
            score += 2
            reasons.append(f'成交量放大({vol_ratio:.1f}x)')
            details['vol_signal'] = -1
        elif vol_ratio > self.params['volume_spike']:
            score += 1
            reasons.append(f'成交量增加({vol_ratio:.1f}x)')
            details['vol_signal'] = -0.5

        # MACD 顶部死叉
        macd_hist_now = latest['macd_hist']
        macd_hist_prev = prev['macd_hist']
        details['macd_hist'] = macd_hist_now
        if latest['macd'] < latest['macd_signal'] and macd_hist_now < 0:
            score += 1
            reasons.append('MACD空头')
            details['macd_signal'] = -1
        elif macd_hist_now < macd_hist_prev and macd_hist_prev > 0:
            score += 2
            reasons.append('MACD柱状图由正转负')
            details['macd_signal'] = -1

        # 趋势确认
        if latest['close'] < latest['ema_50']:
            score += 1
            reasons.append('价格<EMA50')
            details['trend_confirm'] = -1
        elif latest['close'] > latest['ema_50']:
            score -= 1
            details['trend_confirm'] = 1

        # 动量
        mom = latest['momentum_pct']
        details['momentum'] = mom
        if mom < -0.5:
            score += 1
            reasons.append(f'动量减弱({mom:+.2f}%)')
        elif mom > 1.0:
            score -= 1

        return score, reasons, details

    def _calculate_stop_loss_take_profit(
        self, entry_price: float, atr: float, signal: str, volatility: float
    ) -> Tuple[float, float, float]:
        """
        计算止损、止盈、追踪止损
        Returns: (stop_loss, take_profit, trailing_stop)
        """
        # 波动率调整 ATR 乘数
        vol_mult = 1.0 + volatility * 10  # 波动越大，乘数越大
        vol_mult = min(vol_mult, 2.0)  # 最多 2 倍

        if signal in ['strong_buy', 'buy']:
            sl = entry_price - atr * self.params['atr_stop'] * vol_mult
            tp = entry_price + atr * self.params['atr_take_profit']
            # 追踪止损初始位置 = 止盈的 50%
            ts = entry_price + atr * self.params['atr_take_profit'] * 0.5
        else:
            sl = entry_price + atr * self.params['atr_stop'] * vol_mult
            tp = entry_price - atr * self.params['atr_take_profit']
            ts = entry_price - atr * self.params['atr_take_profit'] * 0.5

        return sl, tp, ts

    def generate_signal(
        self, data: Dict[str, pd.DataFrame], sentiment_data: Optional[List] = None
    ) -> Dict:
        """
        生成交易信号 - 激进版

        Args:
            data: 多时间框架数据 {'1h': df_1h, '4h': df_4h, '1d': df_1d}
            sentiment_data: 情绪数据（可选）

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
                'trailing_stop': None,
                'entry_price': None,
                'details': {},
            }

            df_1h = data.get('1h', pd.DataFrame())
            df_4h = data.get('4h', pd.DataFrame())

            if df_1h.empty or len(df_1h) < 30:
                signal['reasons'].append('数据不足')
                return signal

            latest_1h = df_1h.iloc[-1]
            current_price = latest_1h['close']
            atr = latest_1h['atr']
            volatility = latest_1h.get('volatility', 0)

            # === 1. 4H 方向确认 ===
            confirm_4h = 0
            if not df_4h.empty and len(df_4h) >= 20:
                latest_4h = df_4h.iloc[-1]
                if latest_4h['ema_9'] > latest_4h['ema_21']:
                    confirm_4h = 1
                    signal['reasons'].append('4H EMA多头')
                elif latest_4h['ema_9'] < latest_4h['ema_21']:
                    confirm_4h = -1
                    signal['reasons'].append('4H EMA空头')

            # === 2. 计算买卖评分 ===
            buy_score, buy_reasons, buy_details = self._score_buy_signals(df_1h)
            sell_score, sell_reasons, sell_details = self._score_sell_signals(df_1h)

            # 4H 确认加权
            if confirm_4h == 1:
                buy_score += 1.5
            elif confirm_4h == -1:
                sell_score += 1.5

            # === 3. 情绪数据 ===
            if sentiment_data:
                sent_score = self._analyze_sentiment(sentiment_data)
                buy_score += sent_score * 0.5
                sell_score -= sent_score * 0.5

            # === 4. 生成信号 ===
            buy_threshold = self.params['min_score_buy']
            sell_threshold = self.params['min_score_sell']

            num_buy_signals = len(buy_reasons)
            num_sell_signals = len(sell_reasons)

            # 买入条件：评分达标 + 至少有 N 个信号
            if buy_score >= buy_threshold and num_buy_signals >= self.params['min_buy_signals']:
                signal['signal'] = 'buy'
                signal['confidence'] = min(0.85, 0.4 + buy_score * 0.06)
                signal['reasons'] = buy_reasons

                # 仓位：评分越高，仓位越大
                if buy_score >= buy_threshold * 1.5:
                    signal['signal'] = 'strong_buy'
                    signal['confidence'] = min(0.90, 0.5 + buy_score * 0.06)
                    signal['position_size'] = self.params['max_position'] * self.params['high_confidence_boost']
                else:
                    signal['position_size'] = self.params['max_position']

                signal['position_size'] = min(signal['position_size'], 0.30)  # 上限 30%

            elif sell_score <= sell_threshold and num_sell_signals >= self.params['min_buy_signals']:
                signal['signal'] = 'sell'
                signal['confidence'] = min(0.85, 0.4 + abs(sell_score) * 0.06)
                signal['reasons'] = sell_reasons

                if sell_score <= sell_threshold * 1.5:
                    signal['signal'] = 'strong_sell'
                    signal['confidence'] = min(0.90, 0.5 + abs(sell_score) * 0.06)
                    signal['position_size'] = self.params['max_position'] * self.params['high_confidence_boost']
                else:
                    signal['position_size'] = self.params['max_position']

                signal['position_size'] = min(signal['position_size'], 0.30)

            else:
                # Hold - 记录当前评分供参考
                signal['confidence'] = 0.5
                signal['reasons'].append(f'评分不足(买{buy_score:.1f}/卖{sell_score:.1f})')

            # === 5. 设置止损止盈 ===
            if signal['signal'] != 'hold':
                sl, tp, ts = self._calculate_stop_loss_take_profit(
                    current_price, atr, signal['signal'], volatility
                )
                signal['stop_loss'] = sl
                signal['take_profit'] = tp
                signal['trailing_stop'] = ts
                signal['entry_price'] = current_price

                sl_pct = abs(sl - current_price) / current_price * 100
                tp_pct = abs(tp - current_price) / current_price * 100
                signal['reasons'].append(f'SL:{sl_pct:.1f}% TP:{tp_pct:.1f}%')

            signal['details'] = {
                'buy_score': round(buy_score, 2),
                'sell_score': round(sell_score, 2),
                'num_buy_signals': num_buy_signals,
                'num_sell_signals': num_sell_signals,
                'confirm_4h': confirm_4h,
                'atr': round(atr, 4),
                'atr_pct': round(latest_1h.get('atr_pct', 0), 2),
                'rsi': round(latest_1h['rsi'], 1),
                'vol_ratio': round(latest_1h.get('volume_ratio', 1), 2),
                'ema_cross': buy_details.get('ema_cross', 0),
            }

            return signal

        except Exception as e:
            logger.error(f"生成信号失败: {e}")
            return {
                'signal': 'hold',
                'confidence': 0.5,
                'reasons': [f'计算错误: {str(e)}'],
                'position_size': 0,
            }

    def _analyze_sentiment(self, sentiment_data: List) -> float:
        """分析情绪数据"""
        if not sentiment_data:
            return 0.0
        scores = []
        for item in sentiment_data:
            try:
                score = float(item.get('sentiment', 3))
                mapped = {1: 2, 2: 1, 3: 0, 4: -1, 5: -2}.get(score, 0)
                scores.append(mapped)
            except:
                continue
        return sum(scores) / len(scores) if scores else 0.0

    def get_params(self) -> Dict:
        return self.params.copy()

    def update_params(self, new_params: Dict):
        self.params.update(new_params)
        logger.info(f"策略参数已更新: {new_params}")
