"""
信号数据提供者（Phase 3a — SignalProvider）

包装现有的 SignalApplicationService（或领域层的信号计算），作为 DAG 引擎的
信号数据加载器。不重写信号计算逻辑，只做 Provider 接口适配。

asset_id 格式:
    signal:{rule_id}:{symbol}:{period}
    例: signal:rsi_buy:SH.600519:K_DAY
    例: signal:macd_cross:SZ.000001:K_DAY

依赖关系：
    SIGNAL depends_on FACTOR
    DAG 引擎会自动确保因子就绪后才计算信号。
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable, Dict, List, Optional

logger = logging.getLogger(__name__)

from data_infrastructure.dag.providers.base import DataProvider


class SignalProvider(DataProvider):
    """信号数据提供者 — 包装现有 SignalApplicationService

    职责：
    - 解析 asset_id 得到 rule_id / symbol / period
    - 调用 SignalApplicationService 生成信号
    - 通过 on_progress 回调报告进度
    - 支持取消计算

    线程安全：所有公共方法均线程安全。

    Attributes:
        _signal_service: SignalApplicationService 实例（可选，None 时用 mock 数据）
        _progress_cache: 加载进度缓存 {asset_id: progress}
        _cancel_flags: 取消标志 {asset_id: threading.Event}
        _loading: 正在加载的 asset_id 集合
        _lock: 内部状态锁
    """

    def __init__(
        self,
        signal_service: Optional[object] = None,
        mock_data: Optional[Dict[str, object]] = None,
    ) -> None:
        """初始化信号 Provider

        Args:
            signal_service: SignalApplicationService 实例（可选）。
                如果为 None，则使用 mock 数据模式。
            mock_data: 预设的 mock 数据字典 {asset_id: data}（可选）。
                仅在 signal_service 为 None 时使用。
        """
        self._signal_service = signal_service
        self._mock_data = mock_data or {}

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
        """加载信号数据资产

        解析 asset_id → 调用信号服务生成信号 → 返回信号列表。

        工作流程：
        1. 解析 asset_id 得到 rule_id, symbol, period
        2. 初始化取消标志与进度（0.0）
        3. 检查 mock 数据（简化模式下直接返回）
        4. 调用 signal_service 生成信号（进度 0.2 ~ 0.9）
        5. 返回信号列表，进度 1.0

        Args:
            asset_id: 格式 "signal:{rule_id}:{symbol}:{period}"
            on_progress: 进度回调（0.0 ~ 1.0）

        Returns:
            信号列表（list[dict]），每个信号包含 time_key / type / strength 等字段

        Raises:
            ValueError: asset_id 格式非法
            RuntimeError: 加载被取消
            Exception: 计算失败时原样抛出
        """
        # Step 1: 解析 asset_id
        rule_id, symbol, period = self.parse_asset_id(asset_id)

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
                raise RuntimeError(f"信号计算已取消: {asset_id}")

            # Step 3: Mock 数据模式（简化版）
            if self._signal_service is None:
                # 检查预设 mock 数据
                if asset_id in self._mock_data:
                    if on_progress:
                        on_progress(0.5)
                    # 模拟计算耗时
                    time.sleep(0.01)
                    if cancel_event.is_set():
                        raise RuntimeError(f"信号计算已取消: {asset_id}")
                    if on_progress:
                        on_progress(1.0)
                    with self._lock:
                        self._progress_cache[asset_id] = 1.0
                    return self._mock_data[asset_id]

                # 生成默认 mock 信号数据
                if on_progress:
                    on_progress(0.3)
                with self._lock:
                    self._progress_cache[asset_id] = 0.3

                if cancel_event.is_set():
                    raise RuntimeError(f"信号计算已取消: {asset_id}")

                # 生成模拟信号数据
                mock_signals = self._generate_mock_signals(rule_id, symbol, period)

                if on_progress:
                    on_progress(0.8)
                with self._lock:
                    self._progress_cache[asset_id] = 0.8

                if cancel_event.is_set():
                    raise RuntimeError(f"信号计算已取消: {asset_id}")

                if on_progress:
                    on_progress(1.0)
                with self._lock:
                    self._progress_cache[asset_id] = 1.0

                logger.debug(
                    f"[SignalProvider] Mock 信号生成完成: {asset_id} "
                    f"({len(mock_signals)} 条信号)"
                )
                return mock_signals

            # Step 4: 使用真实信号服务
            if on_progress:
                on_progress(0.2)
            with self._lock:
                self._progress_cache[asset_id] = 0.2

            if cancel_event.is_set():
                raise RuntimeError(f"信号计算已取消: {asset_id}")

            # 调用信号服务
            signals = self._compute_signals(rule_id, symbol, period)

            if cancel_event.is_set():
                raise RuntimeError(f"信号计算已取消: {asset_id}")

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
                f"[SignalProvider] 信号计算完成: {asset_id} "
                f"({len(signals) if signals is not None else 0} 条, "
                f"{elapsed_ms}ms)"
            )
            return signals

        finally:
            # 清理状态
            with self._lock:
                self._loading.discard(asset_id)
                self._cancel_flags.pop(asset_id, None)

    # ────────── 取消 ──────────

    def cancel(self, asset_id: str) -> bool:
        """取消信号计算

        设置取消标志，如果 asset_id 正在加载中则返回 True。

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

    # ────────── 信号计算（内部） ──────────

    def _compute_signals(
        self, rule_id: str, symbol: str, period: str
    ) -> List[Dict[str, object]]:
        """调用底层信号服务计算信号（内部方法）

        Args:
            rule_id: 信号规则 ID
            symbol: 股票代码
            period: K 线周期

        Returns:
            信号列表
        """
        if self._signal_service is None:
            return []

        # 尝试调用 signal_service 的方法
        try:
            # 尝试调用 generate_signals 方法
            generate_method = getattr(self._signal_service, "generate_signals", None)
            if callable(generate_method):
                return generate_method(
                    rule_id=rule_id,
                    symbol=symbol,
                    period=period,
                )

            # 尝试调用其他常见方法名
            for method_name in ["compute_signals", "get_signals", "list_signals"]:
                method = getattr(self._signal_service, method_name, None)
                if callable(method):
                    return method(symbol=symbol, period=period)
        except Exception as e:
            logger.warning(f"[SignalProvider] 信号服务调用失败: {e}")
            raise

        # 没有找到合适的方法，返回空列表
        return []

    def _generate_mock_signals(
        self, rule_id: str, symbol: str, period: str
    ) -> List[Dict[str, object]]:
        """生成 mock 信号数据（内部方法）

        Args:
            rule_id: 信号规则 ID
            symbol: 股票代码
            period: K 线周期

        Returns:
            模拟信号列表
        """
        # 生成 3-5 条模拟信号
        import random

        random.seed(hash(f"{rule_id}:{symbol}:{period}") & 0xFFFFFFFF)
        num_signals = random.randint(3, 5)

        signals: List[Dict[str, object]] = []
        base_date = "2024-01-01"

        for i in range(num_signals):
            day_offset = i * 30 + random.randint(1, 10)
            signal_type = random.choice(["buy", "sell", "strong_buy", "strong_sell"])
            signals.append({
                "time_key": f"2024-01-{day_offset:02d}".replace("-32", "-01").replace("-33", "-02").replace("-34", "-03").replace("-35", "-04").replace("-36", "-05"),
                "type": signal_type,
                "strength": round(random.uniform(0.5, 1.0), 2),
                "rule_id": rule_id,
                "symbol": symbol,
                "period": period,
                "price": round(random.uniform(50, 200), 2),
            })

        return signals

    # ────────── 工具方法 ──────────

    @staticmethod
    def build_asset_id(rule_id: str, symbol: str, period: str) -> str:
        """构造信号 asset_id

        Args:
            rule_id: 信号规则 ID
            symbol: 股票代码
            period: K 线周期

        Returns:
            asset_id 字符串
        """
        return f"signal:{rule_id}:{symbol}:{period}"

    @staticmethod
    def parse_asset_id(asset_id: str) -> tuple[str, str, str]:
        """解析信号 asset_id

        支持的格式：
            signal:{rule_id}:{symbol}:{period}

        Args:
            asset_id: 资产 ID

        Returns:
            (rule_id, symbol, period) 三元组

        Raises:
            ValueError: 格式非法
        """
        if not asset_id or not isinstance(asset_id, str):
            raise ValueError(f"asset_id 不能为空: {asset_id!r}")

        parts = asset_id.split(":")
        if len(parts) < 4 or parts[0] != "signal":
            raise ValueError(
                f"信号 asset_id 格式错误: {asset_id!r} "
                f"(期望 signal:rule_id:symbol:period)"
            )

        rule_id = parts[1]
        symbol = parts[2]
        period = parts[3]

        if not rule_id:
            raise ValueError(f"信号规则 ID 不能为空: {asset_id!r}")
        if not symbol:
            raise ValueError(f"股票代码不能为空: {asset_id!r}")
        if not period:
            raise ValueError(f"K 线周期不能为空: {asset_id!r}")

        return rule_id, symbol, period

    # ────────── 属性 ──────────

    @property
    def signal_service(self) -> Optional[object]:
        """信号服务实例（只读）"""
        return self._signal_service
