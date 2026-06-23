"""
因子 Repository（Phase 2 — DAGFactorRepository）

通过 DAG 引擎获取因子数据，对领域层透明。
实现 FactorRepository Protocol，与现有 FactorCalculator /
SQLiteFactorResultRepository 完全兼容，可通过依赖注入无缝切换。

设计原则：
- 因子计算通过 DAG 引擎调度
- 自动等待 K 线就绪（依赖 FACTOR depends_on KLINE）
- 自动记录血缘和版本（DAG 引擎集成）
- 领域层零改动（完全兼容 FactorRepository Protocol）

asset_id 格式：
    factor:{factor_name}:{code}:{kline_type}
    例: factor:rsi_14:SZ.000001:K_DAY
"""
from __future__ import annotations

import logging
from typing import List, Optional

import pandas as pd

from data_infrastructure.assets.base import AssetPriority
from data_infrastructure.dag.engine import DAGEngineImpl

logger = logging.getLogger(__name__)

# 默认等待超时（秒）
_DEFAULT_WAIT_TIMEOUT = 10.0


class DAGFactorRepository:
    """基于 DAG 引擎的因子仓储实现

    实现 domains.factor.repositories.FactorRepository Protocol。

    核心思路：
    - compute / batch_compute：构造 asset_id → 提交 DAG 引擎 → 等待就绪 → 返回数据
    - list_factors：直接委托给底层 factor_calculator
    - 自动等待 K 线依赖就绪（DAG 引擎保证）
    - 自动记录血缘和版本（DAG 引擎集成）

    Attributes:
        _dag_engine: DAG 引擎实例
        _factor_calculator: 底层 FactorCalculator（用于 list_factors 等元数据查询）
        _wait_timeout: 等待 DAG 就绪的超时时间（秒）
        _priority: 默认提交优先级
        _default_period: 默认 K 线周期
    """

    def __init__(
        self,
        dag_engine: DAGEngineImpl,
        factor_calculator: Optional[object] = None,
        wait_timeout: float = _DEFAULT_WAIT_TIMEOUT,
        priority: AssetPriority = AssetPriority.P2,
        default_period: str = "K_DAY",
    ) -> None:
        """初始化 DAG 因子仓储

        Args:
            dag_engine: DAG 引擎实例
            factor_calculator: 底层因子计算器（用于元数据查询，如 list_factors）
                如果为 None，则尝试从 dag_engine 的 factor provider 获取
            wait_timeout: 等待 DAG 就绪的超时时间（秒）
            priority: 默认提交优先级
            default_period: 默认 K 线周期
        """
        self._dag_engine = dag_engine
        self._factor_calculator = factor_calculator
        self._wait_timeout = wait_timeout
        self._priority = priority
        self._default_period = default_period

    # ────────── FactorRepository Protocol 接口 ──────────

    def list_factors(self) -> List[str]:
        """列出所有已注册因子

        直接委托给底层 factor_calculator，不走 DAG。

        Returns:
            因子名称列表（排序）
        """
        if self._factor_calculator is not None:
            list_method = getattr(self._factor_calculator, "list_factors", None)
            if callable(list_method):
                return list_method()

        # fallback: 从 DAG 引擎的 factor provider 获取
        providers = getattr(self._dag_engine, "_providers", None)
        if providers is not None:
            get_method = getattr(providers, "get", None)
            if callable(get_method):
                provider = get_method("factor")
                if provider is not None:
                    calc = getattr(provider, "factor_calculator", None)
                    if calc is not None:
                        list_method = getattr(calc, "list_factors", None)
                        if callable(list_method):
                            return list_method()

        return []

    def compute(
        self,
        factor_name: str,
        df: pd.DataFrame,
        **kwargs,
    ) -> pd.Series:
        """计算单个因子

        注意：此方法接收 DataFrame 输入，直接使用底层计算器计算，
        不走 DAG 调度（因为输入数据已在内存中）。
        DAG 调度路径走 compute_by_code 方法。

        Args:
            factor_name: 因子名称
            df: K 线 DataFrame
            **kwargs: 其他参数

        Returns:
            因子值序列
        """
        if self._factor_calculator is not None:
            compute_method = getattr(self._factor_calculator, "compute", None)
            if callable(compute_method):
                return compute_method(factor_name, df, **kwargs)

        raise RuntimeError(
            f"DAGFactorRepository: 未配置 factor_calculator，无法直接计算因子"
        )

    def batch_compute(
        self,
        factor_names: List[str],
        df: pd.DataFrame,
        **kwargs,
    ) -> pd.DataFrame:
        """批量计算因子

        注意：与 compute 类似，接收 DataFrame 输入时直接使用底层计算器，
        不走 DAG 调度。

        Args:
            factor_names: 因子名称列表
            df: K 线 DataFrame
            **kwargs: 其他参数

        Returns:
            因子值 DataFrame（每列一个因子）
        """
        if self._factor_calculator is not None:
            batch_method = getattr(self._factor_calculator, "batch_compute", None)
            if callable(batch_method):
                return batch_method(factor_names, df, **kwargs)

        # fallback: 逐个计算
        out = pd.DataFrame(index=df.index)
        for name in factor_names:
            try:
                out[name] = self.compute(name, df, **kwargs)
            except Exception as e:
                logger.warning("因子计算失败 %s: %s", name, e)
                out[name] = float("nan")
        return out

    # ────────── DAG 调度路径（核心方法）──────────

    def compute_by_code(
        self,
        factor_name: str,
        code: str,
        kline_type: str = "K_DAY",
        **kwargs,
    ) -> pd.Series:
        """通过 DAG 引擎计算因子（按股票代码）

        工作流程：
        1. 构造 factor asset_id
        2. 提交到 DAG 引擎
        3. DAG 引擎自动等待 K 线依赖就绪
        4. 等待因子计算完成
        5. 返回因子序列

        Args:
            factor_name: 因子名称
            code: 股票代码
            kline_type: K 线周期
            **kwargs: 其他参数

        Returns:
            因子值序列
        """
        asset_id = self._build_asset_id(factor_name, code, kline_type)

        # 提交到 DAG 引擎
        self._dag_engine.submit(asset_id, priority=self._priority)

        # 等待就绪
        ready = self._dag_engine.wait_for_asset(asset_id, timeout=self._wait_timeout)

        if ready:
            data = self._dag_engine.get_asset_data(asset_id)
            if data is not None:
                return self._to_series(data)

        logger.warning(
            f"[DAGFactorRepository] DAG 等待超时或数据为空: {asset_id}"
        )
        return pd.Series(dtype="float64")

    def batch_compute_by_code(
        self,
        factor_names: List[str],
        code: str,
        kline_type: str = "K_DAY",
        **kwargs,
    ) -> pd.DataFrame:
        """通过 DAG 引擎批量计算因子（按股票代码）

        提交多个因子任务到 DAG 引擎，并行等待完成。

        Args:
            factor_names: 因子名称列表
            code: 股票代码
            kline_type: K 线周期
            **kwargs: 其他参数

        Returns:
            因子值 DataFrame（每列一个因子）
        """
        asset_ids = [
            self._build_asset_id(name, code, kline_type)
            for name in factor_names
        ]

        # 批量提交
        for aid in asset_ids:
            self._dag_engine.submit(aid, priority=self._priority)

        # 逐个等待（DAG 引擎内部会并行调度）
        results = {}
        for factor_name, aid in zip(factor_names, asset_ids):
            ready = self._dag_engine.wait_for_asset(aid, timeout=self._wait_timeout)
            if ready:
                data = self._dag_engine.get_asset_data(aid)
                if data is not None:
                    results[factor_name] = self._to_series(data)
                else:
                    results[factor_name] = pd.Series(dtype="float64")
            else:
                logger.warning(f"[DAGFactorRepository] 因子超时: {aid}")
                results[factor_name] = pd.Series(dtype="float64")

        # 合并为 DataFrame
        if results:
            df = pd.DataFrame(results)
            return df
        return pd.DataFrame()

    # ────────── 内部工具方法 ──────────

    @staticmethod
    def _build_asset_id(factor_name: str, code: str, kline_type: str) -> str:
        """构造因子 asset_id

        Args:
            factor_name: 因子名称
            code: 股票代码
            kline_type: K 线周期

        Returns:
            asset_id 字符串
        """
        return f"factor:{factor_name}:{code}:{kline_type}"

    @staticmethod
    def _to_series(data: object) -> pd.Series:
        """将数据转换为 Series

        Args:
            data: 原始数据

        Returns:
            pandas Series
        """
        if isinstance(data, pd.Series):
            return data
        if isinstance(data, pd.DataFrame):
            # 如果是 DataFrame，取第一列
            if len(data.columns) > 0:
                return data.iloc[:, 0]
            return pd.Series(dtype="float64")
        if data is None:
            return pd.Series(dtype="float64")
        # 尝试从 dict 等转换
        try:
            return pd.Series(data)
        except Exception:
            return pd.Series(dtype="float64")

    # ────────── 属性 ──────────

    @property
    def dag_engine(self) -> DAGEngineImpl:
        """DAG 引擎实例（只读）"""
        return self._dag_engine

    @property
    def factor_calculator(self) -> Optional[object]:
        """底层因子计算器（只读）"""
        return self._factor_calculator
