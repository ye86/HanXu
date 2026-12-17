"""一条命令复验归档版，所有测试仅用本地数据。"""
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
for path in ("check_standard.py", "verify.py", "database_demo.py", "integration.py"):
    result = subprocess.run([sys.executable, "-B", "tools/" + path], cwd=root)
    if result.returncode:
        sys.exit(result.returncode)
print("PASS")
