"""
风险管理模块
功能：
- 最大仓位控制
- 每日亏损限制
- 单笔交易风险控制
- 账户健康度检查
"""

import json
import logging
from datetime import datetime, date
from typing import Dict, Optional

logger = logging.getLogger(__name__)

class RiskManager:
    def __init__(self, config: Dict = None, account_balance: float = 1000):
        self.config = config or {}
        self.account_balance = account_balance
        self.daily_loss_limit = self.config.get('daily_loss_limit', 0.05)  # 默认5%
        self.max_position_size = self.config.get('max_position_size', 0.3)  # 默认30%
        self.max_risk_per_trade = self.config.get('max_risk_per_trade', 0.02)  # 默认2%
        
        # 每日亏损跟踪
        self.daily_pnl_file = 'data/daily_pnl.json'
        self.daily_pnl = self._load_daily_pnl()
    
    def _load_daily_pnl(self) -> Dict:
        """加载每日盈亏数据"""
        try:
            with open(self.daily_pnl_file, 'r') as f:
                data = json.load(f)
                # 检查是否是今天的数据
                today = date.today().isoformat()
                if data.get('date') == today:
                    return data
                else:
                    # 如果不是今天的数据，重置
                    return {
                        'date': today,
                        'total_pnl': 0,
                        'trades': []
                    }
        except FileNotFoundError:
            return {
                'date': date.today().isoformat(),
                'total_pnl': 0,
                'trades': []
            }
        except Exception as e:
            logger.error(f"加载每日盈亏数据失败: {e}")
            return {
                'date': date.today().isoformat(),
                'total_pnl': 0,
                'trades': []
            }
    
    def _save_daily_pnl(self):
        """保存每日盈亏数据"""
        try:
            with open(self.daily_pnl_file, 'w') as f:
                json.dump(self.daily_pnl, f, indent=2)
        except Exception as e:
            logger.error(f"保存每日盈亏数据失败: {e}")
    
    def update_pnl(self, trade_pnl: float, trade_info: Dict):
        """更新盈亏数据"""
        self.daily_pnl['total_pnl'] += trade_pnl
        self.daily_pnl['trades'].append({
            'timestamp': datetime.now().isoformat(),
            'pnl': trade_pnl,
            **trade_info
        })
        self._save_daily_pnl()
    
    def check_daily_loss_limit(self) -> bool:
        """检查是否超过每日亏损限制"""
        max_loss = self.account_balance * self.daily_loss_limit
        if self.daily_pnl['total_pnl'] < -max_loss:
            logger.warning(f"已超过每日亏损限制: 当前亏损 {-self.daily_pnl['total_pnl']:.2f}, 限制 {-max_loss:.2f}")
            return False
        return True
    
    def check_position_size(self, position_size: float, entry_price: float) -> bool:
        """检查仓位大小是否合理"""
        max_position_value = self.account_balance * self.max_position_size
        position_value = position_size * entry_price
        
        if position_value > max_position_value:
            logger.warning(f"仓位过大: 当前 {position_value:.2f}, 限制 {max_position_value:.2f}")
            return False
        return True
    
    def calculate_position_size(self, signal: Dict, entry_price: float, stop_loss_price: float) -> float:
        """
        计算合理的仓位大小
        
        Args:
            signal: 交易信号
            entry_price: 入场价格
            stop_loss_price: 止损价格
        
        Returns:
            交易数量
        """
        try:
            # 基于账户余额和风险的仓位计算
            risk_amount = self.account_balance * self.max_risk_per_trade  # 每笔交易最大风险金额
            risk_per_unit = abs(entry_price - stop_loss_price)  # 每单位风险
            
            if risk_per_unit == 0:
                logger.warning("止损价格与入场价格相同，无法计算仓位")
                return 0
            
            # 计算基于风险的仓位
            position_size_by_risk = risk_amount / risk_per_unit
            
            # 基于信号信心的仓位调整
            confidence_multiplier = 0.5 + (signal['confidence'] - 0.5) * 2  # 0.5-1.5倍
            
            # 基于信号类型的仓位调整
            signal_multiplier = 1.0
            if signal['signal'] == 'strong_buy':
                signal_multiplier = 1.5
            elif signal['signal'] == 'strong_sell':
                signal_multiplier = 1.5
            elif signal['signal'] == 'buy':
                signal_multiplier = 1.2
            elif signal['signal'] == 'sell':
                signal_multiplier = 1.2
            
            # 计算最终仓位
            target_size = position_size_by_risk * confidence_multiplier * signal_multiplier
            
            # 应用最大仓位限制
            max_position_size = (self.account_balance * self.max_position_size) / entry_price
            final_size = min(target_size, max_position_size)
            
            logger.info(f"计算仓位: 基于风险 {position_size_by_risk:.4f}, 最终 {final_size:.4f}")
            return final_size
        
        except Exception as e:
            logger.error(f"计算仓位失败: {e}")
            return 0
    
    def check_account_health(self) -> Dict:
        """检查账户健康状况"""
        health = {
            'healthy': True,
            'issues': [],
            'warnings': []
        }
        
        # 检查每日亏损
        if not self.check_daily_loss_limit():
            health['healthy'] = False
            health['issues'].append('已超过每日亏损限制')
        
        # 检查账户余额
        if self.account_balance < 100:  # 假设最低余额为100
            health['healthy'] = False
            health['issues'].append('账户余额过低')
        
        # 检查保证金充足率
        # 这里需要从交易所获取实际数据
        # 临时用简单逻辑
        if self.account_balance < 500:
            health['warnings'].append('账户余额较低，注意风险')
        
        return health
    
    def get_max_position_size(self) -> float:
        """获取最大允许仓位"""
        return (self.account_balance * self.max_position_size)