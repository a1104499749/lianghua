"""
实时数据提供者（Phase 3a — RealtimeProvider）

包装现有的 RealtimeSubscriptionService，作为 DAG 引擎的
实时数据提供者。注意：实时数据是流式的，不走 DAG 调度，
Provider 主要提供数据查询接口。

asset_id 格式:
    realtime:{symbol}:quote     — 实时报价
    realtime:{symbol}:kline     — 实时 K 线
    例: realtime:SH.600519:quote
    例: realtime:SZ.000001:kline

特点：
    - 实时数据是流式的，不走 DAG 调度
    - Provider 主要提供数据快照查询能力
    - 不参与依赖计算（作为其他类型的上游数据源）
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable, Dict, Optional

logger = logging.getLogger(__name__)

from data_infrastructure.dag.providers.base import DataProvider


# 合法的实时数据子类型
_VALID_SUBTYPES = {"quote", "kline"}


class RealtimeProvider(DataProvider):
    """实时数据提供者 — 包装现有 RealtimeSubscriptionService

    职责：
    - 解析 asset_id 得到 symbol / sub_type
    - 从实时订阅服务获取最新数据快照
    - 通过 on_progress 回调报告进度
    - 支持取消

    注意：实时数据是流式的，本 Provider 主要提供数据快照查询，
    不参与 DAG 的常规调度循环。它可以作为其他资产类型的依赖数据源。

    线程安全：所有公共方法均线程安全。

    Attributes:
        _realtime_service: RealtimeSubscriptionService 实例（可选）
        _mock_data: 预设的 mock 数据 {asset_id: data}
        _progress_cache: 加载进度缓存 {asset_id: progress}
        _cancel_flags: 取消标志 {asset_id: threading.Event}
        _loading: 正在加载的 asset_id 集合
        _lock: 内部状态锁
    """

    def __init__(
        self,
        realtime_service: Optional[object] = None,
        mock_data: Optional[Dict[str, object]] = None,
    ) -> None:
        """初始化实时数据 Provider

        Args:
            realtime_service: RealtimeSubscriptionService 实例（可选）。
                如果为 None，则使用 mock 数据模式。
            mock_data: 预设的 mock 数据字典 {asset_id: data}（可选）。
        """
        self._realtime_service = realtime_service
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
        """加载实时数据资产（获取最新快照）

        解析 asset_id → 获取实时数据快照 → 返回数据。

        注意：实时数据是流式的，这里返回的是当前时刻的数据快照。

        Args:
            asset_id: 格式 "realtime:{symbol}:{sub_type}"
            on_progress: 进度回调（0.0 ~ 1.0）

        Returns:
            实时数据快照（dict），quote 或 kline 数据

        Raises:
            ValueError: asset_id 格式非法或子类型不支持
            RuntimeError: 加载被取消
        """
        # Step 1: 解析 asset_id
        symbol, sub_type = self.parse_asset_id(asset_id)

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
                raise RuntimeError(f"实时数据加载已取消: {asset_id}")

            # Step 3: Mock 数据模式
            if self._realtime_service is None:
                if asset_id in self._mock_data:
                    if on_progress:
                        on_progress(0.5)
                    time.sleep(0.005)
                    if cancel_event.is_set():
                        raise RuntimeError(f"实时数据加载已取消: {asset_id}")
                    if on_progress:
                        on_progress(1.0)
                    with self._lock:
                        self._progress_cache[asset_id] = 1.0
                    return self._mock_data[asset_id]

                # 生成默认 mock 实时数据
                if on_progress:
                    on_progress(0.3)
                with self._lock:
                    self._progress_cache[asset_id] = 0.3

                if cancel_event.is_set():
                    raise RuntimeError(f"实时数据加载已取消: {asset_id}")

                realtime_data = self._generate_mock_realtime(symbol, sub_type)

                if on_progress:
                    on_progress(0.8)
                with self._lock:
                    self._progress_cache[asset_id] = 0.8

                if cancel_event.is_set():
                    raise RuntimeError(f"实时数据加载已取消: {asset_id}")

                if on_progress:
                    on_progress(1.0)
                with self._lock:
                    self._progress_cache[asset_id] = 1.0

                logger.debug(
                    f"[RealtimeProvider] Mock 实时数据生成完成: {asset_id}"
                )
                return realtime_data

            # Step 4: 使用真实实时服务
            if on_progress:
                on_progress(0.2)
            with self._lock:
                self._progress_cache[asset_id] = 0.2

            if cancel_event.is_set():
                raise RuntimeError(f"实时数据加载已取消: {asset_id}")

            data = self._get_realtime_data(symbol, sub_type)

            if cancel_event.is_set():
                raise RuntimeError(f"实时数据加载已取消: {asset_id}")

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
                f"[RealtimeProvider] 实时数据加载完成: {asset_id} "
                f"({elapsed_ms}ms)"
            )
            return data

        finally:
            with self._lock:
                self._loading.discard(asset_id)
                self._cancel_flags.pop(asset_id, None)

    # ────────── 取消 ──────────

    def cancel(self, asset_id: str) -> bool:
        """取消实时数据加载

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

    # ────────── 实时数据获取（内部） ──────────

    def _get_realtime_data(self, symbol: str, sub_type: str) -> object:
        """调用底层实时服务获取数据（内部方法）

        Args:
            symbol: 股票代码
            sub_type: 数据子类型（quote / kline）

        Returns:
            实时数据
        """
        if self._realtime_service is None:
            return {}

        try:
            if sub_type == "quote":
                # 尝试获取实时报价
                get_method = getattr(self._realtime_service, "get_quote", None)
                if callable(get_method):
                    return get_method(symbol=symbol)

                get_method = getattr(self._realtime_service, "get_realtime_quote", None)
                if callable(get_method):
                    return get_method(symbol)
            elif sub_type == "kline":
                # 尝试获取实时 K 线
                get_method = getattr(self._realtime_service, "get_realtime_kline", None)
                if callable(get_method):
                    return get_method(symbol=symbol)

                get_method = getattr(self._realtime_service, "get_kline", None)
                if callable(get_method):
                    return get_method(symbol=symbol)
        except Exception as e:
            logger.warning(f"[RealtimeProvider] 实时服务调用失败: {e}")
            raise

        return {}

    def _generate_mock_realtime(self, symbol: str, sub_type: str) -> Dict[str, object]:
        """生成 mock 实时数据（内部方法）

        Args:
            symbol: 股票代码
            sub_type: 数据子类型（quote / kline）

        Returns:
            模拟实时数据
        """
        import random

        random.seed(hash(f"{symbol}:{sub_type}:{int(time.time() / 60)}") & 0xFFFFFFFF)

        base_price = random.uniform(50, 200)

        if sub_type == "quote":
            # 实时报价
            last_price = round(base_price * random.uniform(0.98, 1.02), 2)
            prev_close = round(base_price, 2)
            change_pct = round((last_price - prev_close) / prev_close * 100, 2)

            return {
                "symbol": symbol,
                "last_price": last_price,
                "prev_close": prev_close,
                "open": round(prev_close * random.uniform(0.99, 1.01), 2),
                "high": round(last_price * random.uniform(1.0, 1.03), 2),
                "low": round(last_price * random.uniform(0.97, 1.0), 2),
                "volume": random.randint(100000, 10000000),
                "turnover": round(last_price * random.randint(100000, 10000000), 2),
                "change_pct": change_pct,
                "change_amount": round(last_price - prev_close, 2),
                "bid_price": [round(last_price - 0.01 * i, 2) for i in range(1, 6)],
                "bid_volume": [random.randint(100, 1000) for _ in range(5)],
                "ask_price": [round(last_price + 0.01 * i, 2) for i in range(1, 6)],
                "ask_volume": [random.randint(100, 1000) for _ in range(5)],
                "update_time": time.strftime("%Y-%m-%d %H:%M:%S"),
            }
        elif sub_type == "kline":
            # 实时 K 线（当日分钟线）
            return {
                "symbol": symbol,
                "period": "K_1M",
                "bars": [
                    {
                        "time_key": f"2024-01-15 09:{30 + i:02d}:00",
                        "open": round(base_price * (1 + i * 0.001), 2),
                        "high": round(base_price * (1 + i * 0.001 + 0.005), 2),
                        "low": round(base_price * (1 + i * 0.001 - 0.003), 2),
                        "close": round(base_price * (1 + (i + 1) * 0.001), 2),
                        "volume": random.randint(1000, 10000),
                        "turnover": round(base_price * random.randint(1000, 10000), 2),
                    }
                    for i in range(30)
                ],
                "is_realtime": True,
                "update_time": time.strftime("%Y-%m-%d %H:%M:%S"),
            }

        return {}

    # ────────── 工具方法 ──────────

    @staticmethod
    def build_asset_id(symbol: str, sub_type: str = "quote") -> str:
        """构造实时数据 asset_id

        Args:
            symbol: 股票代码
            sub_type: 数据子类型（quote / kline）

        Returns:
            asset_id 字符串
        """
        return f"realtime:{symbol}:{sub_type}"

    @staticmethod
    def parse_asset_id(asset_id: str) -> tuple[str, str]:
        """解析实时数据 asset_id

        支持的格式：
            realtime:{symbol}:quote
            realtime:{symbol}:kline
            realtime_quote:{symbol}:quote
            realtime_kline:{symbol}:kline

        Args:
            asset_id: 资产 ID

        Returns:
            (symbol, sub_type) 二元组

        Raises:
            ValueError: 格式非法或子类型不支持
        """
        if not asset_id or not isinstance(asset_id, str):
            raise ValueError(f"asset_id 不能为空: {asset_id!r}")

        parts = asset_id.split(":")
        if len(parts) < 3:
            raise ValueError(
                f"实时数据 asset_id 格式错误: {asset_id!r} "
                f"(期望 realtime:symbol:sub_type 或 realtime_quote:symbol:quote)"
            )

        prefix = parts[0]
        symbol = parts[1]
        sub_type = parts[2] if len(parts) >= 3 else ""

        # 根据前缀推导子类型（如果子类型为空或从前缀可确定）
        if prefix == "realtime_quote":
            sub_type = "quote"
        elif prefix == "realtime_kline":
            sub_type = "kline"
        elif prefix != "realtime":
            raise ValueError(
                f"实时数据 asset_id 前缀错误: {prefix!r} "
                f"(支持: realtime, realtime_quote, realtime_kline)"
            )

        if not symbol:
            raise ValueError(f"股票代码不能为空: {asset_id!r}")
        if not sub_type:
            raise ValueError(f"数据子类型不能为空: {asset_id!r}")
        if sub_type not in _VALID_SUBTYPES:
            raise ValueError(
                f"不支持的实时数据子类型: {sub_type!r} "
                f"(支持: {sorted(_VALID_SUBTYPES)})"
            )

        return symbol, sub_type

    # ────────── 属性 ──────────

    @property
    def realtime_service(self) -> Optional[object]:
        """实时服务实例（只读）"""
        return self._realtime_service

    @property
    def is_streaming(self) -> bool:
        """是否为流式数据（实时数据始终为流式）"""
        return True
