import sys
from pathlib import Path

# 让测试可以直接 import webtest（code/ 是包所在目录）
CODE_DIR = Path(__file__).resolve().parents[1]
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))
