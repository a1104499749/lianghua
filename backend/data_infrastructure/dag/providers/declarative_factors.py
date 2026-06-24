"""声明式因子定义示例集（借鉴 Qlib 表达式引擎 + QuantFlow CSE）。

本模块演示声明式因子定义模式，包含公共子表达式与复合因子：
- 子表达式：sma_5 / sma_20 / ema_12 / ema_26（可被多因子共享）
- 复合因子：ma_cross_5_20 / trend_strength / price_ma_ratio / macd_signal

CSE 演示场景：
    sma_20 被 ma_cross_5_20 / trend_strength / price_ma_ratio 三个因子共用
    传统方式：3 次 rolling(20).mean()
    CSE 方式：sma_20 只算 1 次，结果缓存后供 3 个因子复用

注意：
- 本模块为声明式模式的示例与验证，现有 49 因子继续走 FactorCalculator（领域层）
- 子表达式为数学原语（SMA/EMA），非业务规则
- 复合因子的组合逻辑（如 ma_cross = (ma5-ma20)/close）属于因子定义，声明在此
- 生产环境可按此模式将更多因子声明式注册以获得 CSE 收益
"""
from __future__ import annotations

import pandas as pd

from data_infrastructure.dag.providers.factor_definition import (
    FactorDefinition,
    factor_definition,
    subexpr_definition,
)


# ────────── 公共子表达式（数学原语，可被多因子共享） ──────────


@subexpr_definition(key="sma_5", inputs=["close"], description="5日简单移动平均")
def sma_5(df: pd.DataFrame) -> pd.Series:
    """5 日简单移动平均（子表达式）。"""
    return df["close"].rolling(5).mean()


@subexpr_definition(key="sma_20", inputs=["close"], description="20日简单移动平均")
def sma_20(df: pd.DataFrame) -> pd.Series:
    """20 日简单移动平均（子表达式，被 3 个因子共享）。"""
    return df["close"].rolling(20).mean()


@subexpr_definition(key="sma_60", inputs=["close"], description="60日简单移动平均")
def sma_60(df: pd.DataFrame) -> pd.Series:
    """60 日简单移动平均（子表达式）。"""
    return df["close"].rolling(60).mean()


@subexpr_definition(key="ema_12", inputs=["close"], description="12日指数移动平均")
def ema_12(df: pd.DataFrame) -> pd.Series:
    """12 日指数移动平均（子表达式，MACD 共享）。"""
    return df["close"].ewm(span=12, adjust=False).mean()


@subexpr_definition(key="ema_26", inputs=["close"], description="26日指数移动平均")
def ema_26(df: pd.DataFrame) -> pd.Series:
    """26 日指数移动平均（子表达式，MACD 共享）。"""
    return df["close"].ewm(span=26, adjust=False).mean()


# ────────── 复合因子（声明式定义，复用子表达式） ──────────


@factor_definition(
    name="decl_ma_cross_5_20",
    category="趋势",
    inputs=["close"],
    subexpr_keys=["sma_5", "sma_20"],
    window_size=20,
    description="5/20 均线交叉（声明式，复用 sma_5/sma_20）",
)
def decl_ma_cross_5_20(
    df: pd.DataFrame, subexprs: dict[str, pd.Series]
) -> pd.Series:
    """5/20 均线交叉因子（声明式版本，复用子表达式）。"""
    return (subexprs["sma_5"] - subexprs["sma_20"]) / df["close"]


@factor_definition(
    name="decl_trend_strength",
    category="趋势",
    inputs=["close"],
    subexpr_keys=["sma_20"],
    window_size=20,
    description="趋势强度（声明式，复用 sma_20）",
)
def decl_trend_strength(
    df: pd.DataFrame, subexprs: dict[str, pd.Series]
) -> pd.Series:
    """趋势强度因子（声明式版本，复用 sma_20）。"""
    ma = subexprs["sma_20"]
    return (df["close"] - ma) / ma


@factor_definition(
    name="decl_price_ma_ratio",
    category="趋势",
    inputs=["close"],
    subexpr_keys=["sma_20"],
    window_size=20,
    description="价格均线比（声明式，复用 sma_20）",
)
def decl_price_ma_ratio(
    df: pd.DataFrame, subexprs: dict[str, pd.Series]
) -> pd.Series:
    """价格均线比因子（声明式版本，复用 sma_20）。"""
    return df["close"] / subexprs["sma_20"]


@factor_definition(
    name="decl_macd_signal",
    category="技术指标",
    inputs=["close"],
    subexpr_keys=["ema_12", "ema_26"],
    window_size=26,
    description="MACD 信号线（声明式，复用 ema_12/ema_26）",
)
def decl_macd_signal(
    df: pd.DataFrame, subexprs: dict[str, pd.Series]
) -> pd.Series:
    """MACD 信号线因子（声明式版本，复用 ema_12/ema_26）。

    DIF = EMA12 - EMA26
    DEA = DIF 的 9 日 EMA
    信号 = DIF - DEA
    """
    dif = subexprs["ema_12"] - subexprs["ema_26"]
    dea = dif.ewm(span=9, adjust=False).mean()
    return dif - dea


@factor_definition(
    name="decl_ma_cross_5_60",
    category="趋势",
    inputs=["close"],
    subexpr_keys=["sma_5", "sma_60"],
    window_size=60,
    description="5/60 均线交叉（声明式，复用 sma_5/sma_60）",
)
def decl_ma_cross_5_60(
    df: pd.DataFrame, subexprs: dict[str, pd.Series]
) -> pd.Series:
    """5/60 均线交叉因子（声明式版本，复用 sma_5/sma_60）。"""
    return (subexprs["sma_5"] - subexprs["sma_60"]) / df["close"]


def get_all_definitions() -> list[FactorDefinition]:
    """获取本模块所有声明式因子定义。

    通过扫描模块属性收集带 ``_factor_definition`` 的函数。
    通常配合 ``DeclarativeFactorRegistry.register_from_module`` 使用。
    """
    import sys

    mod = sys.modules[__name__]
    definitions: list[FactorDefinition] = []
    for attr_name in dir(mod):
        obj = getattr(mod, attr_name, None)
        if callable(obj) and hasattr(obj, "_factor_definition"):
            definitions.append(obj._factor_definition)  # type: ignore[attr-defined]
    return definitions
