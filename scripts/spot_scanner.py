#!/usr/bin/env python3
"""
现货市场暴涨扫描器 v4 - 智能增强版 Pro
高级功能：
1. 成交量异动检测 (Volume Spike)
2. 价格速度分析 (Price Velocity)
3. 多周期趋势确认 (Multi-Timeframe)
4. 市场宽度指标 (Market Breadth)
5. 资金流向分析 (Money Flow)
6. 订单簿压力检测 (Order Book Pressure)
7. 社交热度趋势 (Social Momentum) - 异步 Tavily
8. 智能风险评估
"""

import requests
import pandas as pd
import numpy as np
import time
import logging
import json
import os
from datetime import datetime
from typing import List, Dict, Optional, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Tavily API 配置
TAVILY_API_KEY = os.getenv('TAVILY_API_KEY', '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')

# Tavily API 配置
TAVILY_API_KEY = os.getenv('TAVILY_API_KEY', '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')

class ProSpotScanner:
    """专业级现货暴涨扫描器"""
    
    def __init__(self):
        self.binance_url = "https://api.binance.com/api/v3"
        self.session = requests.Session()
        self.session.headers.update({'User-Agent': 'Mozilla/5.0'})
        # Tavily 异步结果缓存
        self._social_cache = {}
        self._social_cache_lock = threading.Lock()
        
    def get_tickers(self) -> List[Dict]:
        """获取所有 Binance USDT 交易对"""
        try:
            resp = self.session.get(f"{self.binance_url}/ticker/24hr", timeout=10)
            return [t for t in resp.json() if t['symbol'].endswith('USDT')]
        except Exception as e:
            logger.error(f"获取行情失败: {e}")
            return []
    
    def get_klines(self, symbol: str, interval: str, limit: int) -> Optional[pd.DataFrame]:
        """获取K线数据"""
        try:
            params = {'symbol': symbol, 'interval': interval, 'limit': limit}
            resp = self.session.get(f"{self.binance_url}/klines", params=params, timeout=10)
            data = resp.json()
            
            if not data:
                return None
            
            df = pd.DataFrame(data, columns=[
                'open_time', 'open', 'high', 'low', 'close', 'volume',
                'close_time', 'quote_volume', 'trades', 'taker_buy_base', 'taker_buy_quote', 'ignore'
            ])
            
            for col in ['open', 'high', 'low', 'close', 'volume']:
                df[col] = pd.to_numeric(df[col])
            
            return df
        except Exception as e:
            return None
    
    def calculate_market_breadth(self, tickers: List[Dict]) -> Dict:
        """
        计算市场宽度指标
        判断整体市场情绪
        """
        gainers = sum(1 for t in tickers if float(t.get('priceChangePercent', 0)) > 0)
        losers = sum(1 for t in tickers if float(t.get('priceChangePercent', 0)) < 0)
        total = gainers + losers
        
        avg_change = np.mean([float(t.get('priceChangePercent', 0)) for t in tickers])
        
        # 市场宽度评分
        if total == 0:
            breadth_score = 0
        else:
            gain_ratio = gainers / total
            breadth_score = (gain_ratio - 0.5) * 4  # 范围 -2 到 +2
        
        return {
            'gainers': gainers,
            'losers': losers,
            'breadth_ratio': gain_ratio if total > 0 else 0.5,
            'avg_change': avg_change,
            'breadth_score': breadth_score,
            'market_sentiment': 'bullish' if breadth_score > 0.5 else 'bearish' if breadth_score < -0.5 else 'neutral'
        }
    
    def calculate_money_flow(self, df: pd.DataFrame) -> Tuple[float, str]:
        """
        计算资金流向指标 (简化版 Chaikin Money Flow)
        """
        if df is None or len(df) < 20:
            return 0, "数据不足"
        
        try:
            # 计算典型价格
            typical_price = (df['high'] + df['low'] + df['close']) / 3
            money_flow = typical_price * df['volume']
            
            # 正负资金流
            flow_dir = np.sign(typical_price.diff())
            pos_flow = (money_flow * flow_dir.clip(lower=0)).rolling(20).sum()
            neg_flow = (money_flow * flow_dir.clip(upper=0)).abs().rolling(20).sum()
            
            # 资金流比率
            mfi_ratio = pos_flow / neg_flow.replace(0, 1)
            mfi = (100 - (100 / (1 + mfi_ratio))).iloc[-1]
            
            # 评分
            if mfi > 80:
                score = 2
                reason = f"MFI极度超买({mfi:.0f})"
            elif mfi > 60:
                score = 1
                reason = f"MFI偏多({mfi:.0f})"
            elif mfi < 20:
                score = -2
                reason = f"MFI极度超卖({mfi:.0f})"
            elif mfi < 40:
                score = -1
                reason = f"MFI偏空({mfi:.0f})"
            else:
                score = 0
                reason = f"MFI中性({mfi:.0f})"
            
            return score, reason
        except Exception as e:
            return 0, "MFI计算失败"
    
    def calculate_volume_profile(self, df: pd.DataFrame) -> Tuple[float, str]:
        """
        成交量分布分析
        检测是否在高位或低位放量
        """
        if df is None or len(df) < 50:
            return 0, "数据不足"
        
        try:
            # 最近20根K线的成交量分布
            recent_vol = df['volume'].tail(20)
            avg_vol = df['volume'].rolling(20).mean()
            
            # 对比平均成交量
            vol_ratio = recent_vol.iloc[-1] / avg_vol.iloc[-1]
            
            # 价格位置
            recent_close = df['close'].iloc[-1]
            recent_high = df['high'].tail(20).max()
            recent_low = df['low'].tail(20).min()
            
            if recent_high == recent_low:
                price_position = 0.5
            else:
                price_position = (recent_close - recent_low) / (recent_high - recent_low)
            
            # 评分
            # 高位放量 = 可能是出货
            # 低位放量 = 可能是吸筹
            if price_position > 0.8 and vol_ratio > 2:
                score = -1
                reason = f"高位放量({vol_ratio:.1f}x,位置{price_position:.0%})"
            elif price_position < 0.2 and vol_ratio > 2:
                score = 2
                reason = f"低位放量吸筹({vol_ratio:.1f}x,位置{price_position:.0%})"
            elif vol_ratio > 3:
                score = 1
                reason = f"成交量异常放大({vol_ratio:.1f}x)"
            elif vol_ratio < 0.5:
                score = -1
                reason = f"成交量萎缩({vol_ratio:.1f}x)"
            else:
                score = 0
                reason = f"成交量正常({vol_ratio:.1f}x)"
            
            return score, reason
        except Exception as e:
            return 0, "成交量分析失败"
    
    def calculate_order_book_imbalance(self, symbol: str) -> Tuple[float, str]:
        """
        检测订单簿不平衡
        买单vs卖单压力
        """
        try:
            # 获取深度数据
            params = {'symbol': symbol, 'limit': 20}
            resp = self.session.get(f"{self.binance_url}/depth", params=params, timeout=10)
            data = resp.json()
            
            bids = np.array([float(b[0]) * float(b[1]) for b in data.get('bids', [])[:10]])
            asks = np.array([float(a[0]) * float(a[1]) for a in data.get('asks', [])[:10]])
            
            bid_volume = np.sum(bids)
            ask_volume = np.sum(asks)
            
            if ask_volume == 0:
                return 0, "订单簿数据不足"
            
            imbalance = (bid_volume - ask_volume) / ask_volume
            
            # 评分
            if imbalance > 0.5:
                score = 2
                reason = f"买单压力强(+{imbalance:.0%})"
            elif imbalance > 0.2:
                score = 1
                reason = f"偏买单(+{imbalance:.0%})"
            elif imbalance < -0.5:
                score = -2
                reason = f"卖单压力强({imbalance:.0%})"
            elif imbalance < -0.2:
                score = -1
                reason = f"偏卖单({imbalance:.0%})"
            else:
                score = 0
                reason = f"订单均衡({imbalance:+.0%})"
            
            return score, reason
        except Exception as e:
            return 0, "订单簿获取失败"
    
    def calculate_breakout_score(self, df: pd.DataFrame) -> Tuple[float, str]:
        """
        检测是否突破关键阻力位
        """
        if df is None or len(df) < 50:
            return 0, "数据不足"
        
        try:
            # 最近20天高低点
            high_20 = df['high'].tail(20).max()
            low_20 = df['low'].tail(20).min()
            current = df['close'].iloc[-1]
            
            range_size = high_20 - low_20
            
            # 突破位置
            if range_size == 0:
                return 0, "价格区间为0"
            
            breakout_position = (current - low_20) / range_size
            
            # ATR 波动率
            tr = np.maximum(
                df['high'] - df['low'],
                np.abs(df['high'] - df['close'].shift()),
                np.abs(df['low'] - df['close'].shift())
            )
            atr = tr.rolling(14).mean().iloc[-1]
            atr_percent = atr / current * 100
            
            # 评分
            if breakout_position > 0.95:
                if atr_percent > 3:
                    score = 2
                    reason = f"突破高点+高波动({breakout_position:.0%},ATR{atr_percent:.1f}%)"
                else:
                    score = 1
                    reason = f"接近突破({breakout_position:.0%})"
            elif breakout_position < 0.05:
                score = 1
                reason = f"测试支撑位({breakout_position:.0%})"
            else:
                score = 0
                reason = f"区间中部({breakout_position:.0%})"
            
            return score, reason
        except Exception as e:
            return 0, "突破分析失败"
    
    def calculate_multi_timeframe(self, symbol: str) -> Tuple[float, str]:
        """
        多时间框架趋势确认
        """
        scores = []
        reasons = []
        
        intervals = [('1h', 50), ('4h', 50), ('1d', 30)]
        
        for interval, limit in intervals:
            df = self.get_klines(symbol, interval, limit)
            if df is None or len(df) < 20:
                continue
            
            # 短期 vs 长期均线
            ma_short = df['close'].rolling(10).mean().iloc[-1]
            ma_long = df['close'].rolling(30).mean().iloc[-1]
            current = df['close'].iloc[-1]
            
            if current > ma_short > ma_long:
                scores.append(1)
                if interval == '1h':
                    reasons.append(f'1h多头')
            elif current < ma_short < ma_long:
                scores.append(-1)
                if interval == '1h':
                    reasons.append(f'1h空头')
        
        if not scores:
            return 0, "多周期数据不足"
        
        total = sum(scores)
        
        if total >= 2:
            return 2, f"三周期多头确认({'+'.join(reasons)})"
        elif total <= -2:
            return -2, f"三周期空头确认"
        elif total == 1:
            return 1, f"短期偏多({reasons[0] if reasons else ''})"
        elif total == -1:
            return -1, f"短期偏空"
        else:
            return 0, "多周期中性"
    
    def analyze_social_momentum(self, symbol: str) -> Tuple[float, str]:
        """
        社交媒体热度 - 从异步缓存获取结果
        如果缓存中没有，返回默认值（不等候）
        """
        coin = symbol.replace('USDT', '').lower()
        with self._social_cache_lock:
            if coin in self._social_cache:
                return self._social_cache.pop(coin)  # 取走后删除
        return 0, "社交查询中..."
    
    def _fetch_tavily_async(self, coin: str, timeout: float = 5.0) -> Tuple[str, Tuple[float, str]]:
        """
        后台线程：调用 Tavily API，带超时
        """
        try:
            url = "https://api.tavily.com/search"
            params = {
                'api_key': TAVILY_API_KEY,
                'query': f"{coin} cryptocurrency token news",
                'search_depth': 'basic',
                'max_results': 3
            }
            resp = requests.post(url, json=params, timeout=timeout)
            if resp.status_code == 200:
                data = resp.json()
                results = data.get('results', [])
                if not results:
                    return coin, (0, "无社交数据")
                
                # 计算整体情感
                positive = sum(1 for r in results if any(w in r.get('title', '').lower() + r.get('content', '').lower() 
                    for w in ['bull', 'pump', 'surge', 'gain', 'rise', 'up', 'moon', 'launch', 'partnership']))
                negative = sum(1 for r in results if any(w in r.get('title', '').lower() + r.get('content', '').lower() 
                    for w in ['bear', 'dump', 'crash', 'lose', 'drop', 'scam', 'hack', 'investigation']))
                
                sentiment_score = positive - negative
                
                if sentiment_score >= 2:
                    score, reason = 3, f"社交强看涨(+{positive})"
                elif sentiment_score == 1:
                    score, reason = 2, f"社交偏多(+{positive})"
                elif sentiment_score <= -2:
                    score, reason = -2, f"社交看跌({negative})"
                elif sentiment_score == -1:
                    score, reason = -1, f"社交偏空"
                else:
                    score, reason = 1, f"社交中性({len(results)}条)"
                
                # 附带新闻标题作为上下文
                top_title = results[0].get('title', '')[:40] if results else ''
                reason += f" | {top_title}"
                
                return coin, (score, reason)
            else:
                return coin, (0, f"Tavily错误{resp.status_code}")
        except requests.Timeout:
            return coin, (0, "社交超时")
        except Exception as e:
            return coin, (0, f"社交异常")
    
    def _start_social_lookups(self, symbols: List[str]):
        """
        为所有待扫描币种启动异步社交查询
        结果存入缓存，主线程轮询获取
        """
        def do_lookups():
            with ThreadPoolExecutor(max_workers=10) as executor:
                futures = {}
                for symbol in symbols:
                    coin = symbol.replace('USDT', '').lower()
                    future = executor.submit(self._fetch_tavily_async, coin)
                    futures[future] = coin
                
                # 等待所有完成（或超时）
                for future in as_completed(futures, timeout=8):
                    try:
                        coin, result = future.result()
                        with self._social_cache_lock:
                            self._social_cache[coin] = result
                    except Exception:
                        pass
        
        # 在后台线程启动
        thread = threading.Thread(target=do_lookups, daemon=True)
        thread.start()
        return thread
    
    def calculate_risk_reward(self, ticker: Dict, analysis: Dict) -> Tuple[float, str]:
        """
        风险收益比评估
        """
        try:
            price = float(ticker.get('lastPrice', 0))
            change_24h = float(ticker.get('priceChangePercent', 0))
            high_24h = float(ticker.get('highPrice', 0))
            low_24h = float(ticker.get('lowPrice', 0))
            
            # 距离24h高点的距离
            dist_to_high = (high_24h - price) / price * 100 if price > 0 else 0
            # 距离24h低点的距离
            dist_to_low = (price - low_24h) / price * 100 if price > 0 else 0
            
            # 评分
            if dist_to_high < 2:
                # 接近24h高点，上涨空间有限
                score = -1
                reason = f"接近24h高点({dist_to_high:.1f}%空间)"
            elif dist_to_low < 2:
                # 接近24h低点，可能继续下跌
                score = -1
                reason = f"接近24h低点({dist_to_low:.1f}%距离)"
            elif dist_to_high > 10 and dist_to_low < 5:
                # 上面空间大，下面支撑近
                score = 2
                reason = f"风险收益比优秀(上{dist_to_high:.0f}%/下{dist_to_low:.0f}%)"
            elif dist_to_high > 5:
                score = 1
                reason = f"上涨空间{dist_to_high:.0f}%"
            else:
                score = 0
                reason = f"空间一般"
            
            return score, reason
        except Exception as e:
            return 0, "风险评估失败"
    
    def comprehensive_analysis(self, ticker: Dict, market_breadth: Dict) -> Dict:
        """
        综合分析所有指标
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
        
        # 1. 市场宽度影响
        result['scores']['market_breadth'] = market_breadth.get('breadth_score', 0)
        if market_breadth.get('breadth_score', 0) > 0:
            result['reasons'].append(f"市场偏强({market_breadth.get('market_sentiment')})")
        
        # 2. 基础涨幅评分
        if price_change >= 20:
            result['scores']['price'] = 3
            result['reasons'].append(f"暴涨+{price_change:.1f}%")
        elif price_change >= 10:
            result['scores']['price'] = 2
            result['reasons'].append(f"大涨+{price_change:.1f}%")
        elif price_change >= 5:
            result['scores']['price'] = 1
            result['reasons'].append(f"上涨+{price_change:.1f}%")
        else:
            result['scores']['price'] = 0
        
        # 3. 获取多周期数据用于后续分析
        df_1h = self.get_klines(symbol, '1h', 100)
        df_4h = self.get_klines(symbol, '4h', 100)
        
        # 4. 成交量分析
        vol_score, vol_reason = self.calculate_volume_profile(df_1h)
        result['scores']['volume'] = vol_score
        if vol_score > 0:
            result['reasons'].append(vol_reason)
        
        # 5. 资金流
        mf_score, mf_reason = self.calculate_money_flow(df_1h)
        result['scores']['money_flow'] = mf_score
        if mf_score != 0:
            result['reasons'].append(mf_reason)
        
        # 6. 订单簿
        ob_score, ob_reason = self.calculate_order_book_imbalance(symbol)
        result['scores']['order_book'] = ob_score
        if ob_score > 0:
            result['reasons'].append(ob_reason)
        
        # 7. 突破检测
        br_score, br_reason = self.calculate_breakout_score(df_4h)
        result['scores']['breakout'] = br_score
        if br_score > 0:
            result['reasons'].append(br_reason)
        
        # 8. 多时间框架
        mtf_score, mtf_reason = self.calculate_multi_timeframe(symbol)
        result['scores']['multi_tf'] = mtf_score
        if mtf_score > 0:
            result['reasons'].append(mtf_reason)
        
        # 9. 社交热度
        social_score, social_reason = self.analyze_social_momentum(symbol)
        result['scores']['social'] = social_score
        if social_score > 0:
            result['reasons'].append(social_reason)
        
        # 10. 风险收益
        rr_score, rr_reason = self.calculate_risk_reward(ticker, result)
        result['scores']['risk_reward'] = rr_score
        if rr_score > 0:
            result['reasons'].append(rr_reason)
        
        # 计算总分
        score_keys = ['price', 'volume', 'money_flow', 'order_book', 'breakout', 'multi_tf', 'social', 'risk_reward', 'market_breadth']
        result['total_score'] = sum(result['scores'].get(k, 0) for k in score_keys)
        result['total_score'] = round(result['total_score'], 1)  # 保留1位小数
        
        # 推荐等级
        score = result['total_score']
        if score >= 10:
            result['recommendation'] = "⭐⭐⭐⭐⭐ 极强买入"
        elif score >= 7:
            result['recommendation'] = "⭐⭐⭐⭐ 强烈买入"
        elif score >= 5:
            result['recommendation'] = "⭐⭐⭐ 建议关注"
        elif score >= 3:
            result['recommendation'] = "⭐⭐ 可观察"
        elif score >= 1:
            result['recommendation'] = "⭐ 谨慎观望"
        else:
            result['recommendation'] = "❌ 不推荐"
        
        return result
    
    def scan(self, min_change: float = 3.0, min_volume: float = 500000) -> List[Dict]:
        """执行扫描"""
        logger.info("🔍 开始 Pro 级别市场扫描...")
        
        tickers = self.get_tickers()
        if not tickers:
            return []
        
        logger.info(f"📊 获取到 {len(tickers)} 个交易对")
        
        # 计算市场宽度
        market_breadth = self.calculate_market_breadth(tickers)
        logger.info(f"📈 市场宽度: {market_breadth['gainers']}涨/{market_breadth['losers']}跌, 情绪:{market_breadth['market_sentiment']}")
        
        opportunities = []
        
        # 提前启动社交查询（后台异步进行）
        candidate_symbols = [t['symbol'] for t in tickers 
                           if float(t.get('priceChangePercent', 0)) >= min_change 
                           and float(t.get('quoteVolume', 0)) >= min_volume]
        self._start_social_lookups(candidate_symbols)
        logger.info(f"🔍 已启动 {len(candidate_symbols)} 个币种的社交查询（后台异步）")
        
        for ticker in tickers:
            try:
                price_change = float(ticker.get('priceChangePercent', 0))
                volume = float(ticker.get('quoteVolume', 0))
                
                # 基础筛选
                if price_change < min_change or volume < min_volume:
                    continue
                
                # 综合分析
                result = self.comprehensive_analysis(ticker, market_breadth)
                
                if result['total_score'] >= 3:  # 至少有一些正面信号
                    opportunities.append(result)
                
                time.sleep(0.1)  # API限制
                
            except Exception as e:
                continue
        
        # 排序
        opportunities.sort(key=lambda x: x['total_score'], reverse=True)
        
        logger.info(f"✅ 发现 {len(opportunities)} 个潜在机会")
        
        return opportunities[:15]
    
    def format_report(self, opportunities: List[Dict], market_breadth: Dict = None) -> str:
        """格式化报告"""
        if not opportunities:
            return f"📊 **Pro 智能扫描报告**\n\n⏰ {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n暂无明显机会\n\n---\n🤖 Pro 级加密货币扫描器 v4"
        
        ts = datetime.now().strftime('%Y-%m-%d %H:%M')
        
        msg = f"📊 **Pro 智能暴涨扫描报告**\n\n⏰ {ts}\n\n"
        
        if market_breadth:
            sentiment_emoji = "🟢" if market_breadth['market_sentiment'] == 'bullish' else "🔴" if market_breadth['market_sentiment'] == 'bearish' else "🟡"
            msg += f"{sentiment_emoji} 市场情绪: {market_breadth['market_sentiment']} ({market_breadth['gainers']}涨/{market_breadth['losers']}跌)\n"
        
        msg += f"🏆 发现 {len(opportunities)} 个潜在机会\n\n"
        
        for i, opp in enumerate(opportunities[:5], 1):
            emoji = "🟢" if opp['total_score'] >= 7 else "🟡" if opp['total_score'] >= 5 else "⚪"
            
            msg += f"{emoji} **{i}. {opp['symbol']}** {opp['recommendation']}\n"
            msg += f"   📈 24h: +{opp['price_change_24h']:.1f}%\n"
            msg += f"   💰 评分: {opp['total_score']}分\n"
            msg += f"   📊 {', '.join(opp['reasons'][:3])}\n\n"
        
        msg += "\n---\n🤖 Pro 级加密货币扫描器 v4"
        
        return msg


def send_notification(report: str, top_score: float):
    """通过 openclaw message tool 发送飞书通知"""
    print(f"\n\n=== HIGH_SCORE_ALERT:{top_score:.1f} ===")
    print(report)
    print(f"=== END_HIGH_SCORE_ALERT ===\n")
    
    # 写入通知文件，供外部处理
    notif_file = "/root/.openclaw/workspace/binance-trader-new/logs/high_score_notification.txt"
    try:
        with open(notif_file, 'w') as f:
            f.write(report)
        print(f"✅ 通知已保存到 {notif_file}")
    except Exception as e:
        print(f"⚠️ 保存通知失败: {e}")
    return False

def main(no_notify: bool = False):
    """主函数"""
    scanner = ProSpotScanner()
    
    print("=" * 60)
    print("🚀 Pro 智能现货暴涨扫描器 v4")
    print("=" * 60)
    
    # 获取市场宽度
    tickers = scanner.get_tickers()
    market_breadth = scanner.calculate_market_breadth(tickers)
    
    print(f"\n📈 市场宽度: {market_breadth['gainers']}涨/{market_breadth['losers']}跌")
    print(f"   情绪: {market_breadth['market_sentiment']}")
    
    # 执行扫描
    opportunities = scanner.scan(min_change=3.0, min_volume=500000)
    
    # 输出
    if opportunities:
        print("\n🏆 Top 5 机会:")
        for i, opp in enumerate(opportunities[:5], 1):
            print(f"\n{i}. {opp['symbol']} ({opp['recommendation']})")
            print(f"   24h涨幅: +{opp['price_change_24h']:.1f}%")
            print(f"   总评分: {opp['total_score']}分")
            print(f"   原因: {', '.join(opp['reasons'][:4])}")
    
    # 格式化
    report = scanner.format_report(opportunities, market_breadth)
    print("\n" + "=" * 60)
    print("📤 报告:")
    print(report)
    print("=" * 60)
    
    # 保存通知
    with open('/root/.openclaw/workspace/binance-trader-new/logs/latest_notification.txt', 'w') as f:
        f.write(report)
    
    # 如果发现高评分机会 (>=7分) 且不是 no_notify 模式，发送飞书通知
    if opportunities and not no_notify:
        top_score = opportunities[0]['total_score']
        if top_score >= 7:
            print(f"\n📤 检查是否需要发送通知 (评分 {top_score:.1f}分 >= 7分)")
            send_notification(report, top_score)
    
    return opportunities


if __name__ == "__main__":
    main()


