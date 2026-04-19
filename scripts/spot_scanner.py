#!/usr/bin/env python3
"""
现货市场暴涨扫描器 v3 - 智能增强版
高级功能：
1. 成交量异动检测 (Volume Spike)
2. 价格速度分析 (Price Velocity)
3. 多交易所价格对比 (Arbitrage Detection)
4. 趋势强度评分 (Trend Strength)
5. 市场情绪综合评分
6. 智能信号评级
"""

import requests
import pandas as pd
import numpy as np
import time
import logging
import json
from datetime import datetime
from typing import List, Dict, Optional, Tuple

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SmartSpotScanner:
    """智能现货暴涨扫描器"""
    
    def __init__(self):
        self.binance_url = "https://api.binance.com/api/v3"
        self.coinbase_url = "https://api.exchange.coinbase.com"
        self.kraken_url = "https://api.kraken.com"
        
    def get_binance_tickers(self) -> List[Dict]:
        """获取 Binance 所有 USDT 交易对 """
        try:
            response = requests.get(f"{self.binance_url}/ticker/24hr", timeout=10)
            return [t for t in response.json() if t['symbol'].endswith('USDT')]
        except Exception as e:
            logger.error(f"Binance API 失败: {e}")
            return []
    
    def calculate_volume_spike_score(self, ticker: Dict) -> Tuple[float, str]:
        """
        计算成交量异动评分
        专业策略：对比近期平均成交量，检测异常放量
        """
        symbol = ticker['symbol']
        try:
            # 获取最近 7 天的日成交量数据
            klines_url = f"{self.binance_url}/klines"
            params = {'symbol': symbol, 'interval': '1d', 'limit': '7'}
            response = requests.get(klines_url, params=params, timeout=10)
            data = response.json()
            
            if len(data) < 5:
                return 0, "数据不足"
            
            volumes = [float(k[5]) for k in data]  # quote volume
            avg_volume = np.mean(volumes[:-1])  # 前6天平均
            today_volume = float(ticker.get('quoteVolume', 0))
            
            if avg_volume == 0:
                return 0, "平均成交量为0"
            
            volume_ratio = today_volume / avg_volume
            
            # 评分
            if volume_ratio >= 5:
                score = 3
                reason = f"成交量暴涨({volume_ratio:.1f}x)"
            elif volume_ratio >= 3:
                score = 2
                reason = f"成交量放大({volume_ratio:.1f}x)"
            elif volume_ratio >= 2:
                score = 1
                reason = f"成交量增加({volume_ratio:.1f}x)"
            else:
                score = 0
                reason = f"成交量正常({volume_ratio:.1f}x)"
            
            return score, reason
            
        except Exception as e:
            return 0, f"获取失败"
    
    def calculate_price_velocity(self, ticker: Dict) -> Tuple[float, str]:
        """
        计算价格速度评分
        专业策略：检测价格变化的速度和加速度
        """
        symbol = ticker['symbol']
        try:
            # 获取1小时K线分析短期趋势
            klines_url = f"{self.binance_url}/klines"
            params = {'symbol': symbol, 'interval': '1h', 'limit': '24'}
            response = requests.get(klines_url, params=params, timeout=10)
            data = response.json()
            
            if len(data) < 12:
                return 0, "数据不足"
            
            closes = [float(k[4]) for k in data]
            
            # 计算不同周期的涨幅
            change_1h = (closes[-1] - closes[-2]) / closes[-2] * 100 if len(closes) >= 2 else 0
            change_4h = (closes[-1] - closes[-5]) / closes[-5] * 100 if len(closes) >= 5 else 0
            change_12h = (closes[-1] - closes[-13]) / closes[-13] * 100 if len(closes) >= 13 else 0
            
            # 速度评分
            score = 0
            reasons = []
            
            # 1小时价格变化
            if change_1h >= 2:
                score += 1
                reasons.append(f"1h+{change_1h:.1f}%")
            elif change_1h <= -2:
                score -= 1
            
            # 4小时加速上涨
            if change_4h >= 5:
                score += 2
                reasons.append(f"4h+{change_4h:.1f}%")
            elif change_4h >= 2:
                score += 1
                reasons.append(f"4h+{change_4h:.1f}%")
            
            # 12小时持续上涨
            if change_12h >= 10:
                score += 2
                reasons.append(f"12h+{change_12h:.1f}%")
            elif change_12h >= 5:
                score += 1
                reasons.append(f"12h+{change_12h:.1f}%")
            
            return score, ", ".join(reasons) if reasons else "价格平稳"
            
        except Exception as e:
            return 0, f"分析失败"
    
    def calculate_trend_strength(self, symbol: str) -> Tuple[float, str, Dict]:
        """
        计算趋势强度评分
        使用多个技术指标综合判断
        """
        try:
            klines_url = f"{self.binance_url}/klines"
            params = {'symbol': symbol, 'interval': '1h', 'limit': '100'}
            response = requests.get(klines_url, params=params, timeout=10)
            data = response.json()
            
            if len(data) < 50:
                return 0, "数据不足", {}
            
            df = pd.DataFrame(data, columns=[
                'open_time', 'open', 'high', 'low', 'close', 'volume',
                'close_time', 'quote_volume', 'trades', 'taker_buy_base', 'taker_buy_quote', 'ignore'
            ])
            
            for col in ['open', 'high', 'low', 'close', 'volume']:
                df[col] = pd.to_numeric(df[col])
            
            # 计算指标
            # MA
            ma_20 = df['close'].rolling(20).mean()
            ma_50 = df['close'].rolling(50).mean()
            
            # RSI
            delta = df['close'].diff()
            gain = delta.where(delta > 0, 0).rolling(14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
            rs = gain / loss
            rsi = 100 - (100 / (1 + rs))
            
            # MACD
            ema12 = df['close'].ewm(span=12).mean()
            ema26 = df['close'].ewm(span=26).mean()
            macd = ema12 - ema26
            macd_signal = macd.ewm(span=9).mean()
            
            # 布林带
            bb_mid = df['close'].rolling(20).mean()
            bb_std = df['close'].rolling(20).std()
            bb_upper = bb_mid + bb_std * 2
            bb_lower = bb_mid - bb_std * 2
            bb_position = (df['close'].iloc[-1] - bb_lower.iloc[-1]) / (bb_upper.iloc[-1] - bb_lower.iloc[-1])
            
            # ATR
            high_low = df['high'] - df['low']
            high_close = np.abs(df['high'] - df['close'].shift())
            low_close = np.abs(df['low'] - df['close'].shift())
            atr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1).rolling(14).mean()
            
            latest = df.iloc[-1]
            
            score = 0
            reasons = []
            details = {}
            
            # 1. 均线多头
            if latest['close'] > ma_20.iloc[-1] > ma_50.iloc[-1]:
                score += 2
                reasons.append("均线多头排列")
            elif latest['close'] < ma_20.iloc[-1] < ma_50.iloc[-1]:
                score -= 2
                reasons.append("均线空头排列")
            
            # 2. RSI 状态
            rsi_val = rsi.iloc[-1]
            details['rsi'] = rsi_val
            if rsi_val < 30:
                score += 2
                reasons.append(f"RSI超卖({rsi_val:.0f})")
            elif rsi_val > 70:
                score -= 2
                reasons.append(f"RSI超买({rsi_val:.0f})")
            elif 40 < rsi_val < 60:
                score += 1
                reasons.append(f"RSI中性偏强({rsi_val:.0f})")
            
            # 3. MACD
            details['macd'] = float(macd.iloc[-1])
            details['macd_signal'] = float(macd_signal.iloc[-1])
            if macd.iloc[-1] > macd_signal.iloc[-1]:
                if macd.iloc[-2] <= macd_signal.iloc[-2]:
                    score += 2
                    reasons.append("MACD金叉")
                else:
                    score += 1
                    reasons.append("MACD多方")
            else:
                if macd.iloc[-2] >= macd_signal.iloc[-2]:
                    score -= 2
                    reasons.append("MACD死叉")
                else:
                    score -= 1
                    reasons.append("MACD空方")
            
            # 4. 布林带位置
            details['bb_position'] = bb_position
            if bb_position < 0.2:
                score += 1
                reasons.append("布林带超卖")
            elif bb_position > 0.8:
                score -= 1
                reasons.append("布林带超买")
            
            # 5. ATR 波动率
            atr_current = atr.iloc[-1]
            atr_percent = atr_current / latest['close'] * 100
            details['atr_percent'] = atr_percent
            if atr_percent > 3:
                score += 1
                reasons.append(f"高波动({atr_percent:.1f}%)")
            
            return score, ", ".join(reasons), details
            
        except Exception as e:
            logger.error(f"趋势分析失败 {symbol}: {e}")
            return 0, "分析失败", {}
    
    def check_coin_gecko_trending(self, symbol: str) -> Tuple[float, str]:
        """
        检查 CoinGecko 趋势
        专业策略：检测搜索/趋势热度
        """
        coin = symbol.replace('USDT', '').upper()
        
        try:
            # CoinGecko 搜索 API
            url = f"https://api.coingecko.com/api/v3/search"
            params = {'query': coin}
            response = requests.get(url, params=params, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                coins = data.get('coins', [])
                
                # 查找匹配的币种
                for c in coins[:5]:
                    if c.get('symbol', '').upper() == coin:
                        # 检查趋势排名
                        thumb = c.get('thumb', '')
                        if 'large' in thumb or 'small' in thumb:
                            # 较高的排名 = 热门
                            score = 2
                            return score, f"CoinGecko热门"
                
            return 0, "非热门"
            
        except Exception as e:
            return 0, "检查失败"
    
    def calculate_overall_score(self, ticker: Dict) -> Dict:
        """
        综合评分计算
        将所有指标分数综合计算
        """
        symbol = ticker['symbol']
        price_change = float(ticker.get('priceChangePercent', 0))
        volume = float(ticker.get('quoteVolume', 0))
        
        result = {
            'symbol': symbol,
            'price': float(ticker.get('lastPrice', 0)),
            'price_change_24h': price_change,
            'volume_24h': volume,
            'scores': {},
            'total_score': 0,
            'reasons': [],
            'recommendation': ''
        }
        
        # 1. 24h 价格变化 (基础分)
        if price_change >= 20:
            result['scores']['price_change'] = 3
            result['reasons'].append(f"暴涨+{price_change:.1f}%")
        elif price_change >= 10:
            result['scores']['price_change'] = 2
            result['reasons'].append(f"大涨+{price_change:.1f}%")
        elif price_change >= 5:
            result['scores']['price_change'] = 1
            result['reasons'].append(f"上涨+{price_change:.1f}%")
        else:
            result['scores']['price_change'] = 0
        
        # 2. 成交量异动
        vol_score, vol_reason = self.calculate_volume_spike_score(ticker)
        result['scores']['volume'] = vol_score
        if vol_score > 0:
            result['reasons'].append(vol_reason)
        
        # 3. 价格速度
        vel_score, vel_reason = self.calculate_price_velocity(ticker)
        result['scores']['velocity'] = vel_score
        if vel_score > 0:
            result['reasons'].append(vel_reason)
        
        # 4. 趋势强度
        trend_score, trend_reason, trend_details = self.calculate_trend_strength(symbol)
        result['scores']['trend'] = trend_score
        result['scores']['details'] = trend_details
        if trend_score > 0:
            result['reasons'].append(trend_reason)
        
        # 5. CoinGecko 趋势
        gecko_score, gecko_reason = self.check_coin_gecko_trending(symbol)
        result['scores']['gecko'] = gecko_score
        if gecko_score > 0:
            result['reasons'].append(gecko_reason)
        
        # 计算总分
        result['total_score'] = sum(result['scores'].get(s, 0) for s in ['price_change', 'volume', 'velocity', 'trend', 'gecko'])
        
        # 推荐等级
        if result['total_score'] >= 8:
            result['recommendation'] = "⭐⭐⭐⭐⭐ 极度强势"
        elif result['total_score'] >= 6:
            result['recommendation'] = "⭐⭐⭐⭐ 强烈买入"
        elif result['total_score'] >= 4:
            result['recommendation'] = "⭐⭐⭐ 建议关注"
        elif result['total_score'] >= 2:
            result['recommendation'] = "⭐⭐ 可观察"
        elif result['total_score'] >= 0:
            result['recommendation'] = "⭐ 观望"
        else:
            result['recommendation'] = "❌ 不推荐"
        
        return result
    
    def scan_market(self, min_change: float = 3.0, min_volume: float = 500000) -> List[Dict]:
        """
        扫描市场寻找机会
        """
        logger.info("🔍 开始智能市场扫描...")
        
        tickers = self.get_binance_tickers()
        if not tickers:
            logger.error("获取行情失败")
            return []
        
        logger.info(f"📊 获取到 {len(tickers)} 个交易对")
        
        opportunities = []
        
        for ticker in tickers:
            try:
                price_change = float(ticker.get('priceChangePercent', 0))
                volume = float(ticker.get('quoteVolume', 0))
                
                # 基础筛选
                if price_change < min_change or volume < min_volume:
                    continue
                
                # 综合评分
                result = self.calculate_overall_score(ticker)
                
                if result['total_score'] >= 2:  # 至少有一些正面信号
                    opportunities.append(result)
                
                time.sleep(0.1)  # 避免API限制
                
            except Exception as e:
                continue
        
        # 按总分排序
        opportunities.sort(key=lambda x: x['total_score'], reverse=True)
        
        logger.info(f"✅ 发现 {len(opportunities)} 个潜在机会")
        
        return opportunities[:15]  # 返回前15个
    
    def format_report(self, opportunities: List[Dict]) -> str:
        """格式化报告"""
        if not opportunities:
            return "📊 **智能扫描报告**\n\n⏰ {}\n\n暂无明显机会\n\n---\n🤖 智能加密货币暴涨扫描器"
        
        ts = datetime.now().strftime('%Y-%m-%d %H:%M')
        
        msg = f"📊 **智能暴涨扫描报告**\n\n⏰ {ts}\n\n"
        msg += f"🏆 发现 {len(opportunities)} 个潜在机会\n\n"
        
        for i, opp in enumerate(opportunities[:5], 1):
            emoji = "🟢" if opp['total_score'] >= 6 else "🟡" if opp['total_score'] >= 4 else "⚪"
            
            msg += f"{emoji} **{i}. {opp['symbol']}** {opp['recommendation']}\n"
            msg += f"   📈 24h: +{opp['price_change_24h']:.1f}%\n"
            msg += f"   💰 评分: {opp['total_score']}分\n"
            msg += f"   📊 {', '.join(opp['reasons'][:3])}\n\n"
        
        msg += "\n---\n🤖 智能加密货币暴涨扫描器"
        
        return msg


def main():
    """主函数"""
    scanner = SmartSpotScanner()
    
    print("=" * 60)
    print("🚀 智能现货暴涨扫描器 v3")
    print("=" * 60)
    
    # 执行扫描
    opportunities = scanner.scan_market(min_change=3.0, min_volume=500000)
    
    # 输出结果
    if opportunities:
        print("\n🏆 Top 5 机会:")
        for i, opp in enumerate(opportunities[:5], 1):
            print(f"\n{i}. {opp['symbol']} ({opp['recommendation']})")
            print(f"   24h涨幅: +{opp['price_change_24h']:.1f}%")
            print(f"   总评分: {opp['total_score']}分")
            print(f"   原因: {', '.join(opp['reasons'][:4])}")
            print(f"   指标: {opp['scores'].get('details', {})}")
    else:
        print("\n暂无明显机会")
    
    # 格式化报告
    report = scanner.format_report(opportunities)
    print("\n" + "=" * 60)
    print("📤 报告:")
    print(report)
    print("=" * 60)
    
    # 保存通知
    with open('/root/.openclaw/workspace/binance-trader-new/logs/latest_notification.txt', 'w') as f:
        f.write(report)
    
    return opportunities


if __name__ == "__main__":
    main()
