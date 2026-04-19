#!/usr/bin/env python3
"""
测试网连接验证脚本
"""

import sys
import os
import requests
import logging

# 设置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_testnet_connection():
    """测试 Binance 测试网连接"""
    
    testnet_url = "https://testnet.binancefuture.com"
    
    logger.info("🧪 开始测试 Binance 测试网连接...")
    logger.info(f"测试网端点：{testnet_url}")
    
    try:
        # 测试 1: 获取服务器时间
        logger.info("\n📌 测试 1: 获取服务器时间...")
        response = requests.get(f"{testnet_url}/fapi/v1/time", timeout=10)
        if response.status_code == 200:
            data = response.json()
            logger.info(f"✅ 服务器时间：{data.get('serverTime', 'N/A')}")
        else:
            logger.error(f"❌ 获取时间失败：{response.status_code}")
            return False
        
        # 测试 2: 获取交易对信息
        logger.info("\n📌 测试 2: 获取 BTCUSDT 交易对信息...")
        response = requests.get(f"{testnet_url}/fapi/v1/exchangeInfo", timeout=10)
        if response.status_code == 200:
            data = response.json()
            symbols = [s for s in data['symbols'] if s['symbol'] == 'BTCUSDT']
            if symbols:
                logger.info(f"✅ 找到 BTCUSDT 交易对")
                logger.info(f"   最小下单量：{symbols[0]['filters'][2].get('minQty', 'N/A')}")
            else:
                logger.warning("⚠️  未找到 BTCUSDT 交易对")
        else:
            logger.error(f"❌ 获取交易对信息失败：{response.status_code}")
            return False
        
        # 测试 3: 获取 K 线数据
        logger.info("\n📌 测试 3: 获取 K 线数据...")
        response = requests.get(
            f"{testnet_url}/fapi/v1/klines",
            params={'symbol': 'BTCUSDT', 'interval': '1h', 'limit': 10},
            timeout=10
        )
        if response.status_code == 200:
            data = response.json()
            logger.info(f"✅ 成功获取 {len(data)} 条 K 线数据")
            if data:
                logger.info(f"   最新收盘价：{data[-1][4]}")
        else:
            logger.error(f"❌ 获取 K 线数据失败：{response.status_code}")
            return False
        
        logger.info("\n" + "="*60)
        logger.info("✅ 所有测试网连接测试通过！")
        logger.info("="*60)
        return True
        
    except requests.exceptions.Timeout:
        logger.error("❌ 连接超时，请检查网络")
        return False
    except Exception as e:
        logger.error(f"❌ 测试失败：{e}")
        return False

if __name__ == "__main__":
    success = test_testnet_connection()
    sys.exit(0 if success else 1)
