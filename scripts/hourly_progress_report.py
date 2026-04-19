#!/usr/bin/env python3
"""
项目进展汇报脚本 - 每小时自动生成进展报告
"""

import subprocess
import json
from datetime import datetime
from pathlib import Path

PROJECT_DIR = Path("/root/.openclaw/workspace/binance-trader-new")

def run_check():
    """运行环境检查"""
    result = subprocess.run(
        ["python3", "scripts/check_env.py"],
        cwd=PROJECT_DIR,
        capture_output=True,
        text=True
    )
    return result.returncode == 0

def get_git_status():
    """获取 git 提交状态"""
    try:
        result = subprocess.run(
            ["git", "log", "--oneline", "-5"],
            cwd=PROJECT_DIR,
            capture_output=True,
            text=True
        )
        return result.stdout.strip()
    except:
        return "未初始化 git 仓库"

def check_recent_changes():
    """检查最近 24 小时的文件变更"""
    import os
    import time
    
    changes = []
    now = time.time()
    twenty_four_hours = now - 86400
    
    for py_file in PROJECT_DIR.glob("**/*.py"):
        mtime = py_file.stat().st_mtime
        if mtime > twenty_four_hours:
            rel_path = py_file.relative_to(PROJECT_DIR)
            changes.append(f"{rel_path} ({datetime.fromtimestamp(mtime).strftime('%H:%M')})")
    
    return changes

def generate_report():
    """生成进展报告"""
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    
    env_ok = run_check()
    recent_changes = check_recent_changes()
    git_status = get_git_status()
    
    report = f"""📊 **Binance Trader 项目进展汇报**
⏰ 时间：{now}

---

### 环境状态
{"✅ 环境检查通过" if env_ok else "❌ 环境检查失败"}

### 今日进展
"""
    
    if recent_changes:
        for change in recent_changes[:5]:  # 最多显示 5 个
            report += f"- {change}\n"
    else:
        report += "- 无新增变更\n"
    
    report += f"""
### 最近提交
```
{git_status}
```

### 下一步建议
1. 完成测试脚本迁移
2. 配置测试网 API
3. 运行回测验证

---
_下次汇报：1 小时后_
"""
    
    return report

if __name__ == "__main__":
    report = generate_report()
    print(report)
    
    # 输出到文件，供其他系统读取
    report_file = PROJECT_DIR.parent / "hourly_report.md"
    report_file.write_text(report)
    print(f"\n报告已保存至：{report_file}")
