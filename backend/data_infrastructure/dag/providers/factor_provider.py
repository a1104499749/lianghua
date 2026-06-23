"""
因子数据提供者（Phase 2 — FactorProvider）

包装现有的 FactorCalculator 与 SQLiteFactorResultRepository，作为 DAG 引擎的
因子数据加载器。不重写因子计算逻辑，只做 Provider 接口适配。

asset_id 格式:
    factor:{factor_name}:{symbol}:{period}
    例: factor:rsi_14:SH.600519:K_DAY
    例: factor:macd_signal:SZ.000001:K_DAY

依赖关系：
    FACTOR depends_on KLINE
    DAG 引擎会自动确保 K 线就绪后才计算因子。
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable, Dict, Optional

import pandas as pd

from data_infrastructure.dag.providers.base import DataProvider
from domains.factor.services import FactorCalculator

logger = logging.getLogger(__name__)


class FactorProvider(DataProvider):
    """因子数据提供者 — 包装现有 FactorCalculator + SQLiteFactorResultRepository

    职责：
    - 解析 asset_id 得到 factor_name / symbol / period
    - 先从结果库（缓存）查询，有则直接返回
    - 没有则调用 FactorCalculator 计算因子
    - 计算完成后写入结果库持久化
    - 通过 on_progress 回调报告进度
    - 支持取消计算

    线程安全：所有公共方法均线程安全。

    Attributes:
        _factor_repo: FactorRepository 实例（用于元数据/因子列表）
        _factor_calculator: FactorCalculator 实例（实际计算）
        _result_repo: SQLiteFactorResultRepository 实例（持久化/缓存，可选）
        _progress_cache: 加载进度缓存 {asset_id: progress}
        _cancel_flags: 取消标志 {asset_id: threading.Event}
        _loading: 正在加载的 asset_id 集合
        _lock: 内部状态锁
    """

    def __init__(
        self,
        factor_repo: object = None,
        factor_calculator: Optional[FactorCalculator] = None,
        result_repo: Optional[object] = None,
    ) -> None:
        """初始化因子 Provider

        Args:
            factor_repo: FactorRepository 实例（可选，用于元数据查询）。
                如果为 None 且 factor_calculator 也为 None，则创建默认 FactorCalculator。
            factor_calculator: FactorCalculator 实例（领域层）。
                如果为 None，则使用 factor_repo（如果它支持 compute 方法），
                或创建默认 FactorCalculator。
            result_repo: SQLiteFactorResultRepository 实例（可选，用于持久化）。
                支持 load_results / save_results 方法。
        """
        # 计算引擎：优先使用显式传入的 factor_calculator
        if factor_calculator is not None:
            self._factor_calculator = factor_calculator
        elif factor_repo is not None and hasattr(factor_repo, "compute"):
            self._factor_calculator = factor_repo
        else:
            self._factor_calculator = FactorCalculator()

        # 元数据 repo：保留引用
        self._factor_repo = factor_repo if factor_repo is not None else self._factor_calculator

        # 结果持久化 repo
        self._result_repo = result_repo

        # 进度缓存：asset_id -> 0.0~1.0
        self._progress_cache: Dict[str, float] = {}
        # 取消标志：asset_id -> Event（set 表示已取消）
        self._cancel_flags: Dict[str, threading.Event] = {}
        # 正在加载的 asset_id 集合
        self._loading: set[str] = set()
        self._lock = threading.Lock()

    # ────────── 核心加载 ──────────

    def load_asset(
        self,
        asset_id: str,
        on_progress: Optional[Callable[[float], None]] = None,
    ) -> object:
        """加载因子数据资产

        解析 asset_id → 查结果库缓存 → 命中则返回 → 未命中则计算 → 写入结果库。

        工作流程：
        1. 解析 asset_id 得到 factor_name, symbol, period
        2. 初始化取消标志与进度（0.0）
        3. 尝试从 result_repo 加载已有结果（进度 0.1）
        4. 缓存命中 → 直接返回
        5. 缓存未命中 → 等待 K 线数据（DAG 引擎已保证依赖就绪，这里直接取）
        6. 调用 factor_calculator.compute 计算因子（进度 0.2 ~ 0.9）
        7. 写入 result_repo 持久化（进度 0.95）
        8. 返回因子序列，进度 1.0

        Args:
            asset_id: 格式 "factor:{factor_name}:{symbol}:{period}"
            on_progress: 进度回调（0.0 ~ 1.0）

        Returns:
            因子值序列（pd.Series），index 为时间键

        Raises:
            ValueError: asset_id 格式非法或因子不存在
            RuntimeError: 加载被取消
            KeyError: 因子名称未注册
            Exception: 计算失败时原样抛出
        """
        # Step 1: 解析 asset_id
        factor_name, symbol, period = self.parse_asset_id(asset_id)

        # Step 2: 初始化取消标志与进度
        cancel_event = threading.Event()
        with self._lock:
            self._cancel_flags[asset_id] = cancel_event
            self._progress_cache[asset_id] = 0.0
            self._loading.add(asset_id)

        start_time = time.time()
        try:
            # 初始进度
            if on_progress:
                on_progress(0.0)

            # 快速失败：已取消
            if cancel_event.is_set():
                raise RuntimeError(f"因子计算已取消: {asset_id}")

            # Step 3: 尝试从结果库加载缓存（进度 0.1）
            if on_progress:
                on_progress(0.1)
            with self._lock:
                self._progress_cache[asset_id] = 0.1

            cached_result = self._try_load_cached(factor_name, symbol, period)
            if cached_result is not None and not cached_result.empty:
                if on_progress:
                    on_progress(1.0)
                with self._lock:
                    self._progress_cache[asset_id] = 1.0
                logger.debug(
                    f"[FactorProvider] 缓存命中: {asset_id} "
                    f"({len(cached_result)} 条)"
                )
                return cached_result

            # 检查取消
            if cancel_event.is_set():
                raise RuntimeError(f"因子计算已取消: {asset_id}")

            # Step 4: 计算因子（进度 0.2 ~ 0.9）
            # K 线数据由 DAG 引擎通过依赖机制保证就绪，
            # FactorProvider 通过 _kline_repo 获取 K 线数据。
            # 进度 0.2：准备计算
            if on_progress:
                on_progress(0.2)
            with self._lock:
                self._progress_cache[asset_id] = 0.2

            # 获取 K 线数据
            kline_df = self._get_kline_data(symbol, period)
            if kline_df is None or kline_df.empty:
                raise ValueError(
                    f"无法获取 K 线数据，因子计算失败: {asset_id}"
                )

            # 检查取消
            if cancel_event.is_set():
                raise RuntimeError(f"因子计算已取消: {asset_id}")

            # 进度 0.5：开始计算
            if on_progress:
                on_progress(0.5)
            with self._lock:
                self._progress_cache[asset_id] = 0.5

            # Step 5: 调用 FactorCalculator 计算
            factor_series = self._factor_calculator.compute(factor_name, kline_df)

            # 检查取消
            if cancel_event.is_set():
                raise RuntimeError(f"因子计算已取消: {asset_id}")

            # 进度 0.9：计算完成
            if on_progress:
                on_progress(0.9)
            with self._lock:
                self._progress_cache[asset_id] = 0.9

            # Step 6: 写入结果库（如果有）
            if self._result_repo is not None and factor_series is not None:
                try:
                    save_method = getattr(self._result_repo, "save_results", None)
                    if callable(save_method):
                        save_method(
                            code=symbol,
                            kline_type=period,
                            factor_name=factor_name,
                            series=factor_series,
                        )
                except Exception as e:
                    logger.warning(
                        f"[FactorProvider] 写入结果库失败 {asset_id}: {e}"
                    )

            # 进度 0.95：持久化完成
            if on_progress:
                on_progress(0.95)
            with self._lock:
                self._progress_cache[asset_id] = 0.95

            # Step 7: 返回结果
            if on_progress:
                on_progress(1.0)
            with self._lock:
                self._progress_cache[asset_id] = 1.0

            elapsed_ms = int((time.time() - start_time) * 1000)
            logger.debug(
                f"[FactorProvider] 计算完成: {asset_id} "
                f"({len(factor_series) if factor_series is not None else 0} 条, "
                f"{elapsed_ms}ms)"
            )
            return factor_series

        finally:
            # 清理状态
            with self._lock:
                self._loading.discard(asset_id)
                self._cancel_flags.pop(asset_id, None)

    # ────────── 取消 ──────────

    def cancel(self, asset_id: str) -> bool:
        """取消因子计算

        设置取消标志，如果 asset_id 正在加载中则返回 True。

        Args:
            asset_id: 数据资产 ID

        Returns:
            是否成功取消（即该资产正在加载中且被标记取消）
        """
        with self._lock:
            cancel_event = self._cancel_flags.get(asset_id)
            is_loading = asset_id in self._loading

        if cancel_event is not None and is_loading:
            cancel_event.set()
            return True

        return False

    # ────────── 进度查询 ──────────

    def get_progress(self, asset_id: str) -> float:
        """获取加载进度

        Args:
            asset_id: 数据资产 ID

        Returns:
            进度值（0.0 ~ 1.0）
        """
        with self._lock:
            return self._progress_cache.get(asset_id, 0.0)

    # ────────── K 线数据获取 ──────────

    def set_kline_repo(self, kline_repo: object) -> None:
        """设置 K 线仓储（用于获取因子计算所需的 K 线数据）

        Args:
            kline_repo: 实现 get_kline 方法的仓储实例
        """
        self._kline_repo = kline_repo

    def _get_kline_data(self, symbol: str, period: str) -> Optional[pd.DataFrame]:
        """获取 K 线数据（内部方法）

        优先从 _kline_repo 获取；如果没有设置，返回 None。

        Args:
            symbol: 股票代码
            period: K 线周期

        Returns:
            K 线 DataFrame，没有则返回 None
        """
        kline_repo = getattr(self, "_kline_repo", None)
        if kline_repo is None:
            return None

        get_kline = getattr(kline_repo, "get_kline", None)
        if not callable(get_kline):
            return None

        try:
            df = get_kline(code=symbol, kline_type=period)
            return df if df is not None and not df.empty else None
        except Exception as e:
            logger.warning(f"[FactorProvider] 获取 K 线失败 {symbol} {period}: {e}")
            return None

    # ────────── 缓存查询 ──────────

    def _try_load_cached(
        self, factor_name: str, symbol: str, period: str
    ) -> Optional[pd.Series]:
        """尝试从结果库加载缓存（内部方法）

        Args:
            factor_name: 因子名称
            symbol: 股票代码
            period: K 线周期

        Returns:
            缓存的因子序列，没有则返回 None
        """
        if self._result_repo is None:
            return None

        load_method = getattr(self._result_repo, "load_results", None)
        if not callable(load_method):
            return None

        try:
            series = load_method(
                code=symbol,
                kline_type=period,
                factor_name=factor_name,
            )
            if series is not None and not series.empty:
                return series
        except Exception as e:
            logger.debug(
                f"[FactorProvider] 加载缓存失败 {factor_name} {symbol} {period}: {e}"
            )

        return None

    # ────────── 工具方法 ──────────

    @staticmethod
    def build_asset_id(factor_name: str, symbol: str, period: str) -> str:
        """构造因子 asset_id

        Args:
            factor_name: 因子名称
            symbol: 股票代码
            period: K 线周期

        Returns:
            asset_id 字符串
        """
        return f"factor:{factor_name}:{symbol}:{period}"

    @staticmethod
    def parse_asset_id(asset_id: str) -> tuple[str, str, str]:
        """解析因子 asset_id

        支持的格式：
            factor:{factor_name}:{symbol}:{period}

        Args:
            asset_id: 资产 ID

        Returns:
            (factor_name, symbol, period) 三元组

        Raises:
            ValueError: 格式非法
        """
        if not asset_id or not isinstance(asset_id, str):
            raise ValueError(f"asset_id 不能为空: {asset_id!r}")

        parts = asset_id.split(":")
        if len(parts) < 4 or parts[0] != "factor":
            raise ValueError(
                f"因子 asset_id 格式错误: {asset_id!r} "
                f"(期望 factor:factor_name:symbol:period)"
            )

        factor_name = parts[1]
        symbol = parts[2]
        period = parts[3]

        if not factor_name:
            raise ValueError(f"因子名称不能为空: {asset_id!r}")
        if not symbol:
            raise ValueError(f"股票代码不能为空: {asset_id!r}")
        if not period:
            raise ValueError(f"K 线周期不能为空: {asset_id!r}")

        return factor_name, symbol, period

    # ────────── 属性 ──────────

    @property
    def factor_calculator(self) -> FactorCalculator:
        """FactorCalculator 实例（只读）"""
        return self._factor_calculator

    @property
    def result_repo(self) -> Optional[object]:
        """结果仓储实例（只读）"""
        return self._result_repo

    @property
    def factor_repo(self) -> object:
        """因子仓储实例（只读）"""
        return self._factor_repo
