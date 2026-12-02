"""pytest 引导：保证从任意 cwd 启动 pytest 都能导入 backend/app 包。"""
import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parent
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))
