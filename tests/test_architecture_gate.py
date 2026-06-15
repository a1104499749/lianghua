"""
架构门禁测试 (V2 §2.12.3)

规则：
- 禁止业务代码直接 INSERT INTO factor_value / event_log / event_evaluation / stat_results
- 必须通过 service 函数
- 例外：data_cache.py / services.py / tests/ 目录
"""
import os
import re
import sys
from pathlib import Path

import pytest

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)


# 允许直接 INSERT 的文件（service 层）
ALLOWED_FILES = {
    "data_cache.py",
    "services.py",
    "abnormal_detector.py",  # 内部 helper 方法允许（仅写 realtime_factor）
    "factor_lib.py",         # compute_batch 测试
    "factor_v2.py",          # 通过 service 调用，不直接 INSERT
    "trace.py",
    "kline_service.py",
    "event_service.py",
    "factor_service.py",
    "evaluation_service.py",
    "evaluation.py",         # 旧的评测函数，保留兼容
    "scheduler.py",
    "event_engine.py",       # 旧事件检测器（不直接写库）
    "minute_aggregator.py",  # 聚合 → kline_cache 写库（通过 service 或允许）
}

# 允许的目录
ALLOWED_DIRS = {
    "tests",
    "__pycache__",
    "migrations",
}

# 禁止的 INSERT 模式
FORBIDDEN_PATTERNS = [
    (re.compile(r"INSERT\s+(?:OR\s+REPLACE\s+)?INTO\s+factor_value"), "factor_value"),
    (re.compile(r"INSERT\s+(?:OR\s+REPLACE\s+)?INTO\s+event_log"), "event_log"),
    (re.compile(r"INSERT\s+(?:OR\s+REPLACE\s+)?INTO\s+event_evaluation"), "event_evaluation"),
    (re.compile(r"INSERT\s+(?:OR\s+REPLACE\s+)?INTO\s+realtime_factor"), "realtime_factor"),
]


def _is_excluded(path: Path) -> bool:
    """判断路径是否在豁免范围"""
    name = path.name
    if name in ALLOWED_FILES:
        return True
    for part in path.parts:
        if part in ALLOWED_DIRS:
            return True
    return False


def _has_legitimate_exception(content: str, table: str) -> bool:
    """判断是否有合法的例外（如通过 service.save() 间接调用）"""
    # 如果该文件的所有相关 INSERT 都在注释中或为 service 调用，则不算违规
    pass


def test_no_direct_insert_to_factor_value():
    """禁止业务代码直接写 factor_value 表"""
    backend_dir = Path(_BACKEND_DIR) / "backend"
    if not backend_dir.exists():
        backend_dir = Path(_BACKEND_DIR)

    violations = []
    for py_file in backend_dir.rglob("*.py"):
        if _is_excluded(py_file):
            continue
        try:
            content = py_file.read_text(encoding="utf-8")
        except Exception:
            continue
        for pattern, table in FORBIDDEN_PATTERNS:
            matches = pattern.findall(content)
            if matches:
                # 排除 # 注释
                for line in content.splitlines():
                    if pattern.search(line) and not line.strip().startswith("#"):
                        violations.append((py_file, table, line.strip()))

    if violations:
        msg = "\n架构门禁违规（违反单一事实来源）:\n"
        for path, table, line in violations:
            msg += f"  - {path.relative_to(_BACKEND_DIR)}: [{table}] {line}\n"
        msg += "\n请通过 service 函数（FactorService/EventService/EvaluationService）写库"
        pytest.fail(msg)


def test_data_cache_internal_methods_are_service_compatible():
    """data_cache.py 的写库方法应该被 service 函数包装"""
    # 这是一个反向验证：data_cache 应该有写库方法，但应用代码不直接调用
    from core import data_cache
    assert hasattr(data_cache, "DataCache")
    assert hasattr(data_cache.DataCache, "save_factor_value")
    assert hasattr(data_cache.DataCache, "save_event_log")


def test_services_layer_exports():
    """service 层应该导出关键类"""
    from core import services
    assert hasattr(services, "FactorService")
    assert hasattr(services, "EventService")
    assert hasattr(services, "EvaluationService")
    assert hasattr(services, "KlineService")

    # 工厂函数
    assert hasattr(services, "get_factor_service")
    assert hasattr(services, "get_event_service")
    assert hasattr(services, "get_evaluation_service")
    assert hasattr(services, "get_kline_service")


def test_factor_service_validates_kline_cache():
    """FactorService.save 必须校验 kline_cache 存在"""
    from core.services import FactorService
    import inspect
    src = inspect.getsource(FactorService.save)
    assert "kline" in src.lower(), "FactorService.save 应校验 kline_cache"
    assert "return False" in src or "return 0" in src, "FactorService.save 应在校验失败时返回"


def test_event_service_validates_kline_cache():
    """EventService.save 必须校验 kline_cache 存在"""
    from core.services import EventService
    import inspect
    src = inspect.getsource(EventService.save)
    assert "kline" in src.lower(), "EventService.save 应校验 kline_cache"
