"""
市场数据应用服务（v2.5 DDD applications/market_data/services.py）

编排层：拉数据 → 复权 → 缓存 → 因子计算 → 评价 → 返回。
组合领域服务调用，不包含业务规则。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any

import pandas as pd

from domains.market_data.services import MarketDataService
from domains.factor.services import FactorCalculator
from domains.factor.evaluation import FactorEvaluator


@dataclass
class KlineRequest:
    """K 线查询请求 DTO"""
    code: str
    kline_type: str = "K_DAY"
    start: Optional[str] = None
    end: Optional[str] = None
    adjust: str = "NONE"
    count: int = 0


@dataclass
class KlineWithFactorsResponse:
    """K 线 + 因子响应 DTO"""
    code: str
    kline_type: str
    kline: pd.DataFrame
    factors: pd.DataFrame = field(default_factory=pd.DataFrame)
    ic: Dict[str, float] = field(default_factory=dict)


class MarketDataApplicationService:
    """市场数据应用服务（编排层）"""

    def __init__(
        self,
        market_data_service: Optional[MarketDataService] = None,
        factor_calculator: Optional[FactorCalculator] = None,
        factor_evaluator: Optional[FactorEvaluator] = None,
        repository: Optional[Any] = None,
    ):
        self.market_data = market_data_service or MarketDataService()
        self.factors = factor_calculator or FactorCalculator()
        self.evaluator = factor_evaluator or FactorEvaluator()
        self.repository = repository

    def get_kline_with_factors(
        self,
        req: KlineRequest,
        factor_names: Optional[List[str]] = None,
    ) -> KlineWithFactorsResponse:
        """获取 K 线 + 同步计算因子

        编排：
        1. 从 repository 取 K 线（基础设施层）
        2. 调 FactorCalculator 批量算因子
        3. 调 FactorEvaluator 计算 IC
        4. 装入 DTO 返回
        """
        if self.repository is None:
            raise RuntimeError("repository is not configured for MarketDataApplicationService")

        df = self.repository.get_kline(
            code=req.code, kline_type=req.kline_type,
            start=req.start, end=req.end, adjust=req.adjust,
        )

        factors_df = pd.DataFrame()
        ic: Dict[str, float] = {}
        if factor_names and len(df) > 0:
            factors_df = self.factors.batch_compute(factor_names, df)
            # 计算 IC（用下 1 期收益）
            if len(df) > 1:
                fwd = df["close"].pct_change().shift(-1)
                for name in factor_names:
                    if name in factors_df.columns:
                        ic[name] = self.evaluator.calc_ic(factors_df[name], fwd)

        return KlineWithFactorsResponse(
            code=req.code, kline_type=req.kline_type,
            kline=df, factors=factors_df, ic=ic,
        )

    def save_kline(self, code: str, kline_type: str, df: pd.DataFrame) -> int:
        """保存 K 线数据到仓储

        Args:
            code: 股票代码
            kline_type: K 线周期
            df: K 线 DataFrame
        Returns:
            写入行数
        """
        if self.repository is None:
            raise RuntimeError("repository is not configured for MarketDataApplicationService")
        return self.repository.save_kline(code, kline_type, df)

    def get_kline_summary(
        self,
        code: str,
        kline_type: str = "K_DAY",
    ) -> Dict[str, Any]:
        """K 线摘要：起止日期、价格区间、收益率"""
        if self.repository is None:
            return {"code": code, "kline_type": kline_type, "error": "no repository"}

        df = self.repository.get_kline(code, kline_type)
        if len(df) == 0:
            return {"code": code, "kline_type": kline_type, "count": 0}

        return {
            "code": code,
            "kline_type": kline_type,
            "count": len(df),
            "start": str(df["time_key"].iloc[0]),
            "end": str(df["time_key"].iloc[-1]),
            "min_price": float(df["low"].min()),
            "max_price": float(df["high"].max()),
            "last_close": float(df["close"].iloc[-1]),
            "total_return": float(df["close"].iloc[-1] / df["close"].iloc[0] - 1),
        }
