"""
因子应用服务（v2.5 DDD applications/factor/services.py）

编排：批量计算 → 评价（IC/IR）→ 分层回测 → 衰减分析 → 报告。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any

import pandas as pd

from domains.factor.services import FactorCalculator
from domains.factor.evaluation import FactorEvaluator


@dataclass
class FactorEvaluationResult:
    """因子评价响应 DTO"""
    factor_name: str
    ic: float = 0.0
    ir: float = 0.0
    layered: pd.DataFrame = field(default_factory=pd.DataFrame)
    decay: pd.DataFrame = field(default_factory=pd.DataFrame)


class FactorApplicationService:
    """因子应用服务（编排层）"""

    def __init__(
        self,
        calculator: Optional[FactorCalculator] = None,
        evaluator: Optional[FactorEvaluator] = None,
    ):
        self.calculator = calculator or FactorCalculator()
        self.evaluator = evaluator or FactorEvaluator()

    def list_factors(self) -> List[str]:
        return self.calculator.list_factors()

    def full_evaluation(
        self,
        df: pd.DataFrame,
        factor_names: Optional[List[str]] = None,
        max_decay_lag: int = 5,
    ) -> List[FactorEvaluationResult]:
        """全量评价：IC / IR / 衰减 / 分层回测"""
        if factor_names is None:
            factor_names = self.calculator.list_factors()

        if len(df) < 30:
            return []

        factors_df = self.calculator.batch_compute(factor_names, df)
        fwd_returns = df["close"].pct_change().shift(-1)

        results: List[FactorEvaluationResult] = []
        for name in factor_names:
            if name not in factors_df.columns:
                continue
            fv = factors_df[name]
            result = FactorEvaluationResult(factor_name=name)
            result.ic = self.evaluator.calc_ic(fv, fwd_returns)
            result.ir = self.evaluator.calc_ir(fv, fwd_returns)
            result.decay = self.evaluator.calc_decay(fv, fwd_returns, max_lag=max_decay_lag)
            result.layered = self.evaluator.layered_backtest(fv, fwd_returns)
            results.append(result)

        return results

    def best_factors(
        self,
        df: pd.DataFrame,
        factor_names: Optional[List[str]] = None,
        top_n: int = 5,
    ) -> List[FactorEvaluationResult]:
        """选出 IR 最高的 top_n 因子"""
        all_results = self.full_evaluation(df, factor_names)
        return sorted(all_results, key=lambda r: abs(r.ir), reverse=True)[:top_n]
