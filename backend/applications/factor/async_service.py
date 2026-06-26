"""
因子异步计算应用服务（v1.1 — RFC-0005 任务依赖图集成）

职责：
1. 接收 "计算某 (code, kline_type) 的因子" 请求
2. 在后台线程池中执行：拉 K 线 → 批量算因子 → 写 factor_results 表
3. 通过 WebSocket 推送 factor_calc_progress 事件给前端通知栏
4. v1.1 任务依赖图：拉 K 线时若缓存为空，注册 waiter 等待 K 线就绪（事件驱动）
5. v3.0: 计算完成后记录数据血缘（LineageTracker）

设计原则（解耦）：
- K线 API 调用不触发因子计算，调用方显式调用本服务
- 重复请求幂等：同 (code, kline_type) 已完成的因子跳过
- 失败容错：单个因子失败不影响其他因子
- v1.1：拉 K 线不轮询 — 通过 TieredPrefetchService.add_waiter 阻塞等待
"""
from __future__ import annotations

import logging
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

import pandas as pd

from data_infrastructure.container import get_data_infra
from data_infrastructure.lineage.tracker import (
    LineageRecord,
    LineageTrackerImpl,
    ProcessingStep,
    SourceType,
)
from data_infrastructure.assets.base import AssetType, make_asset_id
from domains.factor.services import FactorCalculator
from shared.domain.broadcasting import ProgressBroadcaster

logger = logging.getLogger(__name__)


class FactorTaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"
    SKIPPED = "skipped"  # 全部因子已存在结果


@dataclass
class FactorCalcTask:
    """因子异步计算任务（内存态）"""
    task_id: str
    code: str
    kline_type: str
    factor_names: List[str]
    status: FactorTaskStatus = FactorTaskStatus.PENDING
    progress: float = 0.0
    message: str = ""
    current_factor: str = ""
    factors_done: List[str] = field(default_factory=list)
    factors_pending: List[str] = field(default_factory=list)
    factors_failed: Dict[str, str] = field(default_factory=dict)
    rows_computed: int = 0
    error: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "task_id": self.task_id,
            "code": self.code,
            "kline_type": self.kline_type,
            "factor_names": self.factor_names,
            "status": self.status.value,
            "progress": round(self.progress, 4),
            "message": self.message,
            "current_factor": self.current_factor,
            "factors_done": list(self.factors_done),
            "factors_pending": list(self.factors_pending),
            "factors_failed": dict(self.factors_failed),
            "rows_computed": self.rows_computed,
            "error": self.error,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


# v1.1：任务依赖图 waiter 超时（秒）
# 覆盖 99% 场景（futu 拉 K 线通常 < 5s）；超时后仍无数据则视为上游未启动 prefetch
DEFAULT_FACTOR_WAITER_TIMEOUT = 10.0


