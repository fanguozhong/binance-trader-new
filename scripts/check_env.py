"""
启动检查脚本 - 验证所有配置和依赖
"""

import sys
import os

# 添加项目根目录到 Python 路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

# 检查 Python 版本
print(f"Python 版本：{sys.version}")
print(f"项目根目录：{project_root}")

# 检查依赖
required_packages = [
    ('binance-connector', 'binance'),  # (package name, import name)
    ('ta', 'ta'),
    ('requests', 'requests'),
    ('snscrape', 'snscrape'),
    ('pandas', 'pandas')
]

print("\n检查依赖包:")
for pkg_name, import_name in required_packages:
    try:
        __import__(import_name)
        print(f"  ✅ {pkg_name}")
    except ImportError:
        print(f"  ❌ {pkg_name} - 请运行：pip install {pkg_name}")

# 检查配置
print("\n检查配置:")
try:
    from config.config import CONFIG
    
    # API 密钥检查
    if CONFIG.api_key == 'YOUR_API_KEY':
        print("  ⚠️  api_key 未设置!")
    else:
        print(f"  ✅ api_key: {CONFIG.api_key[:10]}...")
    
    if CONFIG.api_secret == 'YOUR_API_SECRET':
        print("  ⚠️  api_secret 未设置!")
    else:
        print("  ✅ api_secret 已设置")
    
    # 模型 API 检查
    print(f"  ✅ model_api: {CONFIG.model_api}")
    
except Exception as e:
    print(f"  ❌ 配置导入失败：{e}")

# 检查日志目录
print("\n检查目录:")
for d in ['logs', 'data', 'backtest']:
    if os.path.exists(d):
        print(f"  ✅ {d}/")
    else:
        os.makedirs(d, exist_ok=True)
        print(f"  ✅ {d}/ (已创建)")

print("\n检查完成!")
