"""
K 线数据提供者（Phase 1 — KLineProvider）

包装现有的 MarketDataRepository 与 TieredPrefetchService，作为 DAG 引擎的
K 线数据加载器。不重写 K 线加载逻辑，只做 Provider 接口适配。

asset_id 格式:
    kline:{symbol}:{period}:{adjust_type}
    例: kline:SH.600519:K_DAY:QFQ
    例: kline:SZ.000001:K_1M:NONE

支持的 13 种 K 线周期（来自 KLinePeriod 枚举）：
    K_1M, K_3M, K_5M, K_10M, K_15M, K_30M, K_60M, K_120M,
    K_DAY, K_WEEK, K_MON, K_QUARTER, K_YEAR

复权类型：
    NONE / QFQ / HFQ（大小写不敏感，内部统一为大写）
"""
from __future__ import annotations

import logging
import threading
from typing import Optional

import pandas as pd

from data_infrastructure.dag.providers.base import DataProvider

logger = logging.getLogger(__name__)

# 合法的 K 线周期集合（与 domains.market_data.kline_periods.KLinePeriod 对齐）
_VALID_PERIODS = {
    "K_1M", "K_3M", "K_5M", "K_10M",
    "K_15M", "K_30M", "K_60M", "K_120M",
    "K_DAY", "K_WEEK", "K_MON", "K_QUARTER", "K_YEAR",
}

# 合法的复权类型
_VALID_ADJUST_TYPES = {"NONE", "QFQ", "HFQ"}

# 默认复权类型
_DEFAULT_ADJUST = "NONE"


