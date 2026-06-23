"""
血缘追踪器接口（Phase 0）

定义数据血缘的记录和查询接口，负责：
- 记录数据资产的产生过程（来源、处理步骤、计算引擎）
- 溯源查询（向上游追溯数据来源）
- 影响分析（向下游分析受影响的资产）
- 版本对比（比较两个版本的血缘差异）
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Protocol, Tuple


@dataclass
class ProcessingStep:
    """处理步骤

    描述数据加工过程中的一个处理步骤。

    Attributes:
        step_name: 步骤名称
        input_version: 输入版本号
        output_version: 输出版本号
        parameters: 步骤参数
        duration_ms: 执行耗时（毫秒）
        timestamp: 执行时间
    """

    step_name: str
    input_version: int
    output_version: int
    parameters: Dict[str, Any] = field(default_factory=dict)
    duration_ms: int = 0
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class LineageRecord:
    """血缘记录

    描述一个数据资产版本的完整血缘信息。

    Attributes:
        lineage_id: 血缘记录唯一 ID
        asset_id: 数据资产唯一标识
        version: 资产版本号
        source_type: 数据来源类型（raw_data / computed / manual）
        upstream_assets: 上游资产列表 [(asset_id, version)]
        processing_steps: 处理步骤列表
        compute_engine: 计算引擎（talib / pandas / fallback / numpy）
        computed_at: 计算完成时间
        compute_duration_ms: 计算耗时（毫秒）
        quality_score: 质量评分
        quality_issues: 质量问题摘要列表
    """

    lineage_id: str
    asset_id: str
    version: int
    source_type: str  # "raw_data" / "computed" / "manual"
    upstream_assets: List[Tuple[str, int]] = field(default_factory=list)  # [(asset_id, version)]
    processing_steps: List[ProcessingStep] = field(default_factory=list)
    compute_engine: Optional[str] = None  # "talib" / "pandas" / "fallback" / "numpy"
    computed_at: datetime = field(default_factory=datetime.now)
    compute_duration_ms: int = 0
    quality_score: float = 0.0
    quality_issues: List[str] = field(default_factory=list)


class LineageTracker(Protocol):
    """血缘追踪器接口

    记录和查询数据资产的血缘关系。
    具体实现（SQLite 存储 / 图数据库等）由 Phase 1+ 提供。
    """

    def record_lineage(self, record: LineageRecord) -> str:
        """记录血缘

        Args:
            record: 血缘记录

        Returns:
            lineage_id: 血缘记录唯一 ID
        """
        ...

    def get_lineage(self, asset_id: str, version: Optional[int] = None) -> Optional[LineageRecord]:
        """获取指定资产的血缘记录

        Args:
            asset_id: 数据资产唯一标识
            version: 指定版本号，None 表示最新版本

        Returns:
            LineageRecord，无记录则返回 None
        """
        ...

    def get_upstream(self, asset_id: str, version: Optional[int] = None) -> List[Tuple[str, int]]:
        """溯源查询：获取上游资产

        递归获取所有上游依赖资产。

        Args:
            asset_id: 数据资产唯一标识
            version: 指定版本号，None 表示最新版本

        Returns:
            上游资产列表 [(asset_id, version)]
        """
        ...

    def get_downstream(self, asset_id: str, version: Optional[int] = None) -> List[Tuple[str, int]]:
        """影响分析：获取下游受影响的资产

        递归获取所有下游依赖资产。

        Args:
            asset_id: 数据资产唯一标识
            version: 指定版本号，None 表示最新版本

        Returns:
            下游资产列表 [(asset_id, version)]
        """
        ...

    def compare_versions(self, asset_id: str, version_a: int, version_b: int) -> Dict[str, Any]:
        """版本对比：比较两个版本的差异

        Args:
            asset_id: 数据资产唯一标识
            version_a: 版本 A
            version_b: 版本 B

        Returns:
            差异信息字典
        """
        ...

    def query_lineage(self, filters: Dict[str, Any]) -> List[LineageRecord]:
        """按条件查询血缘记录

        Args:
            filters: 查询条件字典（如 source_type、compute_engine、时间范围等）

        Returns:
            匹配的血缘记录列表
        """
        ...
