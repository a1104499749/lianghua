"""通用工具函数（JSON 转换、健康探针等）。"""
from __future__ import annotations

from typing import Any


def to_json_safe(obj: Any) -> Any:
    """递归转换 numpy/pandas 类型为 JSON 可序列化类型。"""
    try:
        import numpy as np
    except ImportError:
        np = None
    try:
        import pandas as pd
    except ImportError:
        pd = None
    from datetime import datetime

    if np is not None and isinstance(obj, np.ndarray):
        return obj.tolist()
    if np is not None and isinstance(obj, np.bool_):
        return bool(obj)
    if np is not None and isinstance(obj, np.integer):
        return int(obj)
    if np is not None and isinstance(obj, np.floating):
        return float(obj)
    if pd is not None and isinstance(obj, pd.Timestamp):
        return str(obj)
    if pd is not None and isinstance(obj, pd.Series):
        return to_json_safe(obj.to_dict())
    if pd is not None and isinstance(obj, pd.DataFrame):
        return to_json_safe(obj.to_dict(orient="records"))
    if isinstance(obj, dict):
        return {k: to_json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_json_safe(i) for i in obj]
    if isinstance(obj, datetime):
        return obj.isoformat()
    if pd is not None:
        try:
            if pd.isna(obj):
                return None
        except (TypeError, ValueError):
            pass
    return obj


def health_snapshot() -> dict:
    """健康检查快照（供 /health 端点）。"""
    from .service_providers import get_market_data_repository

    repo = get_market_data_repository()
    db_path = getattr(repo, "db_path", None) or getattr(
        getattr(repo, "cache_repo", None), "db_path", "unknown"
    )
    return {
        "framework": "FastAPI + DDD",
        "repo_db_path": db_path,
        "repo_ready": True,
        "futu_available": repo.is_futu_available() if hasattr(repo, "is_futu_available") else False,
    }
