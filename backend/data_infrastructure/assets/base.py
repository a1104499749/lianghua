"""
数据资产基类（Phase 0）

定义所有数据资产的通用属性：类型、状态、优先级、版本、依赖关系等。
DataAsset 是数据基础设施层的核心数据结构，贯穿 DAG 调度、缓存、质量、血缘等子系统。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class AssetType(str, Enum):
    """数据资产类型枚举

    覆盖系统中所有可管理的数据资产类别：
    - KLINE: K线数据（基础行情）
    - FACTOR: 因子数据（由K线计算而来）
    - SIGNAL: 交易信号（由因子/策略生成）
    - POSITION: 持仓数据
    - RISK: 风险指标
    - ALERT: 预警数据
    - BACKTEST: 回测结果
    - REALTIME_QUOTE: 实时报价
    - REALTIME_KLINE: 实时K线
    - ORDER_BOOK: 五档盘口
    """

    KLINE = "kline"
    FACTOR = "factor"
    SIGNAL = "signal"
    POSITION = "position"
    RISK = "risk"
    ALERT = "alert"
    BACKTEST = "backtest"
    REALTIME_QUOTE = "realtime_quote"
    REALTIME_KLINE = "realtime_kline"
    ORDER_BOOK = "order_book"


class AssetStatus(str, Enum):
    """数据资产状态枚举

    状态流转：
    PENDING → LOADING → READY
                  ↘ ERROR
    READY → STALE（上游更新触发）→ LOADING（重新加载）→ READY
    """

    PENDING = "pending"  # 等待加载
    LOADING = "loading"  # 加载中
    READY = "ready"  # 已就绪
    STALE = "stale"  # 已过期（上游更新了）
    ERROR = "error"  # 加载失败


class AssetPriority(int, Enum):
    """数据资产加载优先级

    数值越小优先级越高，与 P0/P1/P2/P3 语义一致。
    - P0: 即时（用户当前查看的资产，最高优先级）
    - P1: 快速（持仓股/自选股，次高优先级）
    - P2: 后台（相邻周期/相邻股票，普通优先级）
    - P3: 空闲（全量预热，最低优先级）
    """

    P0 = 0  # 即时（用户当前查看）
    P1 = 1  # 快速（持仓股/自选股）
    P2 = 2  # 后台（相邻周期/相邻股票）
    P3 = 3  # 空闲（全量预热）


@dataclass
class DataAsset:
    """数据资产描述符

    描述一个数据资产的元信息，不包含实际数据内容。
    实际数据由各子系统（缓存、仓储）存储和管理。

    Attributes:
        asset_id: 唯一标识，格式如 "kline:SH.600519:K_DAY"
        asset_type: 资产类型
        symbol: 股票代码（如适用）
        period: K线周期（如适用）
        depends_on: 上游 asset_id 列表
        status: 当前状态
        version: 版本号
        last_updated: 最后更新时间
        priority: 加载优先级
        progress: 加载进度 0-1
        error_message: 错误信息（status=ERROR 时填充）
    """

    asset_id: str  # 唯一标识："kline:SH.600519:K_DAY"
    asset_type: AssetType  # 资产类型
    symbol: Optional[str] = None  # 股票代码
    period: Optional[str] = None  # K线周期
    depends_on: list[str] = field(default_factory=list)  # 上游 asset_id 列表
    status: AssetStatus = AssetStatus.PENDING  # 当前状态
    version: int = 0  # 版本号
    last_updated: Optional[datetime] = None  # 最后更新时间
    priority: AssetPriority = AssetPriority.P2  # 优先级
    progress: float = 0.0  # 加载进度 0-1
    error_message: Optional[str] = None  # 错误信息
