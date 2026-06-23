"""
数据仓储模块（Phase 1 — DAGKLineRepository）

基于 DAG 引擎的 K 线仓储实现，对领域层透明。
"""
from __future__ import annotations

from data_infrastructure.repositories.kline_repository import DAGKLineRepository

__all__ = [
    "DAGKLineRepository",
]
