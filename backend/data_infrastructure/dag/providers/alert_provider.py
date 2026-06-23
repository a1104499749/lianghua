"""
预警数据提供者（Phase 3a — AlertProvider）

包装现有的 AlertApplicationService，作为 DAG 引擎的
预警数据加载器。不重写预警逻辑，只做 Provider 接口适配。

asset_id 格式:
    alert:{rule_id}
    例: alert:price_breakout
    例: alert:volume_spike

依赖关系：
    ALERT depends_on SIGNAL + REALTIME_QUOTE
    DAG 引擎会自动确保信号和实时报价就绪后才触发预警。
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable, Dict, List, Optional

logger = logging.getLogger(__name__)

from data_infrastructure.dag.providers.base import DataProvider


class AlertProvider(DataProvider):
    """预警数据提供者 — 包装现有 AlertApplicationService

    职责：
    - 解析 asset_id 得到 rule_id
    - 调用 AlertApplicationService 检查并生成预警
    - 通过 on_progress 回调报告进度
    - 支持取消

    线程安全：所有公共方法均线程安全。

    Attributes:
        _alert_service: AlertApplicationService 实例（可选）
        _mock_data: 预设的 mock 数据 {rule_id: data}
        _progress_cache: 加载进度缓存 {asset_id: progress}
        _cancel_flags: 取消标志 {asset_id: threading.Event}
        _loading: 正在加载的 asset_id 集合
        _lock: 内部状态锁
    """

    def __init__(
        self,
        alert_service: Optional[object] = None,
        mock_data: Optional[Dict[str, object]] = None,
    ) -> None:
        """初始化预警 Provider

        Args:
            alert_service: AlertApplicationService 实例（可选）。
                如果为 None，则使用 mock 数据模式。
            mock_data: 预设的 mock 数据字典 {rule_id: data}（可选）。
        """
        self._alert_service = alert_service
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
        """加载预警数据资产

        解析 asset_id → 检查预警规则 → 返回预警列表。

        Args:
            asset_id: 格式 "alert:{rule_id}"
            on_progress: 进度回调（0.0 ~ 1.0）

        Returns:
            预警列表（list[dict]），每个预警包含 time / type / message / severity 等

        Raises:
            ValueError: asset_id 格式非法
            RuntimeError: 加载被取消
        """
        # Step 1: 解析 asset_id
        rule_id = self.parse_asset_id(asset_id)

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
                raise RuntimeError(f"预警计算已取消: {asset_id}")

            # Step 3: Mock 数据模式
            if self._alert_service is None:
                if rule_id in self._mock_data:
                    if on_progress:
                        on_progress(0.5)
                    time.sleep(0.01)
                    if cancel_event.is_set():
                        raise RuntimeError(f"预警计算已取消: {asset_id}")
                    if on_progress:
                        on_progress(1.0)
                    with self._lock:
                        self._progress_cache[asset_id] = 1.0
                    return self._mock_data[rule_id]

                # 生成默认 mock 预警数据
                if on_progress:
                    on_progress(0.3)
                with self._lock:
                    self._progress_cache[asset_id] = 0.3

                if cancel_event.is_set():
                    raise RuntimeError(f"预警计算已取消: {asset_id}")

                alerts = self._generate_mock_alerts(rule_id)

                if on_progress:
                    on_progress(0.8)
                with self._lock:
                    self._progress_cache[asset_id] = 0.8

                if cancel_event.is_set():
                    raise RuntimeError(f"预警计算已取消: {asset_id}")

                if on_progress:
                    on_progress(1.0)
                with self._lock:
                    self._progress_cache[asset_id] = 1.0

                logger.debug(
                    f"[AlertProvider] Mock 预警生成完成: {asset_id} "
                    f"({len(alerts)} 条)"
                )
                return alerts

            # Step 4: 使用真实预警服务
            if on_progress:
                on_progress(0.2)
            with self._lock:
                self._progress_cache[asset_id] = 0.2

            if cancel_event.is_set():
                raise RuntimeError(f"预警计算已取消: {asset_id}")

            alerts = self._compute_alerts(rule_id)

            if cancel_event.is_set():
                raise RuntimeError(f"预警计算已取消: {asset_id}")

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
                f"[AlertProvider] 预警计算完成: {asset_id} "
                f"({len(alerts) if alerts is not None else 0} 条, "
                f"{elapsed_ms}ms)"
            )
            return alerts

        finally:
            with self._lock:
                self._loading.discard(asset_id)
                self._cancel_flags.pop(asset_id, None)

    # ────────── 取消 ──────────

    def cancel(self, asset_id: str) -> bool:
        """取消预警计算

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

    # ────────── 预警计算（内部） ──────────

    def _compute_alerts(self, rule_id: str) -> List[Dict[str, object]]:
        """调用底层预警服务生成预警（内部方法）

        Args:
            rule_id: 预警规则 ID

        Returns:
            预警列表
        """
        if self._alert_service is None:
            return []

        try:
            # 尝试调用 check_alerts 方法
            check_method = getattr(self._alert_service, "check_alerts", None)
            if callable(check_method):
                return check_method(rule_id=rule_id)

            # 尝试调用其他常见方法名
            for method_name in ["evaluate_alerts", "get_alerts", "list_alerts"]:
                method = getattr(self._alert_service, method_name, None)
                if callable(method):
                    return method()
        except Exception as e:
            logger.warning(f"[AlertProvider] 预警服务调用失败: {e}")
            raise

        return []

    def _generate_mock_alerts(self, rule_id: str) -> List[Dict[str, object]]:
        """生成 mock 预警数据（内部方法）

        Args:
            rule_id: 预警规则 ID

        Returns:
            模拟预警列表
        """
        import random

        random.seed(hash(rule_id) & 0xFFFFFFFF)
        num_alerts = random.randint(1, 5)

        alert_types = ["price_breakout", "volume_spike", "rsi_overbought",
                       "rsi_oversold", "macd_cross", "support_break"]
        severities = ["info", "warning", "critical"]
        symbols = ["SH.600519", "SZ.000001", "SH.600036", "SZ.000858"]

        alerts: List[Dict[str, object]] = []
        for i in range(num_alerts):
            alerts.append({
                "alert_id": f"{rule_id}_{i}",
                "rule_id": rule_id,
                "symbol": random.choice(symbols),
                "type": random.choice(alert_types),
                "severity": random.choice(severities),
                "message": f"{rule_id} 预警触发: 检测到异常信号",
                "trigger_time": f"2024-01-{10 + i:02d} 10:30:00",
                "trigger_price": round(random.uniform(50, 200), 2),
                "acknowledged": False,
            })

        return alerts

    # ────────── 工具方法 ──────────

    @staticmethod
    def build_asset_id(rule_id: str) -> str:
        """构造预警 asset_id

        Args:
            rule_id: 预警规则 ID

        Returns:
            asset_id 字符串
        """
        return f"alert:{rule_id}"

    @staticmethod
    def parse_asset_id(asset_id: str) -> str:
        """解析预警 asset_id

        支持的格式：
            alert:{rule_id}

        Args:
            asset_id: 资产 ID

        Returns:
            rule_id 字符串

        Raises:
            ValueError: 格式非法
        """
        if not asset_id or not isinstance(asset_id, str):
            raise ValueError(f"asset_id 不能为空: {asset_id!r}")

        parts = asset_id.split(":")
        if len(parts) < 2 or parts[0] != "alert":
            raise ValueError(
                f"预警 asset_id 格式错误: {asset_id!r} "
                f"(期望 alert:rule_id)"
            )

        rule_id = parts[1]

        if not rule_id:
            raise ValueError(f"预警规则 ID 不能为空: {asset_id!r}")

        return rule_id

    # ────────── 属性 ──────────

    @property
    def alert_service(self) -> Optional[object]:
        """预警服务实例（只读）"""
        return self._alert_service
