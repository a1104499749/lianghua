"""
K线多周期统一拉线服务（v3.4 applications/market_data/unified_service.py）

职责：
- 接收 (code, kline_type, count) → 调 repository 拉数据
- time_key 标准化（ISO8601 + UTC）
- 调用 kline_periods 校验 + 冲突检测
- INFO 日志（每次拉线留痕）
- 不调任何 factor 域代码（K线与因子计算彻底解耦）

vs MarketDataApplicationService：
- MarketDataApplicationService.get_kline_with_factors: 同步算因子（混合模式）
- UnifiedKLineService: 纯拉线 + 校验 + 日志，因子计算由独立端点触发
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import pandas as pd

from domains.market_data.kline_periods import (
    ConflictReport,
    KLinePeriod,
    detect_conflicts,
    list_supported_factors,
    normalize_time_key,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# v3.7 L4 防御：高频拉线日志降级
# 根因：UI 布局重构后前端 ResizeObserver 反复触发 count 抖动
#       → 1 秒内 40+ 次同 key 拉线 → INFO 日志爆炸
# 策略：相同 (code, period, count) key 5s 内只打 1 次 INFO
#       其余降级为 DEBUG（默认不显示，排查问题时打开）
# 影响：0 性能影响（仅字典查询 + 字符串拼接）
# ---------------------------------------------------------------------------
_LOG_THROTTLE_MS = 5000  # 同 key 5s 窗口
_LAST_LOG_TS: dict[str, float] = {}


def _should_log_info(code: str, period: str, count: int) -> bool:
    """高频拉线日志降级：相同 key 5s 内只打 1 次 INFO"""
    import time
    key = f"{code}|{period}|{count}"
    now = time.monotonic() * 1000
    last_ts = _LAST_LOG_TS.get(key, 0.0)
    if now - last_ts < _LOG_THROTTLE_MS:
        return False
    _LAST_LOG_TS[key] = now
    return True


@dataclass
class UnifiedKLineRequest:
    """统一拉线请求"""
    code: str
    kline_type: str = "K_DAY"  # K_DAY / K_WEEK / ... / K_1M ...
    count: int = 1000           # SQL 层 LIMIT 拦截
    start: Optional[str] = None
    end: Optional[str] = None
    adjust: str = "NONE"
    requested_factors: Optional[List[str]] = None  # 用于冲突检测


@dataclass
class UnifiedKLineResponse:
    """统一拉线响应"""
    code: str
    kline_type: str
    rows: List[Dict[str, Any]] = field(default_factory=list)
    count: int = 0
    truncated: bool = False
    requested_count: int = 0
    elapsed_ms: float = 0.0
    conflict: Optional[ConflictReport] = None
    supported_factors: List[str] = field(default_factory=list)
    kline_meta: Dict[str, Any] = field(default_factory=dict)
    total_available: int = 0  # 缓存在 SQLite 中的总条数

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "kline_type": self.kline_type,
            "count": self.count,
            "truncated": self.truncated,
            "requested_count": self.requested_count,
            "elapsed_ms": round(self.elapsed_ms, 2),
            "rows": self.rows,
            "kline_meta": self.kline_meta,
            "conflict": self.conflict.to_dict() if self.conflict else None,
            "supported_factors": self.supported_factors,
            "total_available": self.total_available,  # 缓存在 SQLite 中的总条数
        }


class UnifiedKLineService:
    """统一拉线服务（v3.4）

    唯一入口处理所有 13 个 K线周期。
    与因子计算解耦：仅负责拉线 + 校验 + 日志。
    """

    # count 上限（防 SQL 内存溢出）
    MAX_COUNT = 10000

    def __init__(self, repository: Any):
        self.repository = repository

    def fetch(self, req: UnifiedKLineRequest) -> UnifiedKLineResponse:
        """统一拉线入口

        Steps:
        1. 参数校验（code/period/count 范围）
        2. repository.get_kline(count=req.count) 拉数据
        3. time_key 标准化（ISO8601 UTC）
        4. 冲突检测（含 requested_factors 校验）
        5. INFO 日志
        """
        t0 = time.perf_counter()

        # 1. 参数校验
        if not req.code or not isinstance(req.code, str):
            raise ValueError(f"code 必填且为字符串: {req.code!r}")
        if not KLinePeriod.is_valid(req.kline_type):
            raise ValueError(
                f"kline_type 不支持: {req.kline_type!r}（支持：{[p.value for p in KLinePeriod]}）"
            )
        if req.count < 0:
            raise ValueError(f"count 不能为负: {req.count}")
        if req.count > self.MAX_COUNT:
            raise ValueError(
                f"count 超过上限 {self.MAX_COUNT}（防内存溢出）: {req.count}"
            )

        period = KLinePeriod(req.kline_type)

        # 2. 拉数据（repository 内部已 SQL LIMIT 拦截）
        df = self.repository.get_kline(
            code=req.code, kline_type=req.kline_type,
            start=req.start, end=req.end, adjust=req.adjust,
            count=req.count,
        )

        if not df.empty and df.index.name == "time_key":
            df = df.reset_index()

        # 3. time_key 标准化
        if not df.empty and "time_key" in df.columns:
            df = df.copy()
            df["time_key"] = df["time_key"].apply(
                lambda s: normalize_time_key(str(s), period) if pd.notna(s) else ""
            )

        # 4. 冲突检测
        time_keys = df["time_key"].astype(str).tolist() if not df.empty else []
        conflict = detect_conflicts(
            code=req.code, period=period,
            time_keys=time_keys, requested_factors=req.requested_factors,
        )
        # 严重冲突（time_key 格式错）→ 不返回 rows
        rows: List[Dict[str, Any]] = []
        if not conflict.errors:
            rows = df.to_dict(orient="records") if not df.empty else []

        # 5. 拼装响应
        truncated = req.count > 0 and len(df) == req.count
        elapsed_ms = (time.perf_counter() - t0) * 1000

        # 计算 total_available（缓存在 SQLite 中的总条数）
        total_available = 0
        try:
            total_available = self.repository.count_kline(
                code=req.code,
                kline_type=req.kline_type,
                adjust=req.adjust,
                start=req.start,
                end=req.end,
            )
        except Exception as e:
            logger.warning("计算 total_available 失败: %s", e)
            # fallback: 使用当前返回的条数
            total_available = len(rows) if rows else 0

        resp = UnifiedKLineResponse(
            code=req.code,
            kline_type=req.kline_type,
            rows=rows,
            count=len(rows),
            truncated=truncated,
            requested_count=req.count,
            elapsed_ms=elapsed_ms,
            conflict=conflict,
            supported_factors=list_supported_factors(period),
            kline_meta={
                "is_minute": period.is_minute,
                "minutes_per_bar": period.minutes_per_bar,
                "pandas_freq": period.pandas_freq,
                "adjust": req.adjust,
            },
            total_available=total_available,  # 缓存在 SQLite 中的总条数
        )

        # 6. INFO 日志（每次拉线留痕）— v3.7 L4：高频同 key 降级为 DEBUG
        if _should_log_info(req.code, req.kline_type, req.count):
            logger.info(
                "kline.fetch code=%s period=%s count=%d returned=%d "
                "truncated=%s elapsed_ms=%.1f has_conflict=%s",
                req.code, req.kline_type, req.count, len(rows),
                truncated, elapsed_ms, conflict.has_conflict,
            )
        else:
            logger.debug(
                "kline.fetch (throttled) code=%s period=%s count=%d returned=%d",
                req.code, req.kline_type, req.count, len(rows),
            )

        return resp


__all__ = [
    "UnifiedKLineService",
    "UnifiedKLineRequest",
    "UnifiedKLineResponse",
]
