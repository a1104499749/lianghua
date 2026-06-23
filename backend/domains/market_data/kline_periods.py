"""
K线多周期统一基础设施（v3.4 domains/market_data/kline_periods.py）

为"自由切换 K线周期 / 任意点击切换股票"提供领域层统一规范：
1. KLinePeriod 枚举：12 个周期的标准定义 + 频率 + 建议因子窗口
2. time_key 标准化：ISO8601 字符串解析/校验/UTC 对齐
3. K线-因子兼容表：声明式登记"哪些因子在哪些周期语义清晰"
4. 冲突检测：time_key 格式、时序顺序、跨周期对齐、因子-周期适配

设计原则：
- 单一数据源：K线周期枚举、time_key 格式、因子-周期映射都在此文件
- 解耦：此模块不 import 任何 factor 域代码（用字符串/Protocol 反向引用）
- 纯函数：除 logger 外无 IO，单元测试无需 mock
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


# ────────── K线周期枚举（v3.4 唯一数据源）──────────


class KLinePeriod(str, Enum):
    """12 个 K线周期（v3.4 唯一数据源）

    排序按时间粒度从细到粗。
    - minute periods (K_1M ... K_120M)
    - day / week / month / quarter / year
    """
    K_1M = "K_1M"
    K_3M = "K_3M"
    K_5M = "K_5M"
    K_10M = "K_10M"
    K_15M = "K_15M"
    K_30M = "K_30M"
    K_60M = "K_60M"
    K_120M = "K_120M"
    K_DAY = "K_DAY"
    K_WEEK = "K_WEEK"
    K_MON = "K_MON"
    K_QUARTER = "K_QUARTER"
    K_YEAR = "K_YEAR"

    @property
    def is_minute(self) -> bool:
        return self.value in {
            "K_1M", "K_3M", "K_5M", "K_10M",
            "K_15M", "K_30M", "K_60M", "K_120M",
        }

    @property
    def is_intraday(self) -> bool:
        """是否盘内（分钟级）— 区分日线的隔夜 gap 计算"""
        return self.is_minute

    @property
    def minutes_per_bar(self) -> int:
        """每根 K线代表的分钟数（用于 warmup 窗口换算）"""
        return {
            "K_1M": 1, "K_3M": 3, "K_5M": 5, "K_10M": 10,
            "K_15M": 15, "K_30M": 30, "K_60M": 60, "K_120M": 120,
            "K_DAY": 240,  # A 股一天 4 小时
            "K_WEEK": 240 * 5,
            "K_MON": 240 * 20,
            "K_QUARTER": 240 * 60,
            "K_YEAR": 240 * 250,
        }[self.value]

    @property
    def pandas_freq(self) -> str:
        """pandas resample 频率码（复用 MultiPeriodAnalyzer.PERIOD_MAP 规范）"""
        return {
            "K_1M": "1min", "K_3M": "3min", "K_5M": "5min", "K_10M": "10min",
            "K_15M": "15min", "K_30M": "30min", "K_60M": "60min", "K_120M": "120min",
            "K_DAY": "D", "K_WEEK": "W", "K_MON": "ME",
            "K_QUARTER": "QE", "K_YEAR": "YE",
        }[self.value]

    @classmethod
    def is_valid(cls, value: str) -> bool:
        try:
            cls(value)
            return True
        except (ValueError, KeyError):
            return False


# ────────── time_key 标准化（v3.4 唯一格式）──────────


# ISO8601 简化模式（兼容历史数据：日级可能带 '00:00:00' 时分秒）
#   K_DAY/K_WEEK/K_MON/K_QUARTER/K_YEAR: YYYY-MM-DD 或 YYYY-MM-DD 00:00:00
#   K_1M/K_3M/.../K_120M: YYYY-MM-DD HH:MM:SS
_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_ISO_DATE_DT = re.compile(
    r"^\d{4}-\d{2}-\d{2}[T ]00:00:00$"
)  # K_DAY 在 SQLite 实际存 'YYYY-MM-DD 00:00:00'
_ISO_DATETIME = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}$")
# 兼容旧存储：YYYY-MM-DD HH:MM:SS 或 YYYY-MM-DDTHH:MM:SS
_ISO_DATETIME_LOOSE = re.compile(
    r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?$"
)


def parse_time_key(time_key: str, period: KLinePeriod) -> Optional[datetime]:
    """把 time_key 字符串解析为 aware datetime（带时区 UTC）

    Args:
        time_key: 原始字符串
        period: K线周期（决定格式：日级用 date，分钟级用 datetime）

    Returns:
        解析失败返回 None；成功返回 UTC aware datetime
    """
    if not time_key or not isinstance(time_key, str):
        return None

    s = time_key.strip()
    try:
        if period.is_minute:
            # 分钟级：必须是 YYYY-MM-DD HH:MM:SS
            if not _ISO_DATETIME_LOOSE.match(s):
                return None
            s = s.replace("T", " ")
            dt = datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S")
        else:
            # 日级及以上：YYYY-MM-DD 或 YYYY-MM-DD 00:00:00（兼容历史数据）
            if not (_ISO_DATE.match(s) or _ISO_DATE_DT.match(s)):
                return None
            if _ISO_DATE_DT.match(s):
                # 历史存储是 'YYYY-MM-DD 00:00:00'，解析时取前 10 字符
                dt = datetime.strptime(s[:10], "%Y-%m-%d")
            else:
                dt = datetime.strptime(s, "%Y-%m-%d")
        return dt.replace(tzinfo=timezone.utc)
    except (ValueError, AttributeError):
        return None


def normalize_time_key(time_key: str, period: KLinePeriod) -> str:
    """把 time_key 标准化为 ISO8601 字符串

    Args:
        time_key: 原始字符串（可能不规范）
        period: K线周期

    Returns:
        标准化字符串（失败原样返回，不抛异常）
    """
    if not time_key:
        return ""
    dt = parse_time_key(time_key, period)
    if dt is None:
        return time_key
    if period.is_minute:
        return dt.strftime("%Y-%m-%dT%H:%M:%S")
    return dt.strftime("%Y-%m-%d")


def validate_time_keys(time_keys: List[str], period: KLinePeriod) -> List[str]:
    """批量校验 time_key 格式（v3.4 校验入口）

    Returns:
        错误信息列表（空 = 全部合法）
    """
    errors: List[str] = []
    for i, tk in enumerate(time_keys):
        if parse_time_key(tk, period) is None:
            errors.append(
                f"time_key[{i}]={tk!r} 不符合 {period.value} 周期格式"
            )
            if len(errors) >= 10:
                errors.append("... (truncated)")
                break
    return errors


# ────────── K线-因子兼容表（v3.4 声明式）──────────


@dataclass(frozen=True)
class FactorCompat:
    """单个因子在某个 K线周期上的兼容性 + 语义说明"""
    factor_name: str
    supported_periods: Tuple[KLinePeriod, ...]
    description: str
    warmup_bars: int  # 至少需要多少根历史 bar 才能产生有效值


# v3.4 因子兼容表（基于 domains/factor/services.py FACTOR_REGISTRY 29 个因子）
# 规则：
#   - 所有因子都至少支持 K_DAY（基本）
#   - "分钟级语义清晰"：在 K_1M ~ K_60M 上计算的窗口参数就是字面"分钟"
#     （如 momentum_5 在 K_5M 上是 "5 根 K线"动量，相当于 25 分钟动量）
#   - "需要日级及以上"：overnight_gap（隔夜 gap）、intraday_return（日内振幅）
#   - 所有因子都支持 K_WEEK/K_MON 降采样
FACTOR_COMPAT_TABLE: Dict[str, FactorCompat] = {
    # ── 动量类（通用，所有周期）──
    "momentum_5": FactorCompat(
        factor_name="momentum_5",
        supported_periods=tuple(KLinePeriod),
        description="5 根 K线动量（pct_change 5）",
        warmup_bars=5,
    ),
    "momentum_10": FactorCompat(
        factor_name="momentum_10",
        supported_periods=tuple(KLinePeriod),
        description="10 根 K线动量",
        warmup_bars=10,
    ),
    "momentum_20": FactorCompat(
        factor_name="momentum_20",
        supported_periods=tuple(KLinePeriod),
        description="20 根 K线动量",
        warmup_bars=20,
    ),
    "momentum_60": FactorCompat(
        factor_name="momentum_60",
        supported_periods=tuple(KLinePeriod),
        description="60 根 K线动量",
        warmup_bars=60,
    ),
    # ── 均值回归类（通用）──
    "reversion_5": FactorCompat("reversion_5", tuple(KLinePeriod), "-5 根 K线反转", 5),
    "reversion_10": FactorCompat("reversion_10", tuple(KLinePeriod), "-10 根 K线反转", 10),
    "reversion_20": FactorCompat("reversion_20", tuple(KLinePeriod), "-20 根 K线反转", 20),
    "reversion_60": FactorCompat("reversion_60", tuple(KLinePeriod), "-60 根 K线反转", 60),
    # ── 波动类（通用）──
    "volatility_5": FactorCompat("volatility_5", tuple(KLinePeriod), "5 根 K线波动率", 5),
    "volatility_20": FactorCompat("volatility_20", tuple(KLinePeriod), "20 根 K线波动率", 20),
    "volatility_60": FactorCompat("volatility_60", tuple(KLinePeriod), "60 根 K线波动率", 60),
    # ── 量比类（通用）──
    "volume_ratio_5": FactorCompat("volume_ratio_5", tuple(KLinePeriod), "5 根 K线量比", 5),
    "volume_ratio_20": FactorCompat("volume_ratio_20", tuple(KLinePeriod), "20 根 K线量比", 20),
    # ── MA 交叉（通用）──
    "ma_cross_5_20": FactorCompat("ma_cross_5_20", tuple(KLinePeriod), "MA5/MA20 交叉", 20),
    "ma_cross_10_30": FactorCompat("ma_cross_10_30", tuple(KLinePeriod), "MA10/MA30 交叉", 30),
    "ma_cross_20_60": FactorCompat("ma_cross_20_60", tuple(KLinePeriod), "MA20/MA60 交叉", 60),
    # ── TA-Lib 指标（通用）──
    "rsi_14": FactorCompat("rsi_14", tuple(KLinePeriod), "RSI 14 周期", 14),
    "macd": FactorCompat("macd", tuple(KLinePeriod), "MACD (12, 26, 9)", 26),
    "kdj": FactorCompat("kdj", tuple(KLinePeriod), "KDJ (9, 3, 3)", 9),
    "boll": FactorCompat("boll", tuple(KLinePeriod), "布林带 (20, 2)", 20),
    "atr_14": FactorCompat("atr_14", tuple(KLinePeriod), "ATR 14 周期", 14),
    "cci_20": FactorCompat("cci_20", tuple(KLinePeriod), "CCI 20 周期", 20),
    # ── 日级专属因子（仅日线及以上）──
    "overnight_gap": FactorCompat(
        factor_name="overnight_gap",
        supported_periods=(
            KLinePeriod.K_DAY, KLinePeriod.K_WEEK,
            KLinePeriod.K_MON, KLinePeriod.K_QUARTER, KLinePeriod.K_YEAR,
        ),
        description="隔夜跳空（仅日级及以上）",
        warmup_bars=1,
    ),
    "intraday_return": FactorCompat(
        factor_name="intraday_return",
        supported_periods=(KLinePeriod.K_DAY,),
        description="日内振幅（仅日线）",
        warmup_bars=1,
    ),
    # ── 形态类（通用）──
    "hl_ratio": FactorCompat("hl_ratio", tuple(KLinePeriod), "最高/最低价比", 1),
    "close_position": FactorCompat("close_position", tuple(KLinePeriod), "收盘在 K线位置", 1),
    "volume_change": FactorCompat("volume_change", tuple(KLinePeriod), "成交量变化", 2),
    "turnover_stability": FactorCompat(
        "turnover_stability", tuple(KLinePeriod), "换手率稳定性", 20,
    ),
    "amount_ratio_5": FactorCompat("amount_ratio_5", tuple(KLinePeriod), "5 根 K线成交额比", 5),
    # ── 量价复合（通用）──
    "vwap": FactorCompat("vwap", tuple(KLinePeriod), "成交量加权均价", 1),
}


def get_compat(factor_name: str) -> Optional[FactorCompat]:
    """查询因子兼容性"""
    return FACTOR_COMPAT_TABLE.get(factor_name)


def is_factor_supported(factor_name: str, period: KLinePeriod) -> bool:
    """判断因子在指定 K线周期上是否语义清晰（兼容）"""
    compat = FACTOR_COMPAT_TABLE.get(factor_name)
    if compat is None:
        return False
    return period in compat.supported_periods


def list_supported_factors(period: KLinePeriod) -> List[str]:
    """列出在指定 K线周期上语义清晰的所有因子"""
    return [
        name for name, c in FACTOR_COMPAT_TABLE.items()
        if period in c.supported_periods
    ]


def suggest_factors_for_period(period: KLinePeriod) -> List[str]:
    """建议在该 K线周期上跑的因子（按 warmup_bars 升序，便于快速出分）"""
    supported = list_supported_factors(period)
    return sorted(
        supported,
        key=lambda n: FACTOR_COMPAT_TABLE[n].warmup_bars,
    )


# ────────── 冲突检测（v3.4 唯一入口）──────────


@dataclass
class ConflictReport:
    """K线数据冲突检测报告"""
    has_conflict: bool
    code: str
    period: KLinePeriod
    errors: List[str] = field(default_factory=list)  # 严重（阻塞）
    warnings: List[str] = field(default_factory=list)  # 警告（可继续）
    info: Dict[str, any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "has_conflict": self.has_conflict,
            "code": self.code,
            "period": self.period.value,
            "errors": self.errors,
            "warnings": self.warnings,
            "info": self.info,
        }


def detect_conflicts(
    code: str,
    period: KLinePeriod,
    time_keys: List[str],
    requested_factors: Optional[List[str]] = None,
) -> ConflictReport:
    """检测 K线数据 + 因子请求的冲突

    Args:
        code: 股票代码
        period: K线周期
        time_keys: K线 time_key 列表（按时间升序）
        requested_factors: 该 K线上请求计算的因子列表（可选）

    Returns:
        ConflictReport（含 errors/warnings）
    """
    report = ConflictReport(
        has_conflict=False,
        code=code,
        period=period,
        info={"row_count": len(time_keys)},
    )

    # 1. period 合法性（兼容 str 和 KLinePeriod）
    period_value = period.value if isinstance(period, KLinePeriod) else period
    if not KLinePeriod.is_valid(period_value):
        report.errors.append(f"不支持的 K线周期: {period}")
        report.has_conflict = True
        return report
    # 后续使用 KLinePeriod 枚举
    period = KLinePeriod(period_value)

    # 2. time_key 格式校验
    tk_errors = validate_time_keys(time_keys, period)
    if tk_errors:
        report.errors.extend(tk_errors)
        report.has_conflict = True
        return report  # 后续检查无意义

    # 3. 时序顺序（升序）
    if len(time_keys) >= 2:
        try:
            sorted_keys = sorted(
                time_keys,
                key=lambda s: parse_time_key(s, period) or datetime.min.replace(tzinfo=timezone.utc),
            )
            if sorted_keys != time_keys:
                report.warnings.append(
                    "time_key 顺序非升序（已自动排序不影响结果）"
                )
        except Exception as e:
            report.warnings.append(f"time_key 排序检测失败: {e}")

    # 4. 重复 time_key
    if len(time_keys) != len(set(time_keys)):
        dup = len(time_keys) - len(set(time_keys))
        report.warnings.append(f"存在 {dup} 个重复 time_key")

    # 5. 因子-周期适配
    if requested_factors:
        unsupported = [
            f for f in requested_factors
            if not is_factor_supported(f, period)
        ]
        if unsupported:
            for f in unsupported:
                report.warnings.append(
                    f"因子 {f} 在 {period.value} 周期上语义不清晰"
                )

        # 6. warmup 检查（如果能拿到 K线行数）
        if time_keys:
            for f in requested_factors:
                compat = get_compat(f)
                if compat and len(time_keys) < compat.warmup_bars:
                    report.warnings.append(
                        f"因子 {f} 需要 {compat.warmup_bars} 根 warmup bar，"
                        f"当前仅 {len(time_keys)} 根"
                    )

    return report


__all__ = [
    "KLinePeriod",
    "FactorCompat",
    "FACTOR_COMPAT_TABLE",
    "parse_time_key",
    "normalize_time_key",
    "validate_time_keys",
    "get_compat",
    "is_factor_supported",
    "list_supported_factors",
    "suggest_factors_for_period",
    "ConflictReport",
    "detect_conflicts",
]
