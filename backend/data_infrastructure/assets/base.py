"""数据资产基类与枚举。

数据资产（DataAsset）是数据基础设施层的核心抽象：
- 每个 K 线、因子值、信号、持仓快照都是一份数据资产
- 资产之间有依赖关系（因子依赖 K 线、信号依赖因子）
- 资产有状态（PENDING/LOADING/READY/STALE/ERROR）和版本
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, IntEnum
from typing import Optional


class AssetType(str, Enum):
    """数据资产类型。

    每种类型对应 DAG 中的一类节点。新增数据类型只需在此枚举添加成员，
    并在 dag/providers/ 下实现对应的 Provider。
    """

    KLINE = "kline"
    FACTOR = "factor"
    SIGNAL = "signal"
    POSITION = "position"
    RISK = "risk"
    ALERT = "alert"
    BACKTEST = "backtest"
    REALTIME_QUOTE = "realtime_quote"


class AssetStatus(str, Enum):
    """数据资产状态机。

    合法状态转换：
        PENDING → LOADING → READY
        READY → STALE → PENDING（失效后重新加载）
        LOADING → ERROR → PENDING（失败后重试）
        任意 → PENDING（强制重置）
    """

    PENDING = "pending"      # 等待加载
    LOADING = "loading"      # 加载中
    READY = "ready"          # 就绪，可消费
    STALE = "stale"          # 过期（上游更新，需重算）
    ERROR = "error"          # 加载失败


class Priority(IntEnum):
    """数据加载优先级（数值越大优先级越高）。

    - P0：即时（用户当前焦点，如正在查看的 K 线）
    - P1：快速（用户即将需要，如持仓股实时行情）
    - P2：后台（预取，如焦点股因子）
    - P3：空闲（低优先级，如全量历史分钟线）
    """

    P0 = 3
    P1 = 2
    P2 = 1
    P3 = 0


@dataclass
class DataAsset:
    """数据资产描述。

    asset_id 全局唯一，格式：{asset_type}:{symbol}:{period}:{extra}
    例如：
        kline:SH.600519:K_DAY
        factor:SH.600519:K_DAY:rsi_14
        signal:SH.600519:K_DAY:ma_cross_5_20
    """

    asset_id: str
    asset_type: AssetType
    symbol: Optional[str] = None
    period: Optional[str] = None
    depends_on: list[str] = field(default_factory=list)
    status: AssetStatus = AssetStatus.PENDING
    version: int = 0
    last_updated: Optional[datetime] = None
    priority: Priority = Priority.P2
    # 元数据（因子名、策略参数等，由具体 Provider 填充）
    metadata: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.asset_id:
            raise ValueError("asset_id 不能为空")


def make_asset_id(
    asset_type: AssetType,
    symbol: Optional[str] = None,
    period: Optional[str] = None,
    extra: Optional[str] = None,
) -> str:
    """构造标准 asset_id。

    >>> make_asset_id(AssetType.KLINE, "SH.600519", "K_DAY")
    'kline:SH.600519:K_DAY'
    >>> make_asset_id(AssetType.FACTOR, "SH.600519", "K_DAY", "rsi_14")
    'kline:SH.600519:K_DAY:rsi_14'
    """
    parts: list[str] = [asset_type.value]
    if symbol:
        parts.append(symbol)
    if period:
        parts.append(period)
    if extra:
        parts.append(extra)
    return ":".join(parts)
