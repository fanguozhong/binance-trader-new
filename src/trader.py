"""
交易执行模块 - 增强版
功能：
- 根据信号下单 (maker/taker 模式)
- 设置止盈止损
- 监控订单
- Webhook 通知
"""

from binance.client import Client
import requests
import json
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


class Trader:
    def __init__(self, client, symbol='BTCUSDT', leverage=5, test_mode=True, webhook_url=None):
        self.client = client
        self.symbol = symbol
        self.leverage = leverage  # 保存杠杆设置
        self.test_mode = test_mode
        self.webhook_url = webhook_url  # Webhook 通知地址
        
        if not test_mode:
            # 设置杠杆 (实盘模式)
            self.client.futures_change_leverage(symbol=symbol, leverage=leverage)

    def place_order(self, signal, amount=10, order_type='market', price=None):
        """
        下单
        
        Args:
            signal: 交易信号 (strong_buy/buy/strong_sell/sell)
            amount: 交易数量
            order_type: 订单类型 ('market'=市价单，'limit'=限价单/maker)
            price: 限价单价格 (order_type='limit' 时必需)
        
        Returns:
            订单信息 dict 或 None
        """
        if signal in ['strong_buy', 'buy']:
            side = 'BUY'
        elif signal in ['strong_sell', 'sell']:
            side = 'SELL'
        else:
            return None

        if self.test_mode:
            order_info = {
                'orderId': f'simulated_{datetime.now().strftime("%H%M%S")}',
                'side': side,
                'qty': amount,
                'type': order_type.upper(),
                'price': price if order_type == 'limit' else None,
                'symbol': self.symbol
            }
            order_desc = f"{'买入' if side == 'BUY' else '卖出'} {amount} {self.symbol}"
            if order_type == 'limit':
                order_desc += f" @ ${price} (Maker)"
            else:
                order_desc += f" (Market/Taker)"
            print(f"🧪 [模拟] {order_desc}")
            
            # 发送 Webhook 通知
            self._send_webhook('order_placed', order_info)
            return order_info

        try:
            # 市价单 (Taker)
            if order_type == 'market':
                order = self.client.futures_create_order(
                    symbol=self.symbol,
                    side=side,
                    type='MARKET',
                    quantity=amount
                )
                print(f"✅ [Market/Taker] 已下单：{side} {amount} {self.symbol}")
            
            # 限价单 (Maker)
            elif order_type == 'limit':
                if price is None:
                    raise ValueError("限价单必须指定价格")
                
                # Maker 订单：挂单等待成交
                order = self.client.futures_create_order(
                    symbol=self.symbol,
                    side=side,
                    type='LIMIT',
                    quantity=amount,
                    price=price,
                    timeInForce='GTC'  # Good Till Cancel
                )
                print(f"✅ [Limit/Maker] 已挂单：{side} {amount} {self.symbol} @ ${price}")
            
            # 发送 Webhook 通知
            self._send_webhook('order_placed', {
                'orderId': order.get('orderId'),
                'side': side,
                'qty': amount,
                'type': order_type,
                'price': price,
                'symbol': self.symbol
            })
            
            return order
            
        except Exception as e:
            print(f"❌ 下单失败：{e}")
            self._send_webhook('order_failed', {'error': str(e), 'side': side, 'symbol': self.symbol})
            return None

    def set_stop_loss_take_profit(self, order_id, entry_price, side, sl_percent=2, tp_percent=4):
        """设置止盈止损"""
        if side == 'BUY':
            sl_price = entry_price * (1 - sl_percent / 100)
            tp_price = entry_price * (1 + tp_percent / 100)
        else:
            sl_price = entry_price * (1 + sl_percent / 100)
            tp_price = entry_price * (1 - tp_percent / 100)

        if self.test_mode:
            print(f"🧪 [模拟] 设置止损：${sl_price:.2f}, 止盈：${tp_price:.2f}")
            
            # 发送 Webhook 通知
            self._send_webhook('stop_loss_take_profit_set', {
                'order_id': order_id,
                'entry_price': entry_price,
                'stop_loss': sl_price,
                'take_profit': tp_price
            })
            return True

        try:
            # 设置止损单
            self.client.futures_create_order(
                symbol=self.symbol,
                side='SELL' if side == 'BUY' else 'BUY',
                type='STOP_MARKET',
                stopPrice=sl_price,
                closePosition=True
            )
            # 设置止盈单
            self.client.futures_create_order(
                symbol=self.symbol,
                side='SELL' if side == 'BUY' else 'BUY',
                type='TAKE_PROFIT_MARKET',
                stopPrice=tp_price,
                closePosition=True
            )
            
            print(f"✅ 止盈止损已设置 - SL: ${sl_price:.2f}, TP: ${tp_price:.2f}")
            
            # 发送 Webhook 通知
            self._send_webhook('stop_loss_take_profit_set', {
                'order_id': order_id,
                'entry_price': entry_price,
                'stop_loss': sl_price,
                'take_profit': tp_price
            })
            
            return True
        except Exception as e:
            print(f"❌ 设置止盈止损失败：{e}")
            self._send_webhook('stop_loss_take_profit_failed', {'error': str(e)})
            return False
    
    def close_position(self, symbol=None):
        """平仓"""
        symbol = symbol or self.symbol
        
        if self.test_mode:
            print(f"🧪 [模拟] 平仓 {symbol}")
            self._send_webhook('position_closed', {'symbol': symbol, 'test_mode': True})
            return True

        try:
            positions = self.client.futures_position_information(symbol=symbol)
            for pos in positions:
                amount = float(pos['positionAmt'])
                if amount != 0:
                    side = 'SELL' if amount > 0 else 'BUY'
                    order = self.client.futures_create_order(
                        symbol=symbol,
                        side=side,
                        type='MARKET',
                        quantity=abs(amount),
                        reduceOnly=True
                    )
                    print(f"✅ 已平仓：{side} {abs(amount)} {symbol}")
                    
                    # 发送 Webhook 通知
                    self._send_webhook('position_closed', {
                        'symbol': symbol,
                        'side': side,
                        'amount': abs(amount),
                        'order_id': order.get('orderId')
                    })
                    return True
            print("ℹ️  无持仓可平")
            return False
        except Exception as e:
            print(f"❌ 平仓失败：{e}")
            self._send_webhook('close_position_failed', {'error': str(e), 'symbol': symbol})
            return False

    def _send_webhook(self, event_type, data):
        """
        发送 Webhook 通知
        
        Args:
            event_type: 事件类型 (order_placed, order_filled, position_closed, etc.)
            data: 事件数据 dict
        """
        if not self.webhook_url:
            return  # 未配置 Webhook URL 则不发送
        
        payload = {
            'event': event_type,
            'timestamp': datetime.now().isoformat(),
            'symbol': self.symbol,
            'data': data
        }
        
        try:
            response = requests.post(
                self.webhook_url,
                json=payload,
                headers={'Content-Type': 'application/json'},
                timeout=5
            )
            if response.status_code == 200:
                print(f"📬 Webhook 通知已发送：{event_type}")
            else:
                print(f"⚠️ Webhook 发送失败：{response.status_code} - {response.text}")
        except Exception as e:
            print(f"⚠️ Webhook 发送异常：{e}")
    
    def get_order_status(self, order_id):
        """查询订单状态"""
        if self.test_mode:
            return {'status': 'FILLED', 'orderId': order_id}
        
        try:
            order = self.client.futures_get_order(symbol=self.symbol, orderId=order_id)
            return {
                'status': order['status'],
                'orderId': order['orderId'],
                'executedQty': order['executedQty'],
                'avgPrice': order.get('avgPrice', 0)
            }
        except Exception as e:
            print(f"查询订单状态失败：{e}")
            return None
    
    def cancel_order(self, order_id):
        """取消订单"""
        if self.test_mode:
            print(f"🧪 [模拟] 取消订单 {order_id}")
            return True
        
        try:
            result = self.client.futures_cancel_order(symbol=self.symbol, orderId=order_id)
            print(f"✅ 订单已取消：{order_id}")
            self._send_webhook('order_cancelled', {'order_id': order_id})
            return result
        except Exception as e:
            print(f"❌ 取消订单失败：{e}")
            return False

    def get_position(self):
        """
        获取当前持仓信息
        
        Returns:
            dict: 持仓信息 {'symbol': str, 'side': str, 'amount': float, 'entry_price': float}
                  无持仓时返回 {'symbol': str, 'side': None, 'amount': 0, 'entry_price': 0}
        """
        # 确保 leverage 属性存在
        leverage = getattr(self, 'leverage', 5)
        
        default_position = {
            'symbol': self.symbol,
            'side': None,
            'amount': 0,
            'entry_price': 0,
            'unrealized_pnl': 0,
            'leverage': leverage
        }
        
        if self.test_mode:
            # 测试模式下返回模拟的空持仓
            logger.info("🧪 [模拟] 获取持仓信息 - 当前无持仓")
            return default_position
        
        try:
            # 获取持仓信息
            positions = self.client.futures_position_information(symbol=self.symbol)
            
            for pos in positions:
                amount = float(pos.get('positionAmt', 0))
                if amount != 0:
                    entry_price = float(pos.get('entryPrice', 0))
                    unrealized_pnl = float(pos.get('unRealizedProfit', 0))
                    
                    position_info = {
                        'symbol': pos['symbol'],
                        'side': 'LONG' if amount > 0 else 'SHORT',
                        'amount': abs(amount),
                        'entry_price': entry_price,
                        'unrealized_pnl': unrealized_pnl,
                        'leverage': int(pos.get('leverage', getattr(self, 'leverage', 5)))
                    }
                    logger.info(f"📊 当前持仓: {position_info['side']} {position_info['amount']} @ ${position_info['entry_price']:.4f}")
                    return position_info
            
            logger.info("📊 当前无持仓")
            return default_position
            
        except Exception as e:
            logger.error(f"❌ 获取持仓信息失败: {e}")
            return default_position

    def has_position(self):
        """
        检查是否有活跃持仓
        
        Returns:
            bool: 有持仓返回True，无持仓返回False
        """
        position = self.get_position()
        return position['amount'] > 0

    def get_position_side(self):
        """
        获取当前持仓方向
        
        Returns:
            str: 'LONG', 'SHORT', 或 None (无持仓)
        """
        position = self.get_position()
        return position['side']
