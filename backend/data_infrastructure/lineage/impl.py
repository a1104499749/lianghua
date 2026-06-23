"""
血缘追踪器实现（Phase 2 — LineageTrackerImpl）

使用内存 SQLite 存储血缘记录，支持：
- 记录血缘（生成 UUID lineage_id）
- 获取指定资产指定版本的血缘记录
- 溯源查询（递归获取所有上游资产）
- 影响分析（递归获取所有下游受影响资产）
- 版本对比（比较两个版本的血缘差异）
- 条件查询（按资产类型、计算引擎、时间范围等）

Phase 2 先用内存实现，Phase 3 再切换到持久化存储。
"""
from __future__ import annotations

import threading
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Set, Tuple

from data_infrastructure.lineage.tracker import LineageRecord, ProcessingStep


class LineageTrackerImpl:
    """血缘追踪器实现（内存 SQLite 方案）

    实现 LineageTracker Protocol，使用内存字典存储血缘记录。
    Phase 2 验证设计，Phase 3 可无缝切换到 SQLite 持久化。

    存储结构：
        _records: {lineage_id: LineageRecord}
        _asset_versions: {asset_id: {version: lineage_id}}
        _downstream_index: {asset_id: set(downstream_asset_id)}

    线程安全：所有公共方法均线程安全。
    """

    def __init__(self) -> None:
        """初始化血缘追踪器"""
        # 主存储：lineage_id -> LineageRecord
        self._records: Dict[str, LineageRecord] = {}
        # 资产版本索引：asset_id -> {version: lineage_id}
        self._asset_versions: Dict[str, Dict[int, str]] = {}
        # 下游索引（用于影响分析）：upstream_asset_id -> set(downstream_asset_id)
        self._downstream_index: Dict[str, Set[str]] = {}
        # 锁
        self._lock = threading.RLock()

    # ────────── 核心方法 ──────────

    def record_lineage(self, record: LineageRecord) -> str:
        """记录血缘

        生成 lineage_id（UUID），存储记录，建立索引。

        Args:
            record: 血缘记录（lineage_id 可为空，会自动生成）

        Returns:
            lineage_id: 血缘记录唯一 ID
        """
        with self._lock:
            # 生成 lineage_id（如果没有的话）
            if not record.lineage_id:
                record.lineage_id = f"lin-{uuid.uuid4().hex[:12]}"

            lineage_id = record.lineage_id

            # 存储记录
            self._records[lineage_id] = record

            # 建立资产版本索引
            if record.asset_id not in self._asset_versions:
                self._asset_versions[record.asset_id] = {}
            self._asset_versions[record.asset_id][record.version] = lineage_id

            # 建立下游索引（从 upstream_assets 反向建立）
            for upstream_id, _ in record.upstream_assets:
                if upstream_id not in self._downstream_index:
                    self._downstream_index[upstream_id] = set()
                self._downstream_index[upstream_id].add(record.asset_id)

            return lineage_id

    def get_lineage(
        self, asset_id: str, version: Optional[int] = None
    ) -> Optional[LineageRecord]:
        """获取指定资产的血缘记录

        Args:
            asset_id: 数据资产唯一标识
            version: 指定版本号，None 表示最新版本

        Returns:
            LineageRecord，无记录则返回 None
        """
        with self._lock:
            versions = self._asset_versions.get(asset_id)
            if not versions:
                return None

            if version is not None:
                lineage_id = versions.get(version)
            else:
                # 取最新版本（最大版本号）
                latest_version = max(versions.keys())
                lineage_id = versions[latest_version]

            if lineage_id is None:
                return None

            record = self._records.get(lineage_id)
            return record

    def get_upstream(
        self, asset_id: str, version: Optional[int] = None
    ) -> List[Tuple[str, int]]:
        """溯源查询：获取上游资产

        递归获取所有上游依赖资产（多级）。

        Args:
            asset_id: 数据资产唯一标识
            version: 指定版本号，None 表示最新版本

        Returns:
            上游资产列表 [(asset_id, version)]，去重
        """
        with self._lock:
            result: List[Tuple[str, int]] = []
            visited: Set[str] = set()  # 已访问的 asset_id（防止循环）
            self._get_upstream_recursive(asset_id, version, result, visited)
            return result

    def _get_upstream_recursive(
        self,
        asset_id: str,
        version: Optional[int],
        result: List[Tuple[str, int]],
        visited: Set[str],
    ) -> None:
        """递归获取上游资产（内部方法，调用方需持锁）

        Args:
            asset_id: 资产 ID
            version: 版本号
            result: 结果列表（累积）
            visited: 已访问集合（防止循环）
        """
        if asset_id in visited:
            return
        visited.add(asset_id)

        record = self._get_lineage_unlocked(asset_id, version)
        if record is None:
            return

        for upstream_id, upstream_version in record.upstream_assets:
            if upstream_id not in visited:
                result.append((upstream_id, upstream_version))
                # 递归查询上游的上游
                self._get_upstream_recursive(upstream_id, upstream_version, result, visited)

    def get_downstream(
        self, asset_id: str, version: Optional[int] = None
    ) -> List[Tuple[str, int]]:
        """影响分析：获取下游受影响的资产

        递归获取所有下游依赖资产（多级）。

        Args:
            asset_id: 数据资产唯一标识
            version: 指定版本号，None 表示最新版本
                （注：下游影响分析通常不区分版本，返回所有依赖该资产的下游）

        Returns:
            下游资产列表 [(asset_id, version)]，去重
        """
        with self._lock:
            result: List[Tuple[str, int]] = []
            visited: Set[str] = set()
            self._get_downstream_recursive(asset_id, version, result, visited)
            return result

    def _get_downstream_recursive(
        self,
        asset_id: str,
        version: Optional[int],
        result: List[Tuple[str, int]],
        visited: Set[str],
    ) -> None:
        """递归获取下游资产（内部方法，调用方需持锁）

        Args:
            asset_id: 资产 ID
            version: 版本号（用于获取该资产的最新下游版本）
            result: 结果列表（累积）
            visited: 已访问集合（防止循环）
        """
        if asset_id in visited:
            return
        visited.add(asset_id)

        downstream_ids = self._downstream_index.get(asset_id, set())
        for ds_id in downstream_ids:
            if ds_id in visited:
                continue
            # 获取下游资产的最新版本
            ds_versions = self._asset_versions.get(ds_id)
            if not ds_versions:
                continue
            ds_latest_version = max(ds_versions.keys())
            result.append((ds_id, ds_latest_version))
            # 递归查询下游的下游
            self._get_downstream_recursive(ds_id, ds_latest_version, result, visited)

    def compare_versions(
        self, asset_id: str, version_a: int, version_b: int
    ) -> Dict[str, Any]:
        """版本对比：比较两个版本的血缘差异

        Args:
            asset_id: 数据资产唯一标识
            version_a: 版本 A
            version_b: 版本 B

        Returns:
            差异信息字典，包含：
            - upstream_changed: 上游资产变化 {added, removed, modified}
            - processing_steps_changed: 处理步骤变化
            - compute_engine_changed: 计算引擎变化
            - quality_score_changed: 质量评分变化
            - version_a_record: 版本 A 记录摘要
            - version_b_record: 版本 B 记录摘要
        """
        with self._lock:
            record_a = self._get_lineage_unlocked(asset_id, version_a)
            record_b = self._get_lineage_unlocked(asset_id, version_b)

            if record_a is None and record_b is None:
                return {
                    "asset_id": asset_id,
                    "version_a": version_a,
                    "version_b": version_b,
                    "both_missing": True,
                }

            if record_a is None:
                return {
                    "asset_id": asset_id,
                    "version_a": version_a,
                    "version_b": version_b,
                    "version_a_missing": True,
                }

            if record_b is None:
                return {
                    "asset_id": asset_id,
                    "version_a": version_a,
                    "version_b": version_b,
                    "version_b_missing": True,
                }

            # 上游变化
            upstream_a = set(record_a.upstream_assets)
            upstream_b = set(record_b.upstream_assets)
            upstream_added = list(upstream_b - upstream_a)
            upstream_removed = list(upstream_a - upstream_b)
            upstream_common = upstream_a & upstream_b

            # 处理步骤变化
            steps_a = {s.step_name: s for s in record_a.processing_steps}
            steps_b = {s.step_name: s for s in record_b.processing_steps}
            steps_added = [name for name in steps_b if name not in steps_a]
            steps_removed = [name for name in steps_a if name not in steps_b]
            steps_modified = []
            for name in steps_a:
                if name in steps_b and steps_a[name] != steps_b[name]:
                    steps_modified.append(name)

            return {
                "asset_id": asset_id,
                "version_a": version_a,
                "version_b": version_b,
                "upstream_changed": {
                    "added": upstream_added,
                    "removed": upstream_removed,
                    "common": list(upstream_common),
                },
                "processing_steps_changed": {
                    "added": steps_added,
                    "removed": steps_removed,
                    "modified": steps_modified,
                },
                "compute_engine_changed": {
                    "old": record_a.compute_engine,
                    "new": record_b.compute_engine,
                    "changed": record_a.compute_engine != record_b.compute_engine,
                },
                "quality_score_changed": {
                    "old": record_a.quality_score,
                    "new": record_b.quality_score,
                    "diff": record_b.quality_score - record_a.quality_score,
                },
                "source_type_changed": {
                    "old": record_a.source_type,
                    "new": record_b.source_type,
                    "changed": record_a.source_type != record_b.source_type,
                },
                "compute_duration_changed": {
                    "old_ms": record_a.compute_duration_ms,
                    "new_ms": record_b.compute_duration_ms,
                    "diff_ms": record_b.compute_duration_ms - record_a.compute_duration_ms,
                },
            }

    def query_lineage(self, filters: Dict[str, Any]) -> List[LineageRecord]:
        """按条件查询血缘记录

        支持的过滤条件：
        - asset_id: 精确匹配资产 ID
        - asset_type: 匹配资产类型（asset_id 的前缀）
        - source_type: 数据来源类型
        - compute_engine: 计算引擎
        - min_quality_score: 最低质量评分
        - max_quality_score: 最高质量评分
        - start_time: 最早计算时间
        - end_time: 最晚计算时间
        - version: 指定版本号
        - limit: 返回数量限制

        Args:
            filters: 查询条件字典

        Returns:
            匹配的血缘记录列表
        """
        with self._lock:
            results = list(self._records.values())

            # 资产 ID 过滤
            if "asset_id" in filters:
                target = filters["asset_id"]
                results = [r for r in results if r.asset_id == target]

            # 资产类型过滤（从 asset_id 前缀解析）
            if "asset_type" in filters:
                asset_type = filters["asset_type"]
                results = [
                    r for r in results
                    if r.asset_id.startswith(f"{asset_type}:")
                ]

            # 来源类型过滤
            if "source_type" in filters:
                source_type = filters["source_type"]
                results = [r for r in results if r.source_type == source_type]

            # 计算引擎过滤
            if "compute_engine" in filters:
                engine = filters["compute_engine"]
                results = [r for r in results if r.compute_engine == engine]

            # 质量评分过滤
            if "min_quality_score" in filters:
                min_score = filters["min_quality_score"]
                results = [r for r in results if r.quality_score >= min_score]

            if "quality_score" in filters:
                # 精确匹配质量评分
                score = filters["quality_score"]
                results = [r for r in results if r.quality_score == score]

            if "max_quality_score" in filters:
                max_score = filters["max_quality_score"]
                results = [r for r in results if r.quality_score <= max_score]

            # 时间范围过滤
            if "start_time" in filters:
                start_time = filters["start_time"]
                if isinstance(start_time, str):
                    start_time = datetime.fromisoformat(start_time)
                results = [r for r in results if r.computed_at >= start_time]

            if "end_time" in filters:
                end_time = filters["end_time"]
                if isinstance(end_time, str):
                    end_time = datetime.fromisoformat(end_time)
                results = [r for r in results if r.computed_at <= end_time]

            # 版本过滤
            if "version" in filters:
                version = filters["version"]
                results = [r for r in results if r.version == version]

            # 数量限制
            limit = filters.get("limit")
            if limit and isinstance(limit, int) and limit > 0:
                results = results[:limit]

            return results

    # ────────── 内部辅助方法 ──────────

    def _get_lineage_unlocked(
        self, asset_id: str, version: Optional[int]
    ) -> Optional[LineageRecord]:
        """获取血缘记录（内部方法，不加锁）

        Args:
            asset_id: 资产 ID
            version: 版本号，None 取最新

        Returns:
            LineageRecord 或 None
        """
        versions = self._asset_versions.get(asset_id)
        if not versions:
            return None

        if version is not None:
            lineage_id = versions.get(version)
        else:
            latest_version = max(versions.keys())
            lineage_id = versions[latest_version]

        if lineage_id is None:
            return None

        return self._records.get(lineage_id)

    # ────────── 诊断方法 ──────────

    def get_record_count(self) -> int:
        """获取血缘记录总数

        Returns:
            记录总数
        """
        with self._lock:
            return len(self._records)

    def clear(self) -> None:
        """清空所有血缘记录（测试用）"""
        with self._lock:
            self._records.clear()
            self._asset_versions.clear()
            self._downstream_index.clear()
