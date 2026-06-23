"""
持仓数据提供者（Phase 3a — PortfolioProvider）

包装现有的 PortfolioApplicationService，作为 DAG 引擎的
持仓数据加载器。不重写持仓逻辑，只做 Provider 接口适配。

asset_id 格式:
    portfolio:{group_id}
    例: portfolio:default
    例: portfolio:simulation_1

持仓数据是 append-only（交易记录不断增加），版本号随交易递增。

依赖关系：
    POSITION 通常是独立的基础数据，不依赖其他数据类型。
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable, Dict, List, Optional

logger = logging.getLogger(__name__)

from data_infrastructure.dag.providers.base import DataProvider


class PortfolioProvider(DataProvider):
    """持仓数据提供者 — 包装现有 PortfolioApplicationService

    职责：
    - 解析 asset_id 得到 group_id
    - 调用 PortfolioApplicationService 获取持仓数据
    - 通过 on_progress 回调报告进度
    - 支持取消加载

    持仓数据特点：
    - append-only：交易记录不断增加
    - 版本号随每次交易递增
    - 通常不需要依赖其他数据

    线程安全：所有公共方法均线程安全。

    Attributes:
        _portfolio_service: PortfolioApplicationService 实例（可选）
        _mock_data: 预设的 mock 数据 {group_id: data}
        _progress_cache: 加载进度缓存 {asset_id: progress}
        _cancel_flags: 取消标志 {asset_id: threading.Event}
        _loading: 正在加载的 asset_id 集合
        _lock: 内部状态锁
    """

    def __init__(
        self,
        portfolio_service: Optional[object] = None,
        mock_data: Optional[Dict[str, object]] = None,
    ) -> None:
        """初始化持仓 Provider

        Args:
            portfolio_service: PortfolioApplicationService 实例（可选）。
                如果为 None，则使用 mock 数据模式。
            mock_data: 预设的 mock 数据字典 {group_id: data}（可选）。
        """
        self._portfolio_service = portfolio_service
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
        """加载持仓数据资产

        解析 asset_id → 获取持仓数据 → 返回持仓列表。

        Args:
            asset_id: 格式 "portfolio:{group_id}"
            on_progress: 进度回调（0.0 ~ 1.0）

        Returns:
            持仓数据（dict），包含 positions / cash / total_value 等字段

        Raises:
            ValueError: asset_id 格式非法
            RuntimeError: 加载被取消
        """
        # Step 1: 解析 asset_id
        group_id = self.parse_asset_id(asset_id)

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
                raise RuntimeError(f"持仓加载已取消: {asset_id}")

            # Step 3: Mock 数据模式
            if self._portfolio_service is None:
                if group_id in self._mock_data:
                    if on_progress:
                        on_progress(0.5)
                    time.sleep(0.01)
                    if cancel_event.is_set():
                        raise RuntimeError(f"持仓加载已取消: {asset_id}")
                    if on_progress:
                        on_progress(1.0)
                    with self._lock:
                        self._progress_cache[asset_id] = 1.0
                    return self._mock_data[group_id]

                # 生成默认 mock 持仓数据
                if on_progress:
                    on_progress(0.3)
                with self._lock:
                    self._progress_cache[asset_id] = 0.3

                if cancel_event.is_set():
                    raise RuntimeError(f"持仓加载已取消: {asset_id}")

                portfolio_data = self._generate_mock_portfolio(group_id)

                if on_progress:
                    on_progress(0.8)
                with self._lock:
                    self._progress_cache[asset_id] = 0.8

                if cancel_event.is_set():
                    raise RuntimeError(f"持仓加载已取消: {asset_id}")

                if on_progress:
                    on_progress(1.0)
                with self._lock:
                    self._progress_cache[asset_id] = 1.0

                logger.debug(
                    f"[PortfolioProvider] Mock 持仓生成完成: {asset_id}"
                )
                return portfolio_data

            # Step 4: 使用真实持仓服务
            if on_progress:
                on_progress(0.2)
            with self._lock:
                self._progress_cache[asset_id] = 0.2

            if cancel_event.is_set():
                raise RuntimeError(f"持仓加载已取消: {asset_id}")

            positions = self._load_portfolio(group_id)

            if cancel_event.is_set():
                raise RuntimeError(f"持仓加载已取消: {asset_id}")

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
                f"[PortfolioProvider] 持仓加载完成: {asset_id} "
                f"({elapsed_ms}ms)"
            )
            return positions

        finally:
            with self._lock:
                self._loading.discard(asset_id)
                self._cancel_flags.pop(asset_id, None)

    # ────────── 取消 ──────────

    def cancel(self, asset_id: str) -> bool:
        """取消持仓加载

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

    # ────────── 持仓加载（内部） ──────────

    def _load_portfolio(self, group_id: str) -> object:
        """调用底层持仓服务加载数据（内部方法）

        Args:
            group_id: 持仓组合 ID

        Returns:
            持仓数据
        """
        if self._portfolio_service is None:
            return {}

        try:
            # 尝试调用 get_portfolio 方法
            get_method = getattr(self._portfolio_service, "get_portfolio", None)
            if callable(get_method):
                return get_method(group_id=group_id)

            # 尝试调用其他常见方法名
            for method_name in ["get_positions", "list_positions", "get_all_positions"]:
                method = getattr(self._portfolio_service, method_name, None)
                if callable(method):
                    return method()
        except Exception as e:
            logger.warning(f"[PortfolioProvider] 持仓服务调用失败: {e}")
            raise

        return {}

    def _generate_mock_portfolio(self, group_id: str) -> Dict[str, object]:
        """生成 mock 持仓数据（内部方法）

        Args:
            group_id: 持仓组合 ID

        Returns:
            模拟持仓数据
        """
        import random

        random.seed(hash(group_id) & 0xFFFFFFFF)

        num_positions = random.randint(3, 8)
        symbols = ["SH.600519", "SZ.000001", "SH.600036", "SZ.000858",
                   "SH.601318", "SZ.000333", "SH.600276", "SZ.300750"]

        positions: List[Dict[str, object]] = []
        total_value = 0.0

        for i in range(num_positions):
            symbol = symbols[i % len(symbols)]
            quantity = random.randint(100, 1000)
            avg_cost = round(random.uniform(30, 200), 2)
            current_price = round(avg_cost * random.uniform(0.9, 1.2), 2)
            market_value = round(quantity * current_price, 2)
            total_value += market_value

            positions.append({
                "symbol": symbol,
                "quantity": quantity,
                "avg_cost": avg_cost,
                "current_price": current_price,
                "market_value": market_value,
                "profit_loss": round((current_price - avg_cost) * quantity, 2),
                "profit_loss_pct": round((current_price - avg_cost) / avg_cost * 100, 2),
            })

        cash = round(random.uniform(10000, 100000), 2)
        total_value += cash

        return {
            "group_id": group_id,
            "positions": positions,
            "cash": cash,
            "total_value": round(total_value, 2),
            "total_profit_loss": round(sum(
                p["profit_loss"] for p in positions
            ), 2),
            "position_count": num_positions,
        }

    # ────────── 工具方法 ──────────

    @staticmethod
    def build_asset_id(group_id: str) -> str:
        """构造持仓 asset_id

        Args:
            group_id: 持仓组合 ID

        Returns:
            asset_id 字符串
        """
        return f"portfolio:{group_id}"

    @staticmethod
    def parse_asset_id(asset_id: str) -> str:
        """解析持仓 asset_id

        支持的格式：
            portfolio:{group_id}
            position:{group_id}

        Args:
            asset_id: 资产 ID

        Returns:
            group_id 字符串

        Raises:
            ValueError: 格式非法
        """
        if not asset_id or not isinstance(asset_id, str):
            raise ValueError(f"asset_id 不能为空: {asset_id!r}")

        parts = asset_id.split(":")
        if len(parts) < 2 or parts[0] not in ("portfolio", "position"):
            raise ValueError(
                f"持仓 asset_id 格式错误: {asset_id!r} "
                f"(期望 portfolio:group_id 或 position:group_id)"
            )

        group_id = parts[1]

        if not group_id:
            raise ValueError(f"持仓组合 ID 不能为空: {asset_id!r}")

        return group_id

    # ────────── 属性 ──────────

    @property
    def portfolio_service(self) -> Optional[object]:
        """持仓服务实例（只读）"""
        return self._portfolio_service
