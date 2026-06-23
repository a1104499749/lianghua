"""
回测数据提供者（Phase 3a — BacktestProvider）

包装现有的 BacktestApplicationService，作为 DAG 引擎的
回测数据加载器。不重写回测逻辑，只做 Provider 接口适配。

asset_id 格式:
    backtest:{run_id}
    例: backtest:run_001
    例: backtest:ma_crossover_2024

依赖关系：
    BACKTEST depends_on KLINE + FACTOR + STRATEGY
    DAG 引擎会自动确保所有依赖就绪后才运行回测。
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable, Dict, Optional

logger = logging.getLogger(__name__)

from data_infrastructure.dag.providers.base import DataProvider


class BacktestProvider(DataProvider):
    """回测数据提供者 — 包装现有 BacktestApplicationService

    职责：
    - 解析 asset_id 得到 run_id
    - 调用 BacktestApplicationService 运行回测
    - 通过 on_progress 回调报告进度
    - 支持取消回测

    线程安全：所有公共方法均线程安全。

    Attributes:
        _backtest_service: BacktestApplicationService 实例（可选）
        _mock_data: 预设的 mock 数据 {run_id: data}
        _progress_cache: 加载进度缓存 {asset_id: progress}
        _cancel_flags: 取消标志 {asset_id: threading.Event}
        _loading: 正在加载的 asset_id 集合
        _lock: 内部状态锁
    """

    def __init__(
        self,
        backtest_service: Optional[object] = None,
        mock_data: Optional[Dict[str, object]] = None,
    ) -> None:
        """初始化回测 Provider

        Args:
            backtest_service: BacktestApplicationService 实例（可选）。
                如果为 None，则使用 mock 数据模式。
            mock_data: 预设的 mock 数据字典 {run_id: data}（可选）。
        """
        self._backtest_service = backtest_service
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
        """加载回测数据资产

        解析 asset_id → 运行回测 → 返回回测结果。

        Args:
            asset_id: 格式 "backtest:{run_id}"
            on_progress: 进度回调（0.0 ~ 1.0）

        Returns:
            回测结果（dict），包含 total_return / sharpe_ratio / max_drawdown / trades 等

        Raises:
            ValueError: asset_id 格式非法
            RuntimeError: 加载被取消
        """
        # Step 1: 解析 asset_id
        run_id = self.parse_asset_id(asset_id)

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
                raise RuntimeError(f"回测已取消: {asset_id}")

            # Step 3: Mock 数据模式
            if self._backtest_service is None:
                if run_id in self._mock_data:
                    # 模拟回测进度
                    for p in [0.2, 0.4, 0.6, 0.8]:
                        if cancel_event.is_set():
                            raise RuntimeError(f"回测已取消: {asset_id}")
                        if on_progress:
                            on_progress(p)
                        with self._lock:
                            self._progress_cache[asset_id] = p
                        time.sleep(0.01)

                    if on_progress:
                        on_progress(1.0)
                    with self._lock:
                        self._progress_cache[asset_id] = 1.0
                    return self._mock_data[run_id]

                # 生成默认 mock 回测数据
                # 模拟回测各阶段进度
                stages = [0.1, 0.3, 0.5, 0.7, 0.9]
                for p in stages:
                    if cancel_event.is_set():
                        raise RuntimeError(f"回测已取消: {asset_id}")
                    if on_progress:
                        on_progress(p)
                    with self._lock:
                        self._progress_cache[asset_id] = p
                    time.sleep(0.005)

                if cancel_event.is_set():
                    raise RuntimeError(f"回测已取消: {asset_id}")

                backtest_result = self._generate_mock_backtest(run_id)

                if on_progress:
                    on_progress(1.0)
                with self._lock:
                    self._progress_cache[asset_id] = 1.0

                logger.debug(
                    f"[BacktestProvider] Mock 回测完成: {asset_id}"
                )
                return backtest_result

            # Step 4: 使用真实回测服务
            if on_progress:
                on_progress(0.1)
            with self._lock:
                self._progress_cache[asset_id] = 0.1

            if cancel_event.is_set():
                raise RuntimeError(f"回测已取消: {asset_id}")

            result = self._run_backtest(run_id)

            if cancel_event.is_set():
                raise RuntimeError(f"回测已取消: {asset_id}")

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
                f"[BacktestProvider] 回测完成: {asset_id} "
                f"({elapsed_ms}ms)"
            )
            return result

        finally:
            with self._lock:
                self._loading.discard(asset_id)
                self._cancel_flags.pop(asset_id, None)

    # ────────── 取消 ──────────

    def cancel(self, asset_id: str) -> bool:
        """取消回测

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

    # ────────── 回测运行（内部） ──────────

    def _run_backtest(self, run_id: str) -> object:
        """调用底层回测服务运行回测（内部方法）

        Args:
            run_id: 回测运行 ID

        Returns:
            回测结果
        """
        if self._backtest_service is None:
            return {}

        try:
            # 尝试调用 run_backtest 方法
            run_method = getattr(self._backtest_service, "run_backtest", None)
            if callable(run_method):
                return run_method(run_id=run_id)

            # 尝试调用其他常见方法名
            for method_name in ["execute_backtest", "get_backtest_result", "run"]:
                method = getattr(self._backtest_service, method_name, None)
                if callable(method):
                    return method(run_id=run_id)
        except Exception as e:
            logger.warning(f"[BacktestProvider] 回测服务调用失败: {e}")
            raise

        return {}

    def _generate_mock_backtest(self, run_id: str) -> Dict[str, object]:
        """生成 mock 回测数据（内部方法）

        Args:
            run_id: 回测运行 ID

        Returns:
            模拟回测结果
        """
        import random

        random.seed(hash(run_id) & 0xFFFFFFFF)

        total_return = round(random.uniform(-0.2, 0.5), 4)
        sharpe_ratio = round(random.uniform(0.5, 2.5), 2)
        max_drawdown = round(random.uniform(0.05, 0.35), 4)
        win_rate = round(random.uniform(0.3, 0.7), 4)
        num_trades = random.randint(20, 200)

        # 生成交易记录
        trades = []
        symbols = ["SH.600519", "SZ.000001", "SH.600036"]
        for i in range(min(num_trades, 10)):  # 最多生成 10 条示例
            side = random.choice(["buy", "sell"])
            trades.append({
                "trade_id": f"trade_{i}",
                "symbol": random.choice(symbols),
                "side": side,
                "price": round(random.uniform(50, 200), 2),
                "quantity": random.randint(100, 1000),
                "time": f"2024-01-{i + 1:02d} 09:30:00",
                "pnl": round(random.uniform(-5000, 5000), 2),
            })

        return {
            "run_id": run_id,
            "total_return": total_return,
            "annual_return": round(total_return * 250 / 252, 4),
            "sharpe_ratio": sharpe_ratio,
            "sortino_ratio": round(sharpe_ratio * 0.8, 2),
            "max_drawdown": max_drawdown,
            "win_rate": win_rate,
            "loss_rate": round(1 - win_rate, 4),
            "profit_factor": round(random.uniform(0.8, 2.5), 2),
            "total_trades": num_trades,
            "winning_trades": int(num_trades * win_rate),
            "losing_trades": int(num_trades * (1 - win_rate)),
            "avg_win": round(random.uniform(1000, 5000), 2),
            "avg_loss": round(random.uniform(-5000, -1000), 2),
            "trades": trades,
            "start_date": "2024-01-01",
            "end_date": "2024-12-31",
            "initial_capital": 1000000,
            "final_capital": round(1000000 * (1 + total_return), 2),
        }

    # ────────── 工具方法 ──────────

    @staticmethod
    def build_asset_id(run_id: str) -> str:
        """构造回测 asset_id

        Args:
            run_id: 回测运行 ID

        Returns:
            asset_id 字符串
        """
        return f"backtest:{run_id}"

    @staticmethod
    def parse_asset_id(asset_id: str) -> str:
        """解析回测 asset_id

        支持的格式：
            backtest:{run_id}

        Args:
            asset_id: 资产 ID

        Returns:
            run_id 字符串

        Raises:
            ValueError: 格式非法
        """
        if not asset_id or not isinstance(asset_id, str):
            raise ValueError(f"asset_id 不能为空: {asset_id!r}")

        parts = asset_id.split(":")
        if len(parts) < 2 or parts[0] != "backtest":
            raise ValueError(
                f"回测 asset_id 格式错误: {asset_id!r} "
                f"(期望 backtest:run_id)"
            )

        run_id = parts[1]

        if not run_id:
            raise ValueError(f"回测运行 ID 不能为空: {asset_id!r}")

        return run_id

    # ────────── 属性 ──────────

    @property
    def backtest_service(self) -> Optional[object]:
        """回测服务实例（只读）"""
        return self._backtest_service