class FactorAsyncService:
    """因子异步计算应用服务（编排层）"""

    def __init__(
        self,
        market_data_repo: Optional[Any],
        result_repo: Optional[Any],
        calculator: Optional[FactorCalculator],
        progress_broadcaster: Optional[ProgressBroadcaster],
        prefetch_service: Optional[Any],
        waiter_timeout: float = DEFAULT_FACTOR_WAITER_TIMEOUT,
    ):
        """因子异步计算应用服务（编排层）

        Args:
            market_data_repo: 实现了 MarketDataRepository 协议的实例（K 线数据源）
            result_repo: 因子结果仓储
            calculator: 因子计算器
            progress_broadcaster: 因子计算进度广播器（RFC-0001 注入）。
                实现由 ``applications.realtime.broadcasters.ProgressBroadcasterImpl`` 提供，
                在 ``presentation.deps.get_factor_async_service`` 中实例化注入。
                **必填**：本服务不提供默认实现，缺失则 ValueError 启动失败。
            prefetch_service: 任务依赖图服务（RFC-0005 — 注入用于 add_waiter）。
                通常为 TieredPrefetchService；**必填**，缺失会导致拉 K 线时
                无法等待并发回源，触发"K 线数据为空"错误（fail-fast）。
            waiter_timeout: waiter 超时（秒），默认 10s。

        v3.0 起 max_workers 固定为 1（SQLite WAL 模式单写者）。

        v3.1 严格化：所有依赖 None 校验（fail-fast），不允许 silent degradation。
        """
        # v3.1 严格化：必填依赖运行时校验（fail-fast）
        # 设计取舍：type 用 Optional 以便测试可显式传 None 触发校验
        # 业务路径（DI 装配）必须注入真实实例
        if market_data_repo is None:
            raise ValueError("market_data_repo 必填（v3.1 严格化）")
        if result_repo is None:
            raise ValueError("result_repo 必填（v3.1 严格化）")
        if calculator is None:
            raise ValueError("calculator 必填（v3.1 严格化）")
        if progress_broadcaster is None:
            raise ValueError("progress_broadcaster 必填（v3.1 严格化）")
        if prefetch_service is None:
            raise ValueError("prefetch_service 必填（v3.1 严格化 — 任务依赖图）")

        self._market = market_data_repo
        self._results = result_repo
        self._calc = calculator
        self._executor = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="factor-calc"
        )
        # 进度广播器（RFC-0001 注入）
        self._progress_broadcaster: ProgressBroadcaster = progress_broadcaster

        # v1.1：任务依赖图（RFC-0005）— 期望为 TieredPrefetchService 或 duck-typed 对象
        self._prefetch = prefetch_service
        self._waiter_timeout = waiter_timeout

        # 任务表（task_id -> FactorCalcTask）
        self._tasks: Dict[str, FactorCalcTask] = {}
        self._tasks_lock = threading.Lock()
        # 幂等：同 (code, kline_type) 同一时刻只允许一个任务
        self._running_keys: Dict[tuple, str] = {}
        self._running_keys_lock = threading.Lock()

    # ---------- 对外 API ----------

    def list_computed_factors(self, code: str, kline_type: str) -> List[str]:
        """列出已计算的因子名"""
        return self._results.list_computed_factors(code, kline_type)

    def load_factor_results(
        self,
        code: str,
        kline_type: str,
        factor_name: str,
        start: Optional[str] = None,
        end: Optional[str] = None,
        limit: int = 0,
    ):
        """加载因子结果序列"""
        return self._results.load_results(
            code=code, kline_type=kline_type, factor_name=factor_name,
            start=start, end=end, limit=limit,
        )

    def clear_factor_results(
        self,
        code: Optional[str] = None,
        kline_type: Optional[str] = None,
    ) -> int:
        """清空因子结果，返回删除行数"""
        return self._results.clear(code=code, kline_type=kline_type)

    def submit(
        self,
        code: str,
        kline_type: str = "K_DAY",
        factor_names: Optional[List[str]] = None,
        force: bool = False,
    ) -> FactorCalcTask:
        """
        提交一个因子计算任务（异步执行）

        Args:
            code: 股票代码
            kline_type: K 线周期
            factor_names: 要算的因子名列表；None 表示全部注册因子
            force: True 时忽略已有结果，强制重算

        Returns:
            FactorCalcTask（task_id 用于查询进度）
        """
        if factor_names is None:
            factor_names = self._calc.list_factors()
        else:
            # 过滤未知因子
            all_factors = set(self._calc.list_factors())
            factor_names = [n for n in factor_names if n in all_factors]
            if not factor_names:
                raise ValueError("factor_names 全部未知，请检查注册表")

        key = (code, kline_type)
        with self._running_keys_lock:
            if key in self._running_keys:
                # 复用已有 task（不重复提交）
                existing_id = self._running_keys[key]
                task = self._tasks.get(existing_id)
                if task is not None:
                    return task

        task_id = f"factor-{code}-{kline_type}-{uuid.uuid4().hex[:8]}"
        task = FactorCalcTask(
            task_id=task_id,
            code=code,
            kline_type=kline_type,
            factor_names=list(factor_names),
        )
        task.factors_pending = list(factor_names)
        with self._tasks_lock:
            self._tasks[task_id] = task
        with self._running_keys_lock:
            self._running_keys[key] = task_id

        # 提交到后台线程
        self._executor.submit(self._run_task, task_id, force)
        return task

    def get_task(self, task_id: str) -> Optional[FactorCalcTask]:
        with self._tasks_lock:
            return self._tasks.get(task_id)

    def list_active_tasks(self) -> List[FactorCalcTask]:
        """列出运行中 / 待运行的任务（供通知栏拉取）"""
        with self._tasks_lock:
            return [
                t for t in self._tasks.values()
                if t.status in (FactorTaskStatus.PENDING, FactorTaskStatus.RUNNING)
            ]

    def list_involved_codes(self) -> List[Dict[str, Any]]:
        """列出当前正在计算的 (code, kline_type) 列表（供通知栏显示"涉及哪些股票"）"""
        with self._tasks_lock:
            active = [
                t for t in self._tasks.values()
                if t.status in (FactorTaskStatus.PENDING, FactorTaskStatus.RUNNING)
            ]
        return [
            {
                "code": t.code,
                "kline_type": t.kline_type,
                "task_id": t.task_id,
                "status": t.status.value,
                "progress": round(t.progress, 4),
                "current_factor": t.current_factor,
                "factors_done": list(t.factors_done),
                "factors_pending": list(t.factors_pending),
            }
            for t in active
        ]

    # ---------- 后台执行 ----------

    def _run_task(self, task_id: str, force: bool) -> None:
        task = self.get_task(task_id)
        if task is None:
            return

        try:
            task.status = FactorTaskStatus.RUNNING
            task.message = "拉取 K 线…"
            self._update_task(task)
            self._broadcast_progress(task)

            # 1. 拉 K 线（任务依赖图 RFC-0005 — 事件驱动等待并发回源）
            # 解决"切股票后因子计算竞态"：useTieredKLineFetch 触发的 K 线回源
            # 与因子计算任务并发进行时，进程级 fetch 锁会让 factor task 拿到空 df。
            # 通过 TieredPrefetchService.add_waiter 阻塞等待 futu_repository 写
            # 入缓存后通过 on_kline_ready 回调唤醒，避免轮询重试。
            if self._market is None:
                raise RuntimeError("market_data_repo 未配置")
            df = self._fetch_kline_via_waiter(task.code, task.kline_type)
            if df is None or df.empty:
                raise RuntimeError(f"{task.code} {task.kline_type} 无 K 线数据")

            task.rows_computed = len(df)
            task.message = f"已加载 {len(df)} 根 K 线"

            # 2. 决定要算的因子（幂等：跳过已存在的）
            if force:
                to_compute = list(task.factor_names)
            else:
                status_map = self._results.has_results(
                    task.code, task.kline_type, task.factor_names
                )
                to_compute = [n for n in task.factor_names if not status_map.get(n, False)]
                for n in task.factor_names:
                    if n not in to_compute:
                        task.factors_done.append(n)
                        if n in task.factors_pending:
                            task.factors_pending.remove(n)

            if not to_compute:
                task.status = FactorTaskStatus.SKIPPED
                task.progress = 1.0
                task.message = "全部因子已计算，跳过"
                self._update_task(task)
                self._broadcast_progress(task)
                return

            # 3. 逐因子计算
            total = len(to_compute)
            for i, name in enumerate(to_compute, start=1):
                task.current_factor = name
                if name in task.factors_pending:
                    task.factors_pending.remove(name)
                task.message = f"计算 {name} ({i}/{total})"
                self._update_task(task)
                self._broadcast_progress(task)

                try:
                    series = self._calc.compute(name, df)
                    n = self._results.save_results(
                        code=task.code, kline_type=task.kline_type,
                        factor_name=name, series=series,
                    )
                    task.factors_done.append(name)
                    logger.info(
                        "factor calc %s %s %s: %d rows",
                        task.code, task.kline_type, name, n,
                    )
                except Exception as e:
                    task.factors_failed[name] = str(e)
                    logger.exception("factor calc %s %s failed: %s", task.code, name, e)

                task.progress = i / total
                self._update_task(task)
                self._broadcast_progress(task)

            # 4. 完成
            task.status = FactorTaskStatus.DONE
            task.progress = 1.0
            failed_count = len(task.factors_failed)
            task.message = (
                f"完成，{failed_count} 个因子失败" if failed_count else "全部完成"
            )
            self._update_task(task)
            self._broadcast_progress(task)

            # 5. 记录数据血缘（v3.0）
            self._record_lineage(task, df)

        except Exception as e:
            task.status = FactorTaskStatus.FAILED
            task.error = str(e)
            task.message = f"失败: {e}"
            logger.exception("factor calc task %s failed: %s", task_id, e)
            self._update_task(task)
            self._broadcast_progress(task)
        finally:
            with self._running_keys_lock:
                self._running_keys.pop((task.code, task.kline_type), None)

    # ---------- 内部工具 ----------

    def _record_lineage(self, task: FactorCalcTask, kline_df: pd.DataFrame) -> None:
        """记录因子计算血缘（v3.0 数据基础设施层接入）。

        为每个已成功计算的因子记录 LineageRecord，包含：
        - 上游资产：K线资产
        - 处理步骤：fetch_kline / compute_factor / persist
        - 计算引擎、耗时、质量评分
        """
        try:
            infra = get_data_infra()
            lineage = infra.lineage
            kline_asset_id = make_asset_id(AssetType.KLINE, task.code, task.kline_type)

            total_start = time.perf_counter()
            for factor_name in task.factors_done:
                asset_id = make_asset_id(
                    AssetType.FACTOR, task.code, task.kline_type, factor_name
                )
                engine = self._detect_engine(factor_name)
                record = LineageRecord(
                    lineage_id=LineageTrackerImpl.make_lineage_id(),
                    asset_id=asset_id,
                    version=0,
                    source_type=SourceType.COMPUTED,
                    upstream_assets=[(kline_asset_id, 0)],
                    processing_steps=[
                        ProcessingStep(
                            name="fetch_kline",
                            engine="market_data_repo",
                            duration_ms=0.0,
                        ),
                        ProcessingStep(
                            name="compute_factor",
                            engine=engine,
                            duration_ms=0.0,
                            detail=factor_name,
                        ),
                        ProcessingStep(
                            name="persist",
                            engine="sqlite",
                            duration_ms=0.0,
                        ),
                    ],
                    compute_engine=engine,
                    compute_duration_ms=(time.perf_counter() - total_start) * 1000,
                    quality_score=100.0 - len(task.factors_failed) * 5.0,
                    quality_issues=[
                        f"因子 {name} 计算失败: {err}"
                        for name, err in task.factors_failed.items()
                    ],
                )
                lineage.record_lineage(record)
        except Exception as e:
            logger.warning("factor lineage record failed: %s", e)

    @staticmethod
    def _detect_engine(factor_name: str) -> str:
        talib_factors = {
            "rsi_14", "macd_signal", "macd_hist", "boll_position",
            "boll_up", "boll_mid", "boll_low", "boll_width",
            "atr_14", "k_value", "d_value", "kdj_j", "close_position",
        }
        if factor_name in talib_factors:
            return "talib"
        if factor_name.startswith("ema"):
            return "talib"
        return "pandas"

    def _fetch_kline_via_waiter(
        self,
        code: str,
        kline_type: str,
    ) -> pd.DataFrame:
        """拉 K 线（任务依赖图 RFC-0005 — 事件驱动等待，v3.9 adjust 对齐）

        v3.9 修正：因子计算与前端 K 线展示使用相同的前复权(QFQ)数据，避免
        "重拉 K 线(QFQ) → 因子计算等 NONE 超时"的跨 adjust 死锁。
        优先尝试 QFQ（业务默认），缓存命中立即返回；缓存为空则注册 waiter
        等待并发 fetch 完成。

        流程：
        1. 直接调 get_kline(adjust=QFQ)（缓存命中则立即返回）
        2. 若返回空 → 注册 waiter 等待并发 fetch 完成（事件驱动）
        3. 唤醒后再次 get_kline(adjust=QFQ)
        """
        assert self._market is not None  # noqa: S101
        adjust = "QFQ"
        df = self._market.get_kline(code=code, kline_type=kline_type, adjust=adjust)
        if df is not None and not df.empty:
            return df

        logger.info(
            "factor calc %s %s: 等待 K 线就绪（任务依赖图 RFC-0005）",
            code, kline_type,
        )
        ready = self._prefetch.add_waiter(
            code, kline_type, timeout=self._waiter_timeout,
        )
        if not ready:
            logger.warning(
                "factor calc %s %s: waiter 超时 (%.1fs)，上游未触发 prefetch",
                code, kline_type, self._waiter_timeout,
            )
            return df
        return self._market.get_kline(code=code, kline_type=kline_type, adjust=adjust)

    def _update_task(self, task: FactorCalcTask) -> None:
        task.updated_at = datetime.now(timezone.utc).isoformat()

    def _broadcast_progress(self, task: FactorCalcTask) -> None:
        """通过 WebSocket 推送进度（前端通知栏订阅）"""
        try:
            self._progress_broadcaster({
                "type": "factor_calc_progress",
                "task_id": task.task_id,
                "code": task.code,
                "kline_type": task.kline_type,
                "status": task.status.value,
                "progress": round(task.progress, 4),
                "current_factor": task.current_factor,
                "message": task.message,
                "factors_done": list(task.factors_done),
                "factors_pending": list(task.factors_pending),
                "factors_failed": list(task.factors_failed.keys()),
                "rows_computed": task.rows_computed,
            })
        except Exception as e:
            logger.debug("WS broadcast failed: %s", e)
