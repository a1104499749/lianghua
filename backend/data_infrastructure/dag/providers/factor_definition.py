"""声明式因子定义（借鉴 Qlib 表达式引擎 + QuantFlow 公共子表达式消除）。

设计原则（借鉴不照搬）：
- 借鉴 Qlib：因子定义与计算分离，声明式配置而非硬编码
- 借鉴 QuantFlow：公共子表达式消除（CSE），多个因子共享中间计算结果
- 不引入 Qlib/QuantFlow 任何依赖，纯 Python 装饰器 + dataclass 实现
- 因子算法保留在领域层（domains/factor/），本层只做声明与编排

核心概念：
1. ``SubexprDefinition`` — 公共子表达式（如 SMA20/EMA12），可被多个因子共享
2. ``FactorDefinition`` — 声明式因子定义（name/inputs/params/compute_fn/subexpr_keys）
3. ``DeclarativeFactorRegistry`` — 注册表，管理因子与子表达式定义
4. ``FactorEvaluator`` — 求值器，执行 CSE 优化（相同子表达式只计算一次）

与现有 ``FactorCalculator`` 的关系：
- 现有 49 因子继续走 ``FactorCalculator.compute(name, df)``，零改动
- 声明式定义是**增量增强**：新因子或需要 CSE 的因子可声明式注册
- ``FactorProvider`` 优先查声明式注册表，未命中则回退到 ``FactorCalculator``

CSE 工作原理（借鉴 QuantFlow 编译器优化）：
    SMA20 被 ma_cross_5_20 / trend_strength / price_ma_ratio 三个因子共用
    传统方式：三个因子各算一次 SMA20（3 次 rolling(20).mean()）
    CSE 方式：SMA20 作为子表达式只算一次，结果缓存后供三个因子复用
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Optional, Protocol

import pandas as pd

logger = logging.getLogger(__name__)

# 因子计算函数签名：(K线DataFrame, 子表达式字典) -> 因子Series
FactorComputeFn = Callable[[pd.DataFrame, dict[str, pd.Series]], pd.Series]
# 子表达式计算函数签名：(K线DataFrame) -> 中间结果Series
SubexprComputeFn = Callable[[pd.DataFrame], pd.Series]


@dataclass(frozen=True)
class SubexprDefinition:
    """公共子表达式定义（借鉴 QuantFlow 公共子表达式消除）。

    子表达式是可被多个因子共享的中间计算结果，例如：
    - ``sma_20``：收盘价 20 周期简单移动平均
    - ``ema_12``：收盘价 12 周期指数移动平均

    同一次求值会话中，相同 key 的子表达式只计算一次，结果缓存供所有依赖因子复用。

    Attributes:
        key: 子表达式唯一标识（如 "sma_20"）
        inputs: 依赖的输入列（如 ["close"]）
        compute_fn: 计算函数，接收 DataFrame 返回 Series
        description: 人类可读描述
    """

    key: str
    inputs: list[str]
    compute_fn: SubexprComputeFn
    description: str = ""

    def __post_init__(self) -> None:
        if not self.key:
            raise ValueError("子表达式 key 不能为空")
        if not self.inputs:
            raise ValueError(f"子表达式 {self.key} inputs 不能为空")


@dataclass(frozen=True)
class FactorDefinition:
    """声明式因子定义（借鉴 Qlib 表达式引擎思想）。

    因子定义与计算分离：
    - 声明（本类）：name / inputs / params / subexpr_keys / compute_fn
    - 计算（compute_fn）：可引用领域层算法，本层不含业务规则

    Attributes:
        name: 因子名（如 "ma_cross_5_20"）
        category: 因子分类（如 "趋势"）
        inputs: 依赖的输入列（如 ["close"]）
        params: 计算参数（如 {"fast": 5, "slow": 20}）
        subexpr_keys: 依赖的公共子表达式 key 列表（如 ["sma_5", "sma_20"]）
        compute_fn: 计算函数，签名 (df, subexprs) -> Series
        window_size: 滑动窗口大小（None 表示无有限窗口，用于流批一体）
        description: 人类可读描述
    """

    name: str
    category: str
    inputs: list[str]
    params: dict[str, Any] = field(default_factory=dict)
    subexpr_keys: list[str] = field(default_factory=list)
    compute_fn: Optional[FactorComputeFn] = None
    window_size: Optional[int] = None
    description: str = ""

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("因子 name 不能为空")
        if not self.inputs:
            raise ValueError(f"因子 {self.name} inputs 不能为空")

    def evaluate(
        self,
        df: pd.DataFrame,
        subexprs: Optional[dict[str, pd.Series]] = None,
    ) -> pd.Series:
        """计算因子值。

        Args:
            df: K 线 DataFrame
            subexprs: 已计算的公共子表达式字典（由 FactorEvaluator 预填充）

        Returns:
            因子值 Series

        Raises:
            ValueError: 未绑定 compute_fn
        """
        if self.compute_fn is None:
            raise ValueError(f"因子 {self.name} 未绑定 compute_fn")
        return self.compute_fn(df, subexprs or {})


def factor_definition(
    name: str,
    category: str,
    inputs: list[str],
    params: Optional[dict[str, Any]] = None,
    subexpr_keys: Optional[list[str]] = None,
    window_size: Optional[int] = None,
    description: str = "",
) -> Callable[[FactorComputeFn], FactorComputeFn]:
    """声明式因子定义装饰器（借鉴 Qlib 表达式声明风格）。

    用法::

        @factor_definition(
            name="ma_cross_5_20",
            category="趋势",
            inputs=["close"],
            subexpr_keys=["sma_5", "sma_20"],
            window_size=20,
        )
        def ma_cross_5_20(df: pd.DataFrame, subexprs: dict[str, pd.Series]) -> pd.Series:
            return (subexprs["sma_5"] - subexprs["sma_20"]) / df["close"]

    装饰器把 FactorDefinition 附加到函数属性 ``_factor_definition``，
    由 ``DeclarativeFactorRegistry.register_from_module`` 扫描模块收集。
    无全局可变状态，支持多注册表独立注册（测试隔离友好）。

    Args:
        name: 因子名
        category: 因子分类
        inputs: 依赖的输入列
        params: 计算参数
        subexpr_keys: 依赖的公共子表达式 key 列表
        window_size: 滑动窗口大小（流批一体用）
        description: 描述

    Returns:
        装饰器函数（返回原 compute_fn，附加 ``_factor_definition`` 属性）
    """

    def decorator(fn: FactorComputeFn) -> FactorComputeFn:
        definition = FactorDefinition(
            name=name,
            category=category,
            inputs=list(inputs),
            params=params or {},
            subexpr_keys=list(subexpr_keys or []),
            compute_fn=fn,
            window_size=window_size,
            description=description,
        )
        # 附加到函数属性，避免全局可变状态
        fn._factor_definition = definition  # type: ignore[attr-defined]
        logger.debug("[factor_definition] 注册声明式因子: %s", name)
        return fn

    return decorator


def subexpr_definition(
    key: str,
    inputs: list[str],
    description: str = "",
) -> Callable[[SubexprComputeFn], SubexprComputeFn]:
    """公共子表达式定义装饰器。

    用法::

        @subexpr_definition(key="sma_20", inputs=["close"], description="20日均线")
        def sma_20(df: pd.DataFrame) -> pd.Series:
            return df["close"].rolling(20).mean()

    Args:
        key: 子表达式唯一标识
        inputs: 依赖的输入列
        description: 描述

    Returns:
        装饰器函数（返回原 compute_fn，附加 ``_subexpr_definition`` 属性）
    """

    def decorator(fn: SubexprComputeFn) -> SubexprComputeFn:
        definition = SubexprDefinition(
            key=key,
            inputs=list(inputs),
            compute_fn=fn,
            description=description,
        )
        fn._subexpr_definition = definition  # type: ignore[attr-defined]
        logger.debug("[subexpr_definition] 注册子表达式: %s", key)
        return fn

    return decorator


class DeclarativeFactorRegistry:
    """声明式因子注册表。

    管理所有声明式因子定义与公共子表达式定义，支持：
    1. 按名称查找因子/子表达式
    2. 公共子表达式依赖分析（哪些因子共享同一子表达式）
    3. CSE 命中统计（评估公共节点复用率）

    与领域层 ``FactorRegistry`` 的区别：
    - 领域层 Registry：函数式注册，``fn(df) -> Series``，无元数据
    - 本 Registry：声明式注册，含 inputs/params/subexpr_keys 元数据，支持 CSE
    """

    def __init__(self) -> None:
        self._factors: dict[str, FactorDefinition] = {}
        self._subexprs: dict[str, SubexprDefinition] = {}
        # CSE 统计：子表达式 key -> 被引用次数
        self._subexpr_ref_count: dict[str, int] = {}

    def register_factor(self, definition: FactorDefinition) -> None:
        """注册声明式因子定义。"""
        if definition.name in self._factors:
            raise ValueError(f"因子 {definition.name} 已注册")
        self._factors[definition.name] = definition
        for key in definition.subexpr_keys:
            self._subexpr_ref_count[key] = (
                self._subexpr_ref_count.get(key, 0) + 1
            )

    def register_subexpr(self, definition: SubexprDefinition) -> None:
        """注册公共子表达式定义。"""
        if definition.key in self._subexprs:
            raise ValueError(f"子表达式 {definition.key} 已注册")
        self._subexprs[definition.key] = definition

    def register_from_module(self, module: Any) -> int:
        """扫描模块收集装饰器注册的定义。

        遍历模块所有属性，收集带 ``_factor_definition`` / ``_subexpr_definition``
        属性的函数。无全局可变状态，可重复调用，支持多注册表独立注册。

        Args:
            module: 已 import 的模块（装饰器在 import 时已附加属性）

        Returns:
            注册的因子数量
        """
        count = 0
        # 先收集子表达式
        for attr_name in dir(module):
            try:
                obj = getattr(module, attr_name)
            except AttributeError:
                continue
            if not callable(obj):
                continue
            subexpr_defn = getattr(obj, "_subexpr_definition", None)
            if subexpr_defn is not None and subexpr_defn.key not in self._subexprs:
                self.register_subexpr(subexpr_defn)
            factor_defn = getattr(obj, "_factor_definition", None)
            if factor_defn is not None and factor_defn.name not in self._factors:
                self.register_factor(factor_defn)
                count += 1
        return count

    def get_factor(self, name: str) -> Optional[FactorDefinition]:
        """按名称查找因子定义。"""
        return self._factors.get(name)

    def get_subexpr(self, key: str) -> Optional[SubexprDefinition]:
        """按 key 查找子表达式定义。"""
        return self._subexprs.get(key)

    def has_factor(self, name: str) -> bool:
        return name in self._factors

    def list_factors(self) -> list[str]:
        """列出所有声明式因子名（排序）。"""
        return sorted(self._factors.keys())

    def list_subexprs(self) -> list[str]:
        """列出所有公共子表达式 key（排序）。"""
        return sorted(self._subexprs.keys())

    def factor_count(self) -> int:
        return len(self._factors)

    def subexpr_count(self) -> int:
        return len(self._subexprs)

    def get_cse_stats(self) -> dict[str, int]:
        """获取 CSE 统计：每个子表达式被多少因子引用。

        Returns:
            {subexpr_key: ref_count} — ref_count > 1 表示有复用收益
        """
        return dict(self._subexpr_ref_count)

    def get_factors_using_subexpr(self, key: str) -> list[str]:
        """获取依赖指定子表达式的所有因子名。"""
        return [
            name
            for name, defn in self._factors.items()
            if key in defn.subexpr_keys
        ]


class FactorEvaluator:
    """因子求值器（执行 CSE 优化）。

    借鉴 QuantFlow 编译器级公共子表达式消除：
    - 一次求值会话内，相同 key 的子表达式只计算一次
    - 计算结果缓存在会话级 ``_subexpr_cache``
    - 多个因子共享同一子表达式时直接取缓存

    用法::

        evaluator = FactorEvaluator(registry)
        # 单因子求值（自动计算依赖的子表达式）
        series = evaluator.evaluate("ma_cross_5_20", df)
        # 批量求值（共享子表达式缓存，CSE 生效）
        results = evaluator.evaluate_batch(["ma_cross_5_20", "trend_strength"], df)
    """

    def __init__(self, registry: DeclarativeFactorRegistry) -> None:
        self._registry = registry
        # 会话级子表达式缓存：key -> Series
        self._subexpr_cache: dict[str, pd.Series] = {}
        # CSE 命中统计
        self._cse_hits = 0
        self._cse_misses = 0

    def reset_cache(self) -> None:
        """重置会话级缓存与统计（新的一批求值前调用）。"""
        self._subexpr_cache.clear()
        self._cse_hits = 0
        self._cse_misses = 0

    def evaluate(self, factor_name: str, df: pd.DataFrame) -> pd.Series:
        """求值单个因子（自动计算并缓存依赖的子表达式）。

        Args:
            factor_name: 因子名
            df: K 线 DataFrame

        Returns:
            因子值 Series

        Raises:
            KeyError: 因子未注册
            ValueError: 因子未绑定 compute_fn 或子表达式未注册
        """
        defn = self._registry.get_factor(factor_name)
        if defn is None:
            raise KeyError(f"未注册的声明式因子: {factor_name}")
        subexprs = self._resolve_subexprs(defn.subexpr_keys, df)
        return defn.evaluate(df, subexprs)

    def evaluate_batch(
        self,
        factor_names: list[str],
        df: pd.DataFrame,
    ) -> pd.DataFrame:
        """批量求值多个因子（CSE 生效：共享子表达式只算一次）。

        同一批次内，子表达式缓存跨因子复用。例如 ma_cross_5_20 和
        trend_strength 都依赖 sma_20，sma_20 只计算一次。

        Args:
            factor_names: 因子名列表
            df: K 线 DataFrame

        Returns:
            宽表 DataFrame（每列一个因子）
        """
        self.reset_cache()
        out = pd.DataFrame(index=df.index)
        for name in factor_names:
            try:
                out[name] = self.evaluate(name, df)
            except Exception as e:  # noqa: BLE001
                logger.warning("[evaluator] 因子 %s 计算失败: %s", name, e)
                out[name] = float("nan")
        return out

    def _resolve_subexprs(
        self,
        keys: list[str],
        df: pd.DataFrame,
    ) -> dict[str, pd.Series]:
        """解析子表达式（CSE 核心：命中缓存则复用，未命中则计算并缓存）。

        Args:
            keys: 需要的子表达式 key 列表
            df: K 线 DataFrame

        Returns:
            {key: Series} 字典

        Raises:
            ValueError: 子表达式未注册
        """
        resolved: dict[str, pd.Series] = {}
        for key in keys:
            if key in self._subexpr_cache:
                # CSE 命中：复用已计算的子表达式
                self._cse_hits += 1
                resolved[key] = self._subexpr_cache[key]
                continue
            # CSE 未命中：计算并缓存
            self._cse_misses += 1
            subexpr_defn = self._registry.get_subexpr(key)
            if subexpr_defn is None:
                raise ValueError(
                    f"子表达式 {key} 未注册（被因子依赖但未定义）"
                )
            value = subexpr_defn.compute_fn(df)
            self._subexpr_cache[key] = value
            resolved[key] = value
        return resolved

    def get_cse_hit_rate(self) -> float:
        """获取 CSE 命中率（命中次数 / 总请求次数）。

        Returns:
            0.0 ~ 1.0，越高表示公共节点复用率越高
        """
        total = self._cse_hits + self._cse_misses
        return self._cse_hits / total if total > 0 else 0.0

    def get_cse_stats(self) -> dict[str, int]:
        """获取 CSE 统计。"""
        return {"hits": self._cse_hits, "misses": self._cse_misses}
