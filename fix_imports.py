import sys

# Read the file
with open('main.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Find and replace the imports section
old_imports = '''import sys
import os
import time
import logging
from datetime import datetime
import json

# 添加项目根目录到 Python 路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))'''

new_imports = '''import sys
import os
import time
import logging
from datetime import datetime
import json
import pandas as pd

# 添加项目根目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))'''

if old_imports in content:
    content = content.replace(old_imports, new_imports)
    with open('main.py', 'w', encoding='utf-8') as f:
        f.write(content)
    print("✅ Fixed imports in main.py")
else:
    print("❌ Could not find the import section to replace")
    sys.exit(1)
