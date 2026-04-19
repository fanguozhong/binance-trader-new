"""
配置管理模块
"""

import os
from typing import Dict, Any
import json


class Config:
    """配置类"""
    
    def __init__(self, api_key, api_secret, symbol="BTCUSDT", leverage=5, test_mode=True,
                 daily_loss_limit=0.05, max_position_size=0.3, max_risk_per_trade=0.02,
                 webhook_url=None, model_api="https://aigw-gzgy2.cucloud.cn:8443/v1/chat/completions",
                 model_key=None, log_level="INFO"):
        self.api_key = api_key
        self.api_secret = api_secret
        self.symbol = symbol
        self.leverage = leverage
        self.test_mode = test_mode
        self.daily_loss_limit = daily_loss_limit
        self.max_position_size = max_position_size
        self.max_risk_per_trade = max_risk_per_trade
        self.webhook_url = webhook_url
        self.model_api = model_api
        self.model_key = model_key
        self.log_level = log_level
    
    @classmethod
    def from_env(cls) -> 'Config':
        """从环境变量加载配置"""
        return cls(
            api_key=os.getenv('API_KEY', ''),
            api_secret=os.getenv('API_SECRET', ''),
            symbol=os.getenv('SYMBOL', 'BTCUSDT'),
            leverage=int(os.getenv('LEVERAGE', '5')),
            test_mode=os.getenv('TEST_MODE', 'true').lower() == 'true',
            daily_loss_limit=float(os.getenv('DAILY_LOSS_LIMIT', '0.05')),
            max_position_size=float(os.getenv('MAX_POSITION_SIZE', '0.3')),
            max_risk_per_trade=float(os.getenv('MAX_RISK_PER_TRADE', '0.02')),
            webhook_url=os.getenv('WEBHOOK_URL'),
            model_api=os.getenv('MODEL_API', 'https://aigw-gzgy2.cucloud.cn:8443/v1/chat/completions'),
            model_key=os.getenv('MODEL_KEY'),
            log_level=os.getenv('LOG_LEVEL', 'INFO')
        )
    
    @classmethod
    def from_file(cls, filepath: str) -> 'Config':
        """从 JSON 文件加载配置"""
        try:
            with open(filepath, 'r') as f:
                data = json.load(f)
            return cls(**data)
        except Exception as e:
            print(f"加载配置文件失败：{e}")
            return cls.from_env()
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'api_key': self.api_key,
            'api_secret': self.api_secret,
            'symbol': self.symbol,
            'leverage': self.leverage,
            'test_mode': self.test_mode,
            'daily_loss_limit': self.daily_loss_limit,
            'max_position_size': self.max_position_size,
            'max_risk_per_trade': self.max_risk_per_trade,
            'webhook_url': self.webhook_url,
            'model_api': self.model_api,
            'model_key': self.model_key,
            'log_level': self.log_level
        }


# 导出 CONFIG 对象
CONFIG = Config.from_env()
