"""
风控数据提供者（Phase 3a — RiskProvider）

包装现有的 RiskApplicationService，作为 DAG 引擎的
风控数据加载器。不重写风控逻辑，只做 Provider 接口适配。

asset_id 格式:
    risk:{profile_id}:{symbol}
    例: risk:default:SH.600519
    例: risk:conservative:SZ.000001

依赖关系：
    RISK depends_on KLINE + FACTOR + POSITION
    DAG 引擎会自动确保所有依赖就绪后才计算风控指标。
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable, Dict, Optional

logger = logging.getLogger(__name__)

from data_infrastructure.dag.providers.base import DataProvider


class RiskProvider(DataProvider):
    """风控数据提供者 — 包装现有 RiskApplicationService

    职责：
    - 解析 asset_id 得到 profile_id / symbol
    - 调用 RiskApplicationService 计算风控指标
    - 通过 on_progress 回调报告进度
    - 支持取消计算

    线程安全：所有公共方法均线程安全。

    Attributes:
        _risk_service: RiskApplicationService 实例（可选）
        _mock_data: 预设的 mock 数据 {asset_id: data}
        _progress_cache: 加载进度缓存 {asset_id: progress}
        _cancel_flags: 取消标志 {asset_id: threading.Event}
        _loading: 正在加载的 asset_id 集合
        _lock: 内部状态锁
    """

    def __init__(
        self,
        risk_service: Optional[object] = None,
        mock_data: Optional[Dict[str, object]] = None,
    ) -> None:
        """初始化风控 Provider

        Args:
            risk_service: RiskApplicationService 实例（可选）。
                如果为 None，则使用 mock 数据模式。
            mock_data: 预设的 mock 数据字典 {asset_id: data}（可选）。
        """
        self._risk_service = risk_service
        self._mock_data = mock_data or {}

        self._progress_cache: Dict[str, float] = {}
        self._cancel_flags: Dict[str, threading.Event] = {}
        self._loading: set[str] = set()
        self._lock = threading.Lock()

    # ────────── 核心加载 ──────────

    def load_asset(
        self,
        asset_id: str,
        on_progress: Optional[Callable[[float], None]] = None,
    ) -> object:
        """加载风控数据资产

        解析 asset_id → 计算风控指标 → 返回风控结果。

        Args:
            asset_id: 格式 "risk:{profile_id}:{symbol}"
            on_progress: 进度回调（0.0 ~ 1.0）

        Returns:
            风控数据（dict），包含 var / max_drawdown / beta / sharpe_ratio 等字段

        Raises:
            ValueError: asset_id 格式非法
            RuntimeError: 加载被取消
        """
        # Step 1: 解析 asset_id
        profile_id, symbol = self.parse_asset_id(asset_id)

        # Step 2: 初始化取消标志与进度
        cancel_event = threading.Event()
        with self._lock:
            self._cancel_flags[asset_id] = cancel_event
            self._progress_cache[asset_id] = 0.0
            self._loading.add(asset_id)

        start_time = time.time()
        try:
            if on_progress:
                on_progress(0.0)

            if cancel_event.is_set():
                raise RuntimeError(f"风控计算已取消: {asset_id}")

            # Step 3: Mock 数据模式
            if self._risk_service is None:
                if asset_id in self._mock_data:
                    if on_progress:
                        on_progress(0.5)
                    time.sleep(0.01)
                    if cancel_event.is_set():
                        raise RuntimeError(f"风控计算已取消: {asset_id}")
                    if on_progress:
                        on_progress(1.0)
                    with self._lock:
                        self._progress_cache[asset_id] = 1.0
                    return self._mock_data[asset_id]

                # 生成默认 mock 风控数据
                if on_progress:
                    on_progress(0.3)
                with self._lock:
                    self._progress_cache[asset_id] = 0.3

                if cancel_event.is_set():
                    raise RuntimeError(f"风控计算已取消: {asset_id}")

                risk_data = self._generate_mock_risk(profile_id, symbol)

                if on_progress:
                    on_progress(0.8)
                with self._lock:
                    self._progress_cache[asset_id] = 0.8

                if cancel_event.is_set():
                    raise RuntimeError(f"风控计算已取消: {asset_id}")

                if on_progress:
                    on_progress(1.0)
                with self._lock:
                    self._progress_cache[asset_id] = 1.0

                logger.debug(
                    f"[RiskProvider] Mock 风控生成完成: {asset_id}"
                )
                return risk_data

            # Step 4: 使用真实风控服务
            if on_progress:
                on_progress(0.2)
            with self._lock:
                self._progress_cache[asset_id] = 0.2

            if cancel_event.is_set():
                raise RuntimeError(f"风控计算已取消: {asset_id}")

            risk_result = self._compute_risk(profile_id, symbol)

            if cancel_event.is_set():
                raise RuntimeError(f"风控计算已取消: {asset_id}")

            if on_progress:
                on_progress(0.9)
            with self._lock:
                self._progress_cache[asset_id] = 0.9

            # Step 5: 返回结果
            if on_progress:
                on_progress(1.0)
            with self._lock:
                self._progress_cache[asset_id] = 1.0

            elapsed_ms = int((time.time() - start_time) * 1000)
            logger.debug(
                f"[RiskProvider] 风控计算完成: {asset_id} "
                f"({elapsed_ms}ms)"
            )
            return risk_result

        finally:
            with self._lock:
                self._loading.discard(asset_id)
                self._cancel_flags.pop(asset_id, None)

    # ────────── 取消 ──────────

    def cancel(self, asset_id: str) -> bool:
        """取消风控计算

        Args:
            asset_id: 数据资产 ID

        Returns:
            是否成功取消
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

    # ────────── 风控计算（内部） ──────────

    def _compute_risk(self, profile_id: str, symbol: str) -> object:
        """调用底层风控服务计算指标（内部方法）

        Args:
            profile_id: 风控配置 ID
            symbol: 股票代码

        Returns:
            风控数据
        """
        if self._risk_service is None:
            return {}

        try:
            # 尝试调用 calculate_risk 方法
            calc_method = getattr(self._risk_service, "calculate_risk", None)
            if callable(calc_method):
                return calc_method(profile_id=profile_id, symbol=symbol)

            # 尝试调用其他常见方法名
            for method_name in ["compute_risk", "get_risk_metrics", "evaluate_risk"]:
                method = getattr(self._risk_service, method_name, None)
                if callable(method):
                    return method(symbol=symbol)
        except Exception as e:
            logger.warning(f"[RiskProvider] 风控服务调用失败: {e}")
            raise

        return {}

    def _generate_mock_risk(self, profile_id: str, symbol: str) -> Dict[str, object]:
        """生成 mock 风控数据（内部方法）

        Args:
            profile_id: 风控配置 ID
            symbol: 股票代码

        Returns:
            模拟风控数据
        """
        import random
        import math

        random.seed(hash(f"{profile_id}:{symbol}") & 0xFFFFFFFF)

        # 根据 profile_id 调整风险等级
        risk_multiplier = {
            "conservative": 0.6,
            "moderate": 1.0,
            "aggressive": 1.4,
        }.get(profile_id, 1.0)

        volatility = round(random.uniform(0.15, 0.40) * risk_multiplier, 4)
        var_95 = round(random.uniform(0.02, 0.08) * risk_multiplier, 4)
        max_drawdown = round(random.uniform(0.10, 0.35) * risk_multiplier, 4)
        sharpe_ratio = round(random.uniform(0.5, 2.0) / risk_multiplier, 2)
        beta = round(random.uniform(0.5, 1.8), 2)

        return {
            "profile_id": profile_id,
            "symbol": symbol,
            "volatility": volatility,
            "var_95": var_95,
            "var_99": round(var_95 * 1.4, 4),
            "max_drawdown": max_drawdown,
            "sharpe_ratio": sharpe_ratio,
            "beta": beta,
            "alpha": round(random.uniform(-0.1, 0.2), 4),
            "information_ratio": round(random.uniform(0.0, 1.5), 2),
            "risk_level": "high" if volatility > 0.3 else "medium" if volatility > 0.2 else "low",
            "position_size_limit": round(random.uniform(0.05, 0.30), 4),
            "stop_loss_pct": round(random.uniform(0.05, 0.15) * risk_multiplier, 4),
        }

    # ────────── 工具方法 ──────────

    @staticmethod
    def build_asset_id(profile_id: str, symbol: str) -> str:
        """构造风控 asset_id

        Args:
            profile_id: 风控配置 ID
            symbol: 股票代码

        Returns:
            asset_id 字符串
        """
        return f"risk:{profile_id}:{symbol}"

    @staticmethod
    def parse_asset_id(asset_id: str) -> tuple[str, str]:
        """解析风控 asset_id

        支持的格式：
            risk:{profile_id}:{symbol}

        Args:
            asset_id: 资产 ID

        Returns:
            (profile_id, symbol) 二元组

        Raises:
            ValueError: 格式非法
        """
        if not asset_id or not isinstance(asset_id, str):
            raise ValueError(f"asset_id 不能为空: {asset_id!r}")

        parts = asset_id.split(":")
        if len(parts) < 3 or parts[0] != "risk":
            raise ValueError(
                f"风控 asset_id 格式错误: {asset_id!r} "
                f"(期望 risk:profile_id:symbol)"
            )

        profile_id = parts[1]
        symbol = parts[2]

        if not profile_id:
            raise ValueError(f"风控配置 ID 不能为空: {asset_id!r}")
        if not symbol:
            raise ValueError(f"股票代码不能为空: {asset_id!r}")

        return profile_id, symbol

    # ────────── 属性 ──────────

    @property
    def risk_service(self) -> Optional[object]:
        """风控服务实例（只读）"""
        return self._risk_service
