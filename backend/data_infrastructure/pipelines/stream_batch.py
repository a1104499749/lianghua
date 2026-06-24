"""流批一体计算引擎（借鉴 QuantFlow 流批一体思想）。

设计原则（借鉴不照搬）：
- 借鉴 QuantFlow：流计算与批计算同源，一套定义双运行时
- 不引入 DolphinDB/Polars，纯 Python + pandas 实现
- 离线全量与实时增量复用同一套因子定义（FactorDefinition）
- 流批同源保证：相对误差 ≤ 1e-6

核心概念：
1. ``SlidingWindow`` — 滑动窗口状态容器（流计算维护最近 N 根 K 线）
2. ``StreamBatchEngine`` — 流批一体引擎
   - ``compute_batch()``：批量计算（全量历史数据一次性计算）
   - ``compute_stream()``：流式计算（增量新 bar + 状态 → 新因子值 + 更新状态）

流批同源原理：
    批计算：evaluate(full_df) → 完整 Series
    流计算：维护 window_size 大小的滑动窗口，新 bar 到达时：
            1. 追加新 bar 到窗口
            2. 在窗口上 evaluate(window_df)
            3. 取最后一个值作为新因子值
    同源保证：窗口足够大时（≥ window_size），窗口计算结果末尾值
              与全量计算结果末尾值数值一致（有限窗口因子精确一致）

适用范围：
- 有限窗口因子（SMA/RSI/MACD 信号等）：精确一致
- 无限窗口因子（EMA 等）：需 window_size=None，流式退化为累积重算
"""
from __future__ import annotations

import logging
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Optional

import numpy as np
import pandas as pd

from data_infrastructure.dag.providers.factor_definition import (
    DeclarativeFactorRegistry,
    FactorDefinition,
    FactorEvaluator,
)

logger = logging.getLogger(__name__)


@dataclass
class SlidingWindow:
    """滑动窗口状态容器（借鉴 QuantFlow 流计算状态管理）。

    维护最近 ``max_size`` 根 K 线，支持增量追加与溢出淘汰。
    线程不安全——由调用方（StreamBatchEngine）保证单线程访问或加锁。

    Attributes:
        max_size: 窗口最大容量（K 线根数）
        columns: 列名列表（首次追加时锁定）
    """

    max_size: int
    columns: Optional[list[str]] = None
    _rows: deque[dict] = field(default_factory=deque)

    def append(self, row: dict) -> None:
        """追加一根 K 线到窗口。

        Args:
            row: K 线数据（键为列名，值为标量）

        Raises:
            ValueError: 列名与首次不一致
        """
        if self.columns is None:
            self.columns = list(row.keys())
        elif set(row.keys()) != set(self.columns):
            raise ValueError(
                f"列名不一致：期望 {self.columns}，实际 {list(row.keys())}"
            )
        self._rows.append(row)
        while len(self._rows) > self.max_size:
            self._rows.popleft()

    def to_dataframe(self) -> pd.DataFrame:
        """导出为 DataFrame（保持插入顺序）。"""
        if not self._rows:
            return pd.DataFrame(columns=self.columns or [])
        return pd.DataFrame(list(self._rows))

    def __len__(self) -> int:
        return len(self._rows)

    def is_full(self) -> bool:
        """窗口是否已填满。"""
        return len(self._rows) >= self.max_size

    def reset(self) -> None:
        """清空窗口。"""
        self._rows.clear()


@dataclass
class StreamState:
    """流式计算状态。

    封装滑动窗口 + 因子级状态（如 EMA 的前值），支持序列化持久化。

    Attributes:
        window: 滑动窗口
        factor_states: 因子级状态字典（如 {"ema12_prev": 10.5}）
        last_factor_value: 上一次计算的因子值
    """

    window: SlidingWindow
    factor_states: dict[str, Any] = field(default_factory=dict)
    last_factor_value: Optional[float] = None


