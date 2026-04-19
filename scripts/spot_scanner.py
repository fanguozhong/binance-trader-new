#!/usr/bin/env python3
"""
现货市场暴涨扫描器
功能：
1. 扫描 Binance 现货市场，寻找暴涨的币种
2. 结合技术指标分析后续潜力
3. 获取社交媒体情绪
4. 发现机会时发送通知
"""

import requests
import pandas as pd
import numpy as np
import time
import logging
from datetime import datetime
from typing import List, Dict, Optional
import json

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SpotScanner:
    """现货市场暴涨扫描器"""
    
    def __init__(self, webhook_url: str = None):
        import os
        self.base_url = "https://api.binance.com/api/v3"
        self.top_gainers = []  # 存储发现的暴涨币种
        self.webhook_url = webhook_url or os.getenv('WEBHOOK_URL') or os.getenv('FEISHU_WEBHOOK')
    
    def send_feishu_notification(self, message: str) -> bool:
        """发送飞书通知"""
        if not self.webhook_url or self.webhook_url == 'placeholder':
            logger.info("未配置飞书webhook，跳过通知")
            return False
        
        try:
            import urllib.request
            import urllib.parse
            
            payload = {
                "msg_type": "text",
                "content": {"text": message}
            }
            
            data = json.dumps(payload).encode('utf-8')
            req = urllib.request.Request(
                self.webhook_url,
                data=data,
                headers={'Content-Type': 'application/json'}
            )
            
            with urllib.request.urlopen(req, timeout=10) as response:
                result = response.read().decode('utf-8')
                logger.info(f"飞书通知发送成功: {result}")
                return True
        except Exception as e:
            logger.error(f"飞书通知发送失败: {e}")
            return False
        
    def get_all_spot_tickers(self) -> List[Dict]:
        """获取所有现货ticker信息"""
        try:
            url = f"{self.base_url}/ticker/24hr"
            response = requests.get(url, timeout=10)
            data = response.json()
            
            # 过滤出只有USDT交易对
            usdt_pairs = [t for t in data if t['symbol'].endswith('USDT')]
            return usdt_pairs
        except Exception as e:
            logger.error(f"获取ticker失败: {e}")
            return []
    
    def find_surging_coins(self, price_change_min: float = 5.0, volume_min: float = 1000000) -> List[Dict]:
        """
        寻找暴涨的币种
        
        Args:
            price_change_min: 最小涨幅要求 (默认5%)
            volume_min: 最小24h成交量 (USD)
        
        Returns:
            按涨幅排序的暴涨币种列表
        """
        tickers = self.get_all_spot_tickers()
        surging = []
        
        for ticker in tickers:
            try:
                price_change = float(ticker.get('priceChangePercent', 0))
                volume = float(ticker.get('quoteVolume', 0))  # USDT成交量
                price = float(ticker.get('lastPrice', 0))
                symbol = ticker.get('symbol', '')
                
                # 过滤条件：涨幅 >= 5% 且 成交量 >= 100万U
                if price_change >= price_change_min and volume >= volume_min:
                    surging.append({
                        'symbol': symbol,
                        'price': price,
                        'price_change_24h': price_change,
                        'volume_24h': volume,
                        'high_24h': float(ticker.get('highPrice', 0)),
                        'low_24h': float(ticker.get('lowPrice', 0)),
                        'rank_score': price_change * np.log10(volume)  # 综合评分
                    })
            except Exception as e:
                continue
        
        # 按涨幅排序
        surging.sort(key=lambda x: x['price_change_24h'], reverse=True)
        return surging[:20]  # 返回前20个
    
    def get_klines(self, symbol: str, interval: str = '1h', limit: int = 100) -> Optional[pd.DataFrame]:
        """获取K线数据"""
        try:
            url = f"{self.base_url}/klines"
            params = {'symbol': symbol, 'interval': interval, 'limit': limit}
            response = requests.get(url, params=params, timeout=10)
            data = response.json()
            
            if not data:
                return None
            
            df = pd.DataFrame(data, columns=[
                'open_time', 'open', 'high', 'low', 'close', 'volume',
                'close_time', 'quote_volume', 'trades', 'taker_buy_base', 'taker_buy_quote', 'ignore'
            ])
            
            numeric_cols = ['open', 'high', 'low', 'close', 'volume']
            for col in numeric_cols:
                df[col] = pd.to_numeric(df[col])
            
            return df
        except Exception as e:
            logger.error(f"获取K线失败 {symbol}: {e}")
            return None
    
    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算技术指标"""
        data = df.copy()
        
        # 移动平均线
        data['ma_20'] = data['close'].rolling(20).mean()
        data['ma_50'] = data['close'].rolling(50).mean()
        
        # RSI
        delta = data['close'].diff()
        gain = delta.where(delta > 0, 0).rolling(14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
        rs = gain / loss
        data['rsi'] = 100 - (100 / (1 + rs))
        
        # MACD
        ema12 = data['close'].ewm(span=12).mean()
        ema26 = data['close'].ewm(span=26).mean()
        data['macd'] = ema12 - ema26
        data['macd_signal'] = data['macd'].ewm(span=9).mean()
        
        # 成交量变化
        data['volume_ma'] = data['volume'].rolling(20).mean()
        data['volume_ratio'] = data['volume'] / data['volume_ma']
        
        # 最近N小时涨幅
        data['price_change_4h'] = (data['close'] - data['close'].shift(4)) / data['close'].shift(4) * 100
        
        return data
    
    def analyze_potential(self, symbol: str) -> Dict:
        """
        分析币种后续上涨潜力
        
        Returns:
            分析结果字典
        """
        df = self.get_klines(symbol, '1h', 100)
        if df is None or len(df) < 50:
            return {'symbol': symbol, 'potential': 'unknown', 'reason': '数据不足'}
        
        df = self.calculate_indicators(df)
        latest = df.iloc[-1]
        prev = df.iloc[-2]
        
        # 综合评分
        score = 0
        reasons = []
        
        # 1. RSI 分析
        rsi = latest['rsi']
        if rsi < 40:
            score += 2
            reasons.append(f'RSI超卖({rsi:.1f})')
        elif rsi > 70:
            score -= 1
            reasons.append(f'RSI超买({rsi:.1f})')
        elif 45 < rsi < 55:
            score += 1
            reasons.append(f'RSI中性偏强({rsi:.1f})')
        
        # 2. MACD 分析
        if latest['macd'] > latest['macd_signal']:
            score += 2
            reasons.append('MACD金叉')
        else:
            score -= 1
            reasons.append('MACD死叉')
        
        # 3. 均线多头
        if latest['close'] > latest['ma_20'] > latest['ma_50']:
            score += 2
            reasons.append('均线多头排列')
        elif latest['close'] < latest['ma_20'] < latest['ma_50']:
            score -= 2
            reasons.append('均线空头排列')
        
        # 4. 成交量放大
        vol_ratio = latest['volume_ratio']
        if vol_ratio > 2:
            score += 2
            reasons.append(f'成交量放大({vol_ratio:.1f}x)')
        elif vol_ratio > 1.5:
            score += 1
            reasons.append(f'成交量增加({vol_ratio:.1f}x)')
        
        # 5. 4小时涨幅
        change_4h = latest['price_change_4h']
        if change_4h > 3:
            score += 1
            reasons.append(f'4小时涨{change_4h:.1f}%')
        
        # 综合评级
        if score >= 5:
            potential = 'strong'  # 强烈推荐
        elif score >= 3:
            potential = 'moderate'  # 中等推荐
        elif score >= 1:
            potential = 'weak'  # 弱推荐
        else:
            potential = 'neutral'  # 中性
        
        return {
            'symbol': symbol,
            'potential': potential,
            'score': score,
            'reasons': reasons,
            'rsi': rsi,
            'volume_ratio': vol_ratio,
            'price_change_4h': change_4h,
            'current_price': latest['close']
        }
    
    def get_crypto_news(self, limit: int = 10) -> List[Dict]:
        """
        获取加密货币新闻
        使用多个免费API尝试
        """
        news_sources = []
        
        # 尝试 CoinGecko API (免费，无需API key)
        try:
            url = "https://api.coingecko.com/api/v3/search/trending"
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                data = response.json()
                for coin in data.get('coins', [])[:limit]:
                    news_sources.append({
                        'name': coin['item']['name'],
                        'symbol': coin['item']['symbol'].upper(),
                        'type': 'trending'
                    })
        except Exception as e:
            logger.warning(f"CoinGecko API 失败: {e}")
        
        return news_sources
    
    def scan_and_analyze(self) -> Dict:
        """
        扫描市场并分析潜在机会
        
        Returns:
            扫描报告
        """
        logger.info("🔍 开始扫描现货市场...")
        
        report = {
            'timestamp': datetime.now().isoformat(),
            'surging_coins': [],
            'opportunities': [],
            'summary': ''
        }
        
        # 1. 寻找暴涨币种 (涨幅 >= 5%)
        logger.info("📊 寻找暴涨币种...")
        surging = self.find_surging_coins(price_change_min=5.0, volume_min=500000)
        
        if not surging:
            logger.info("未发现暴涨币种")
            report['summary'] = "未发现明显暴涨机会"
            return report
        
        report['surging_coins'] = surging[:10]  # 只保留前10
        logger.info(f"发现 {len(surging)} 个暴涨币种")
        
        # 2. 分析每个暴涨币种的后续潜力
        logger.info("📈 分析后续潜力...")
        opportunities = []
        
        for coin in surging[:5]:  # 只分析前5个（避免API限制）
            symbol = coin['symbol']
            
            # 获取社交热度
            trending = self.get_crypto_news(limit=5)
            is_trending = any(c.get('symbol') == symbol.replace('USDT', '') for c in trending)
            
            # 技术分析
            analysis = self.analyze_potential(symbol)
            analysis['24h_change'] = coin['price_change_24h']
            analysis['24h_volume'] = coin['volume_24h']
            analysis['is_trending'] = is_trending
            
            # 计算最终评分
            final_score = analysis['score']
            if is_trending:
                final_score += 2  # 社交热度加分
            
            analysis['final_score'] = final_score
            analysis['recommendation'] = self._get_recommendation(final_score, analysis['potential'])
            
            opportunities.append(analysis)
            
            # 避免API限制
            time.sleep(0.5)
        
        # 按最终评分排序
        opportunities.sort(key=lambda x: x['final_score'], reverse=True)
        report['opportunities'] = opportunities
        
        # 生成摘要
        top_opp = opportunities[0] if opportunities else None
        if top_opp and top_opp['final_score'] >= 4:
            report['summary'] = f"发现机会: {top_opp['symbol']} ({top_opp['recommendation']})"
        else:
            report['summary'] = "暂无强烈推荐机会"
        
        return report
    
    def _get_recommendation(self, score: int, potential: str) -> str:
        """根据评分获取推荐等级"""
        if score >= 7:
            return "⭐⭐⭐ 强烈买入"
        elif score >= 5:
            return "⭐⭐ 建议关注"
        elif score >= 3:
            return "⭐ 可观察"
        elif score >= 1:
            return "观望"
        else:
            return "不推荐"
    
    def format_report(self, report: Dict) -> str:
        """格式化报告为消息"""
        if not report['opportunities']:
            return f"📊 现货扫描结果\n\n⏰ {report['timestamp']}\n\n暂无明显机会"
        
        msg = f"📊 **现货暴涨扫描报告**\n\n⏰ {report['timestamp']}\n\n"
        
        # 显示前3个机会
        for i, opp in enumerate(report['opportunities'][:3], 1):
            emoji = "🟢" if opp['final_score'] >= 5 else "🟡" if opp['final_score'] >= 3 else "⚪"
            rec = opp['recommendation']
            
            msg += f"{emoji} **{i}. {opp['symbol']}**\n"
            msg += f"   📈 24h涨幅: +{opp['24h_change']:.1f}%\n"
            msg += f"   🎯 推荐: {rec}\n"
            msg += f"   📊 评分: {opp['final_score']}分 | RSI: {opp['rsi']:.1f}\n"
            msg += f"   💡 {', '.join(opp['reasons'][:3])}\n\n"
        
        return msg.strip()


def main(send_notification: bool = True):
    """主函数"""
    import os
    webhook = os.getenv('WEBHOOK_URL') or os.getenv('FEISHU_WEBHOOK')
    scanner = SpotScanner(webhook_url=webhook)
    
    print("=" * 60)
    print("🚀 现货暴涨扫描器启动")
    print("=" * 60)
    
    # 执行扫描
    report = scanner.scan_and_analyze()
    
    # 输出报告
    print("\n📋 扫描报告:")
    print(f"时间: {report['timestamp']}")
    print(f"\n暴涨币种数量: {len(report['surging_coins'])}")
    
    if report['opportunities']:
        print("\n🏆 Top 机会:")
        for i, opp in enumerate(report['opportunities'][:3], 1):
            print(f"\n{i}. {opp['symbol']}")
            print(f"   24h涨幅: +{opp['24h_change']:.1f}%")
            print(f"   推荐: {opp['recommendation']}")
            print(f"   评分: {opp['final_score']}分")
            print(f"   原因: {', '.join(opp['reasons'][:3])}")
    
    # 格式化消息（用于发送）
    msg = scanner.format_report(report)
    print("\n" + "=" * 60)
    print("📤 通知消息:")
    print(msg)
    print("=" * 60)
    
    # 发送通知
    if send_notification:
        # 检查是否有值得通知的机会
        has_opportunity = any(opp['final_score'] >= 5 for opp in report['opportunities'])
        
        if has_opportunity:
            print("\n📨 发送飞书通知...")
            success = scanner.send_feishu_notification(msg)
            if success:
                print("✅ 通知已发送")
            else:
                print("⚠️ 通知发送失败（可能未配置webhook）")
        else:
            print("\n⏭️ 机会评分不足，跳过通知")
    
    return report


if __name__ == "__main__":
    main(send_notification=True)
