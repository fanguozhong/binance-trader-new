from binance import Client
import os

def get_usdt_symbols():
    client = Client()
    exchange_info = client.futures_exchange_info()
    symbols = [item['symbol'] for item in exchange_info['symbols'] 
              if item['quoteAsset'] == 'USDT' and item['status'] == 'TRADING']
    print(f'共找到 {len(symbols)} 个 USDT 合约交易对')
    
    # 保存到文件
    os.makedirs('data', exist_ok=True)
    with open('data/symbols_usdt.txt', 'w') as f:
        f.write('\n'.join(symbols))
    
    return symbols

if __name__ == '__main__':
    get_usdt_symbols()