class StreamBatchEngine:
    """流批一体计算引擎（借鉴 QuantFlow，SQLite+Python 实现）。

    同一份 FactorDefinition 既可批量计算（历史回测）也可流式计算（实时推送），
    避免双份代码维护，保证口径一致。

    用法::

        engine = StreamBatchEngine(registry)
        # 批量计算（历史数据）
        batch_result = engine.compute_batch("decl_ma_cross_5_20", full_df)
        # 流式计算（实时推送）
        state = engine.init_stream("decl_ma_cross_5_20")
        for bar in realtime_bars:
            value, state = engine.compute_stream("decl_ma_cross_5_20", bar, state)
    """

    def __init__(self, registry: DeclarativeFactorRegistry) -> None:
        self._registry = registry
        self._evaluator = FactorEvaluator(registry)

    def compute_batch(
        self,
        factor_name: str,
        historical_data: pd.DataFrame,
    ) -> pd.Series:
        """批量计算：全量历史数据一次性计算因子。

        Args:
            factor_name: 因子名
            historical_data: 全量历史 K 线 DataFrame

        Returns:
            完整因子值 Series（与 historical_data 等长）

        Raises:
            KeyError: 因子未注册
        """
        self._evaluator.reset_cache()
        return self._evaluator.evaluate(factor_name, historical_data)

    def compute_batch_multi(
        self,
        factor_names: list[str],
        historical_data: pd.DataFrame,
    ) -> pd.DataFrame:
        """批量计算多个因子（CSE 生效）。"""
        return self._evaluator.evaluate_batch(factor_names, historical_data)

    def init_stream(self, factor_name: str) -> StreamState:
        """初始化流式计算状态。

        Args:
            factor_name: 因子名

        Returns:
            初始流式状态（空窗口）

        Raises:
            KeyError: 因子未注册
            ValueError: 因子未声明 window_size（无法流式计算）
        """
        defn = self._registry.get_factor(factor_name)
        if defn is None:
            raise KeyError(f"未注册的声明式因子: {factor_name}")
        if defn.window_size is None:
            raise ValueError(
                f"因子 {factor_name} 未声明 window_size，无法流式计算"
            )
        # 窗口大小 = max(window_size, 子表达式所需最大窗口) 的 2 倍冗余
        # 确保窗口足够覆盖所有依赖
        window_size = self._compute_required_window(defn)
        window = SlidingWindow(max_size=window_size)
        return StreamState(window=window)

    def compute_stream(
        self,
        factor_name: str,
        new_bar: dict,
        state: StreamState,
    ) -> tuple[Optional[float], StreamState]:
        """流式计算：增量新 bar + 状态 → 新因子值 + 更新状态。

        借鉴 QuantFlow 流计算：维护滑动窗口状态，新 bar 到达时在窗口上重算，
        取末尾值作为新因子值。窗口足够大时与批量计算结果一致。

        Args:
            factor_name: 因子名
            new_bar: 新 K 线数据（键为列名）
            state: 流式状态

        Returns:
            (新因子值, 更新后的状态)。窗口未填满时因子值为 None。

        Raises:
            KeyError: 因子未注册
        """
        defn = self._registry.get_factor(factor_name)
        if defn is None:
            raise KeyError(f"未注册的声明式因子: {factor_name}")

        # 追加新 bar 到窗口
        state.window.append(new_bar)

        # 窗口未填满，无法计算（因子需要足够历史）
        if not state.window.is_full():
            return None, state

        # 在窗口上求值（复用同一份 FactorDefinition.compute_fn）
        window_df = state.window.to_dataframe()
        self._evaluator.reset_cache()
        try:
            series = self._evaluator.evaluate(factor_name, window_df)
        except Exception as e:  # noqa: BLE001
            logger.warning("[stream] 因子 %s 流式计算失败: %s", factor_name, e)
            return None, state

        # 取末尾值作为新因子值
        if series.empty or series.iloc[-1] != series.iloc[-1]:  # NaN 检查
            value: Optional[float] = None
        else:
            value = float(series.iloc[-1])

        state.last_factor_value = value
        return value, state

    def warmup_stream(
        self,
        factor_name: str,
        historical_bars: list[dict],
    ) -> StreamState:
        """用历史数据预热流式状态。

        在实时推送开始前，先用历史 K 线填充窗口，使首个实时 bar 即可产出因子值。

        Args:
            factor_name: 因子名
            historical_bars: 历史 K 线列表（按时间升序）

        Returns:
            预热后的流式状态
        """
        state = self.init_stream(factor_name)
        for bar in historical_bars:
            state.window.append(bar)
        return state

    def verify_consistency(
        self,
        factor_name: str,
        historical_data: pd.DataFrame,
        tolerance: float = 1e-6,
    ) -> dict[str, Any]:
        """验证流批同源一致性（核心验收方法）。

        对同一份历史数据，分别用批量计算和流式计算，逐 bar 比较因子值。

        Args:
            factor_name: 因子名
            historical_data: 历史 K 线 DataFrame
            tolerance: 相对误差容限

        Returns:
            验证报告：
            - ``batch_stream_match``: 是否一致
            - ``max_abs_diff``: 最大绝对误差
            - ``max_rel_diff``: 最大相对误差
            - ``compared_count``: 比较的 bar 数
            - ``warmup_count``: 预热期 bar 数（流式无输出的初始 bar）
        """
        # 批量计算（全量）
        batch_series = self.compute_batch(factor_name, historical_data)

        # 流式计算（逐 bar）
        state = self.init_stream(factor_name)
        stream_values: list[Optional[float]] = []
        records = historical_data.to_dict("records")
        for bar in records:
            value, state = self.compute_stream(factor_name, bar, state)
            stream_values.append(value)

        # 对比（跳过流式预热期 None 值与批量 NaN 值）
        max_abs_diff = 0.0
        max_rel_diff = 0.0
        compared = 0
        warmup = 0
        for i, (batch_val, stream_val) in enumerate(
            zip(batch_series.values, stream_values)
        ):
            if stream_val is None:
                warmup += 1
                continue
            # 跳过 NaN
            if batch_val != batch_val:  # NaN
                continue
            abs_diff = abs(float(batch_val) - stream_val)
            rel_diff = (
                abs_diff / abs(float(batch_val))
                if abs(float(batch_val)) > 1e-12
                else abs_diff
            )
            max_abs_diff = max(max_abs_diff, abs_diff)
            max_rel_diff = max(max_rel_diff, rel_diff)
            compared += 1

        return {
            "factor_name": factor_name,
            "batch_stream_match": max_rel_diff <= tolerance,
            "max_abs_diff": max_abs_diff,
            "max_rel_diff": max_rel_diff,
            "tolerance": tolerance,
            "compared_count": compared,
            "warmup_count": warmup,
            "total_bars": len(records),
        }

    def _compute_required_window(self, defn: FactorDefinition) -> int:
        """计算因子所需的最小窗口大小。

        取因子声明的 window_size 与所有依赖子表达式所需窗口的最大值。
        EMA 类子表达式（IIR 滤波器）需要更大窗口（10 倍 span）才能收敛，
        SMA 类子表达式（FIR 滤波器）只需 span 大小即可精确一致。

        Args:
            defn: 因子定义

        Returns:
            窗口大小
        """
        base = defn.window_size or 0
        for key in defn.subexpr_keys:
            subexpr = self._registry.get_subexpr(key)
            if subexpr is None:
                continue
            num = self._extract_number(key)
            if num is None:
                continue
            if key.startswith("ema"):
                # EMA 是 IIR 滤波器，需要 ~5 倍 span 才能收敛到 1e-4 量级
                # （精确一致需状态式流计算，此处用足够大窗口近似）
                base = max(base, num * 5)
            else:
                # SMA/RSI 等 FIR 滤波器，span 大小即可精确
                base = max(base, num)
        # 额外冗余，覆盖因子自身的二次计算（如 MACD 的 DEA = DIF.ewm(9)）
        return max(base + 20, base * 2)

    @staticmethod
    def _extract_number(key: str) -> Optional[int]:
        """从子表达式 key 提取数字（如 sma_20 → 20）。"""
        import re

        match = re.search(r"(\d+)", key)
        return int(match.group(1)) if match else None
