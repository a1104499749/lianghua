"""
因子应用服务（v2.5 DDD applications/factor/services.py）

编排：批量计算 → 评价（IC/IR）→ 分层回测 → 衰减分析 → 报告。
Phase 7：LLM 因子命名（输入因子公式 → 输出可读名称）。
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Protocol

import pandas as pd

from domains.factor.services import FactorCalculator
from domains.factor.evaluation import FactorEvaluator

logger = logging.getLogger(__name__)


class LLMNamerProtocol(Protocol):
    """LLM 命名器协议（解耦具体 LLM 实现）"""

    def is_available(self) -> bool: ...

    def name_factor(self, factor_formula: str, factor_values: str = "") -> str: ...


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
        llm_namer: Optional[LLMNamerProtocol] = None,
    ):
        self.calculator = calculator or FactorCalculator()
        self.evaluator = evaluator or FactorEvaluator()
        self.llm_namer = llm_namer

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

    def name_factor(
        self,
        factor_name: str,
        df: Optional[pd.DataFrame] = None,
    ) -> Dict[str, Any]:
        """LLM 因子命名（Phase 7）

        输入因子名（及可选 K 线数据用于取值示例）→ 输出可读名称。

        Args:
            factor_name: 因子注册名（如 "rsi_14"）
            df: 可选 K 线 DataFrame，用于提取近期取值示例辅助命名

        Returns:
            {
                "factor": str,            # 原因子名
                "name": str,              # LLM 生成名称（不可用时回退到原因子名）
                "llm_available": bool,    # LLM 服务是否可用
                "source": "llm" | "fallback",
            }
        """
        # 校验因子存在
        if factor_name not in self.calculator.list_factors():
            raise KeyError(f"unknown factor: {factor_name}")

        # LLM 不可用 → 直接回退
        if self.llm_namer is None or not self.llm_namer.is_available():
            logger.info("LLM 不可用，因子命名回退到原因子名: %s", factor_name)
            return {
                "factor": factor_name,
                "name": factor_name,
                "llm_available": False,
                "source": "fallback",
            }

        # 提取近期取值示例（最多 5 个非 NaN 值）
        values_str = ""
        if df is not None and not df.empty:
            try:
                fv = self.calculator.compute(factor_name, df).dropna().tail(5)
                if not fv.empty:
                    values_str = ", ".join(f"{v:.4f}" for v in fv.tolist())
            except Exception as e:
                logger.warning("提取因子取值示例失败: %s", e)

        # 公式提示：用因子名作为公式提示（领域层未存公式字段）
        formula_hint = f"factor:{factor_name}"

        try:
            name = self.llm_namer.name_factor(formula_hint, values_str).strip()
            if not name:
                name = factor_name
                source = "fallback"
            else:
                source = "llm"
        except Exception as e:
            logger.error("LLM 因子命名失败: %s", e, exc_info=True)
            name = factor_name
            source = "fallback"

        return {
            "factor": factor_name,
            "name": name,
            "llm_available": True,
            "source": source,
        }
