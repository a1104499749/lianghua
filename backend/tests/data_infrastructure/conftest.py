"""数据基础设施层测试配置。"""
from __future__ import annotations

import sys
import os

# 确保 backend/ 在 sys.path
_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)