class KLineProvider(DataProvider):
    """K 线数据提供者 — 包装现有 MarketDataRepository

    职责：
    - 解析 asset_id 得到 symbol / period / adjust_type
    - 调用底层 MarketDataRepository 加载 K 线
    - 通过 on_progress 回调报告进度
    - 可选：通过 TieredPrefetchService 支持预取与取消

    线程安全：所有公共方法均线程安全。

    Attributes:
        _repo: 底层 MarketDataRepository 实例（duck typing，不硬依赖具体类）
        _prefetch_service: TieredPrefetchService 实例（可选）
    """

    def __init__(
        self,
        market_data_repo: object,
        prefetch_service: Optional[object] = None,
    ) -> None:
        """初始化 K 线 Provider

        Args:
            market_data_repo: 实现 MarketDataRepository Protocol 的实例。
                至少需要有 get_kline(code, kline_type, adjust) -> DataFrame 方法。
            prefetch_service: TieredPrefetchService 实例（可选）。
                用于支持预取取消与进度查询。
        """
        super().__init__()
        self._repo = market_data_repo
        self._prefetch_service = prefetch_service

    # ────────── 核心加载（基类模板方法实现） ──────────

    def _do_load(
        self,
        asset_id: str,
        on_progress: Optional[callable],
        cancel_event: threading.Event,
    ) -> pd.DataFrame:
        """执行 K 线加载逻辑（基类模板方法实现）

        Args:
            asset_id: 格式 "kline:{symbol}:{period}:{adjust_type}"
            on_progress: 进度回调（0.0 ~ 1.0）
            cancel_event: 取消事件

        Returns:
            K 线 DataFrame（列为 time_key / open / high / low / close / volume / turnover 等）

        Raises:
            ValueError: asset_id 格式非法或周期/复权类型不支持
            RuntimeError: 加载被取消
        """
        # Step 1: 解析 asset_id
        symbol, period, adjust_type = self.parse_asset_id(asset_id)

        # Step 2: 半程进度（加载中）
        if on_progress:
            on_progress(0.5)
        self._update_progress(asset_id, 0.5)

        # Step 3: 调用底层 repo.get_kline
        df = self._load_kline(symbol, period, adjust_type)

        # 检查取消
        if cancel_event.is_set():
            raise RuntimeError(f"K 线加载已取消: {asset_id}")

        # Step 4: 完成进度
        if on_progress:
            on_progress(1.0)
        self._update_progress(asset_id, 1.0)

        logger.debug(
            f"[KLineProvider] 加载完成: {asset_id} "
            f"({len(df)} 行)"
        )
        return df

    # ────────── 取消（重写以支持预取取消） ──────────

    def _on_cancel(self, asset_id: str) -> None:
        """取消时同时尝试取消预取任务

        Args:
            asset_id: 数据资产 ID
        """
        if self._prefetch_service is None:
            return

        try:
            symbol, period, _ = self.parse_asset_id(asset_id)
            tasks = getattr(self._prefetch_service, "list_tasks_by_code", None)
            if callable(tasks):
                task_list = tasks(symbol)
                for task in task_list:
                    if getattr(task, "target_kline_type", "") == period:
                        cancel_method = getattr(
                            self._prefetch_service, "cancel_task", None
                        )
                        if callable(cancel_method):
                            cancel_method(task.task_id)
        except Exception as e:
            logger.debug(
                f"[KLineProvider] 预取取消失败 {asset_id}: {e}"
            )

    # ────────── 进度查询（重写以支持预取进度） ──────────

    def get_progress(self, asset_id: str) -> float:
        """获取加载进度

        优先从内部进度缓存读取；若有预取服务且任务在预取中，
        则返回预取任务的进度。

        Args:
            asset_id: 数据资产 ID

        Returns:
            进度值（0.0 ~ 1.0）
        """
        # 先检查基类缓存
        base_progress = super().get_progress(asset_id)
        if base_progress > 0:
            return base_progress

        # 尝试从 prefetch_service 获取进度
        if self._prefetch_service is not None:
            try:
                symbol, period, _ = self.parse_asset_id(asset_id)
                tasks = getattr(self._prefetch_service, "list_tasks_by_code", None)
                if callable(tasks):
                    task_list = tasks(symbol)
                    for task in task_list:
                        if getattr(task, "target_kline_type", "") == period:
                            return float(getattr(task, "progress", 0.0))
            except Exception:
                pass

        return 0.0

    # ────────── 工具方法 ──────────

    @staticmethod
    def build_asset_id(symbol: str, period: str, adjust_type: str = _DEFAULT_ADJUST) -> str:
        """构造 K 线 asset_id

        Args:
            symbol: 股票代码（如 SH.600519）
            period: K 线周期（如 K_DAY）
            adjust_type: 复权类型（NONE / QFQ / HFQ）

        Returns:
            asset_id 字符串
        """
        adj = adjust_type.upper() if adjust_type else _DEFAULT_ADJUST
        return f"kline:{symbol}:{period}:{adj}"

    @staticmethod
    def parse_asset_id(asset_id: str) -> tuple[str, str, str]:
        """解析 K 线 asset_id

        支持的格式：
            kline:{symbol}:{period}
            kline:{symbol}:{period}:{adjust_type}

        Args:
            asset_id: 资产 ID

        Returns:
            (symbol, period, adjust_type) 三元组

        Raises:
            ValueError: 格式非法或周期/复权类型不支持
        """
        if not asset_id or not isinstance(asset_id, str):
            raise ValueError(f"asset_id 不能为空: {asset_id!r}")

        parts = asset_id.split(":")
        if len(parts) < 3 or parts[0] != "kline":
            raise ValueError(
                f"K 线 asset_id 格式错误: {asset_id!r} "
                f"(期望 kline:symbol:period[:adjust_type])"
            )

        symbol = parts[1]
        period = parts[2]
        adjust_type = parts[3].upper() if len(parts) >= 4 and parts[3] else _DEFAULT_ADJUST

        # 校验周期
        if period not in _VALID_PERIODS:
            raise ValueError(
                f"不支持的 K 线周期: {period!r} "
                f"(支持: {sorted(_VALID_PERIODS)})"
            )

        # 校验复权类型
        if adjust_type not in _VALID_ADJUST_TYPES:
            raise ValueError(
                f"不支持的复权类型: {adjust_type!r} "
                f"(支持: {sorted(_VALID_ADJUST_TYPES)})"
            )

        if not symbol:
            raise ValueError(f"股票代码不能为空: {asset_id!r}")

        return symbol, period, adjust_type

    # ────────── 内部方法 ──────────

    def _load_kline(
        self, symbol: str, period: str, adjust_type: str
    ) -> pd.DataFrame:
        """调用底层 repo 加载 K 线（内部方法）

        优先使用 get_kline 方法；如果数据为空且 repo 支持 fetch_and_cache_kline，
        则尝试回源拉取。

        Args:
            symbol: 股票代码
            period: K 线周期
            adjust_type: 复权类型

        Returns:
            K 线 DataFrame

        Raises:
            ValueError: 底层 repo 不支持 get_kline 方法
        """
        get_kline = getattr(self._repo, "get_kline", None)
        if not callable(get_kline):
            raise ValueError(
                f"market_data_repo 没有 get_kline 方法: {type(self._repo).__name__}"
            )

        df = get_kline(
            code=symbol,
            kline_type=period,
            adjust=adjust_type,
        )

        # 如果数据为空，尝试 fetch_and_cache_kline 回源
        if df is None or (hasattr(df, "empty") and df.empty):
            fetch_and_cache = getattr(self._repo, "fetch_and_cache_kline", None)
            if callable(fetch_and_cache):
                logger.debug(
                    f"[KLineProvider] 本地缓存为空，尝试回源: "
                    f"{symbol} {period} {adjust_type}"
                )
                df = fetch_and_cache(
                    code=symbol,
                    kline_type=period,
                    adjust=adjust_type.lower(),
                )

        return df if df is not None else pd.DataFrame()

    # ────────── 属性 ──────────

    @property
    def repository(self) -> object:
        """底层 MarketDataRepository 实例（只读）"""
        return self._repo

    @property
    def prefetch_service(self) -> Optional[object]:
        """预取服务实例（只读）"""
        return self._prefetch_service
