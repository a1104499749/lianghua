"""
K 线质量校验器（Phase 1）

实现六层质量校验：
1. 完整性校验（completeness）
2. 格式校验（format）
3. 逻辑校验（logic）
4. 时序校验（timing）
5. 异常值检测（outlier）
6. 质量评分（scoring）

校验器输入：
    - klines: K 线数据列表，支持 dict 列表或 KLine 对象列表
    - period: K 线周期（KLinePeriod 或字符串）
    - symbol: 股票代码（用于判断涨跌幅限制）

校验器输出：
    - QualityResult: 包含 passed、score、issues 等
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from data_infrastructure.quality.engine import QualityIssue, QualityResult
from data_infrastructure.quality.validators.base import BaseValidator

# ---- 常量定义 ----

# 涨跌幅限制（按市场/板块）
PRICE_LIMIT_DEFAULT = 0.10      # A 股主板：±10%
PRICE_LIMIT_STAR = 0.20         # 科创板 / 创业板：±20%
PRICE_LIMIT_ST = 0.05           # ST 股票：±5%
PRICE_LIMIT_HK = 0.0            # 港股：无涨跌幅限制（用 0 表示不限制）
PRICE_LIMIT_US = 0.0            # 美股：无涨跌幅限制

# 异常值阈值
OUTLIER_SIGMA = 3.0             # 3-sigma 阈值
ADJACENT_CHANGE_THRESHOLD = 0.20  # 相邻涨跌幅异常阈值：20%
VOLUME_SPIKE_THRESHOLD = 10.0   # 成交量异常放大阈值：10 倍 20 日均量

# 评分权重（满分 100）
SCORE_WEIGHTS: Dict[str, float] = {
    "completeness": 30.0,
    "format": 20.0,
    "logic": 20.0,
    "timing": 15.0,
    "outlier": 15.0,
}

# 连续缺失阈值（警告）
CONSECUTIVE_MISSING_WARN = 5    # 连续缺失 5 根以上警告

# time_key 格式正则
_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_ISO_DATETIME = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}$")


# ---- 辅助函数 ----

def _is_number(val: Any) -> bool:
    """判断值是否为有效数字（排除 bool / None / NaN / Inf）。"""
    return BaseValidator._is_number(val)


def _parse_time_key(time_key: str) -> Optional[datetime]:
    """解析 time_key 为 datetime（兼容 date 和 datetime 格式）。"""
    if not isinstance(time_key, str):
        return None
    try:
        if _ISO_DATE.match(time_key):
            return datetime.strptime(time_key, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        if _ISO_DATETIME.match(time_key):
            s = time_key.replace("T", " ")
            return datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return None
    return None


def _is_minute_period(period: str) -> bool:
    """判断是否为分钟级周期。"""
    return period.startswith("K_") and period.endswith("M") and period != "K_MON"


def _get_bar_interval_seconds(period: str) -> Optional[int]:
    """获取每根 K 线的时间间隔（秒），用于均匀性校验。

    返回 None 表示无法确定间隔（如周线/月线不规则）。
    """
    minute_map = {
        "K_1M": 60,
        "K_3M": 180,
        "K_5M": 300,
        "K_10M": 600,
        "K_15M": 900,
        "K_30M": 1800,
        "K_60M": 3600,
        "K_120M": 7200,
    }
    if period in minute_map:
        return minute_map[period]
    if period == "K_DAY":
        return 86400  # 1 天
    # 周/月/季/年不规则，跳过均匀性校验
    return None


def _get_price_limit(symbol: str) -> float:
    """根据股票代码判断涨跌幅限制。

    Args:
        symbol: 股票代码，如 "SH.600519"、"SZ.300750"、"HK.00700"

    Returns:
        涨跌幅比例（如 0.10 表示 ±10%），0 表示无限制
    """
    if not symbol or "." not in symbol:
        return PRICE_LIMIT_DEFAULT

    market, code = symbol.split(".", 1)
    market = market.upper()

    if market == "HK" or market == "US":
        return PRICE_LIMIT_HK  # 无限制

    # A 股
    if code.startswith(("688", "689")):  # 科创板
        return PRICE_LIMIT_STAR
    if code.startswith(("300", "301")):  # 创业板
        return PRICE_LIMIT_STAR
    if code.startswith(("ST", "*ST")):  # ST（前缀形式）
        return PRICE_LIMIT_ST

    # 默认主板
    return PRICE_LIMIT_DEFAULT


def _estimate_expected_bars(
    start_dt: datetime,
    end_dt: datetime,
    period: str,
) -> int:
    """估算预期 K 线数量。

    日线：按交易日估算（约 250 天/年 ≈ 21 天/月），
         简化用日历日 * 5/7 估算。
    分钟线：按交易时段估算（A 股每天 4 小时 = 240 分钟）。

    Args:
        start_dt: 起始时间
        end_dt: 结束时间
        period: K 线周期

    Returns:
        估算的 K 线数量
    """
    total_days = (end_dt - start_dt).days + 1
    if total_days <= 0:
        return 1

    if period == "K_DAY":
        # 估算交易日：日历日 * 5/7（粗略）
        return max(1, int(total_days * 5 / 7))

    if _is_minute_period(period):
        # 分钟线：每个交易日约 240 分钟 / 周期分钟数
        trading_days = max(1, int(total_days * 5 / 7))
        interval = _get_bar_interval_seconds(period)
        if interval and interval > 0:
            bars_per_day = 240 * 60 // interval
            return max(1, trading_days * bars_per_day)
        return max(1, trading_days)

    if period == "K_WEEK":
        return max(1, total_days // 7 + 1)
    if period == "K_MON":
        return max(1, total_days // 30 + 1)
    if period == "K_QUARTER":
        return max(1, total_days // 90 + 1)
    if period == "K_YEAR":
        return max(1, total_days // 365 + 1)

    return max(1, total_days)


def _compute_std(values: List[float]) -> float:
    """计算标准差（总体标准差，容忍空值）。"""
    return BaseValidator._compute_std(values)


# ---- K 线数据适配层 ----

@dataclass
class _KLineBar:
    """标准化的 K 线单根数据（供校验器内部使用）。"""
    time_key: str
    open: float
    high: float
    low: float
    close: float
    volume: float
    turnover: float = 0.0


def _normalize_klines(data: Any) -> Tuple[List[_KLineBar], List[QualityIssue]]:
    """将输入的 K 线数据标准化为 _KLineBar 列表。

    支持的输入格式：
    - list[dict]: 每根 K 线为 dict，含 time_key/open/high/low/close/volume
    - list[KLine]: KLine dataclass 对象列表
    - list[RealtimeKline]: RealtimeKline 对象列表

    Args:
        data: 原始 K 线数据

    Returns:
        (标准化后的 K 线列表, 格式错误列表)
    """
    bars: List[_KLineBar] = []
    issues: List[QualityIssue] = []

    if not data or not isinstance(data, list):
        return bars, issues

    for i, item in enumerate(data):
        try:
            # dict 格式
            if isinstance(item, dict):
                bar = _KLineBar(
                    time_key=str(item.get("time_key", "")),
                    open=float(item.get("open", 0)),
                    high=float(item.get("high", 0)),
                    low=float(item.get("low", 0)),
                    close=float(item.get("close", 0)),
                    volume=float(item.get("volume", 0)),
                    turnover=float(item.get("turnover", 0)),
                )
            # dataclass 格式（KLine / RealtimeKline）
            elif hasattr(item, "time_key") and hasattr(item, "open"):
                bar = _KLineBar(
                    time_key=str(getattr(item, "time_key")),
                    open=float(getattr(item, "open")),
                    high=float(getattr(item, "high")),
                    low=float(getattr(item, "low")),
                    close=float(getattr(item, "close")),
                    volume=float(getattr(item, "volume")),
                    turnover=float(getattr(item, "turnover", 0)),
                )
            else:
                issues.append(QualityIssue(
                    level="error",
                    category="format",
                    message=f"第 {i} 根 K 线格式无法识别",
                    fix_suggestion="请确保 K 线数据为 dict 或含 time_key/open/high/low/close/volume 的对象",
                ))
                continue
            bars.append(bar)
        except (TypeError, ValueError) as e:
            issues.append(QualityIssue(
                level="error",
                category="format",
                message=f"第 {i} 根 K 线数据转换失败: {e}",
                fix_suggestion="请检查 K 线数据字段类型是否正确",
            ))

    return bars, issues


# ---- K 线校验器 ----

class KLineValidator(BaseValidator):
    """K 线质量校验器。

    对 K 线数据进行六层质量校验，并输出质量评分。
    评分低于 60 分则 passed=False，禁止下游计算。
    """

    name = "kline_validator"

    def __init__(
        self,
        period: str = "K_DAY",
        symbol: str = "",
        consecutive_missing_threshold: int = CONSECUTIVE_MISSING_WARN,
    ) -> None:
        """初始化 K 线校验器。

        Args:
            period: K 线周期，默认 K_DAY
            symbol: 股票代码，用于判断涨跌幅限制
            consecutive_missing_threshold: 连续缺失警告阈值
        """
        self.period = period
        self.symbol = symbol
        self.consecutive_missing_threshold = consecutive_missing_threshold
        self._price_limit = _get_price_limit(symbol)

    # ---- 主入口 ----

    def validate(self, data: Any) -> QualityResult:
        """执行完整的 K 线质量校验。

        Args:
            data: K 线数据（dict 列表或 KLine 对象列表）

        Returns:
            QualityResult 校验结果
        """
        issues: List[QualityIssue] = []

        # 标准化数据
        bars, format_issues = _normalize_klines(data)
        issues.extend(format_issues)

        # 计算数据哈希
        data_hash = self._compute_hash(bars)

        # ---- 第一层：完整性校验 ----
        completeness_score, completeness_issues = self._check_completeness(bars)
        issues.extend(completeness_issues)

        # 空数据直接返回
        if not bars:
            return QualityResult(
                passed=False,
                score=0.0,
                issues=issues,
                data_hash=data_hash,
            )

        # ---- 第二层：格式校验 ----
        format_score, format_issues = self._check_format(bars)
        issues.extend(format_issues)

        # ---- 第三层：逻辑校验 ----
        logic_score, logic_issues = self._check_logic(bars)
        issues.extend(logic_issues)

        # ---- 第四层：时序校验 ----
        timing_score, timing_issues = self._check_timing(bars)
        issues.extend(timing_issues)

        # ---- 第五层：异常值检测 ----
        outlier_score, outlier_issues = self._check_outliers(bars)
        issues.extend(outlier_issues)

        # ---- 第六层：质量评分 ----
        total_score = (
            completeness_score
            + format_score
            + logic_score
            + timing_score
            + outlier_score
        )
        total_score = round(total_score, 2)
        total_score = max(0.0, min(100.0, total_score))

        # 是否通过：无 error 级问题 且 得分 ≥ 60
        has_error = any(issue.level == "error" for issue in issues)
        passed = (not has_error) and (total_score >= 60.0)

        return QualityResult(
            passed=passed,
            score=total_score,
            issues=issues,
            data_hash=data_hash,
        )

    # ---- 第一层：完整性校验 ----

    def _check_completeness(self, bars: List[_KLineBar]) -> Tuple[float, List[QualityIssue]]:
        """完整性校验。

        - 数据非空
        - 交易日数量符合预期（根据日期范围估算）
        - 没有整段缺失（连续缺失超过阈值标记警告）

        Returns:
            (得分, 问题列表)
        """
        issues: List[QualityIssue] = []
        max_score = SCORE_WEIGHTS["completeness"]

        if not bars:
            issues.append(QualityIssue(
                level="error",
                category="completeness",
                message="K 线数据为空",
                fix_suggestion="请检查数据源是否返回了有效的 K 线数据",
            ))
            return 0.0, issues

        score = max_score

        # 解析首尾时间
        first_dt = _parse_time_key(bars[0].time_key)
        last_dt = _parse_time_key(bars[-1].time_key)

        if first_dt is None or last_dt is None:
            issues.append(QualityIssue(
                level="warning",
                category="completeness",
                message="无法解析 time_key，跳过完整性估算",
                fix_suggestion="请确保 time_key 格式为 YYYY-MM-DD 或 YYYY-MM-DD HH:MM:SS",
            ))
            return score * 0.8, issues  # 扣 20% 完整性分

        # 估算预期数量
        expected = _estimate_expected_bars(first_dt, last_dt, self.period)
        actual = len(bars)

        if actual < expected * 0.5:
            # 缺失超过 50%，严重
            issues.append(QualityIssue(
                level="error",
                category="completeness",
                message=(
                    f"K 线数量严重不足：实际 {actual} 根，预期约 {expected} 根 "
                    f"（缺失率 {(1 - actual/expected)*100:.1f}%）"
                ),
                fix_suggestion="请检查数据源是否完整，可能需要重新拉取",
            ))
            score *= 0.3  # 保留 30%
        elif actual < expected * 0.8:
            # 缺失 20%-50%，警告
            missing_rate = (1 - actual / expected) * 100
            issues.append(QualityIssue(
                level="warning",
                category="completeness",
                message=(
                    f"K 线数量偏少：实际 {actual} 根，预期约 {expected} 根 "
                    f"（缺失率 {missing_rate:.1f}%）"
                ),
                fix_suggestion="请确认是否存在节假日停牌等正常情况，或考虑补充数据",
            ))
            score *= 0.7  # 扣 30%
        elif actual < expected * 0.95:
            # 轻微缺失
            missing_pct = (1 - actual / expected) * 100
            issues.append(QualityIssue(
                level="info",
                category="completeness",
                message=f"K 线略有缺失：缺失率约 {missing_pct:.1f}%",
                fix_suggestion="少量缺失属正常范围（节假日/停牌），一般不影响分析",
            ))
            score *= 0.9  # 扣 10%

        # 检查连续缺失（仅日线，且有时间数据时）
        if self.period == "K_DAY" and len(bars) >= 2:
            consecutive_gaps = self._detect_consecutive_missing(bars)
            if consecutive_gaps:
                for gap_start, gap_end, gap_days in consecutive_gaps[:3]:
                    issues.append(QualityIssue(
                        level="warning",
                        category="completeness",
                        message=(
                            f"检测到连续缺失段：{gap_start} ~ {gap_end} "
                            f"（约 {gap_days} 个交易日）"
                        ),
                        fix_suggestion="请确认该时段是否为正常停牌或数据缺失",
                    ))
                if len(consecutive_gaps) > 3:
                    score *= 0.8
                else:
                    score *= 0.9

        return round(score, 2), issues

    def _detect_consecutive_missing(self, bars: List[_KLineBar]) -> List[Tuple[str, str, int]]:
        """检测连续缺失的交易日段。

        Returns:
            缺失段列表：[(起始日期, 结束日期, 缺失天数), ...]
        """
        gaps: List[Tuple[str, str, int]] = []
        threshold = self.consecutive_missing_threshold

        for i in range(1, len(bars)):
            prev_dt = _parse_time_key(bars[i - 1].time_key)
            curr_dt = _parse_time_key(bars[i].time_key)
            if prev_dt is None or curr_dt is None:
                continue

            # 计算日历天数差
            cal_days = (curr_dt - prev_dt).days
            if cal_days <= 1:
                continue

            # 估算缺失的交易日数（粗略：日历日 * 5/7）
            estimated_missing = max(0, int(cal_days * 5 / 7) - 1)
            if estimated_missing >= threshold:
                gap_start = bars[i - 1].time_key
                gap_end = bars[i].time_key
                gaps.append((gap_start, gap_end, estimated_missing))

        return gaps

    # ---- 第二层：格式校验 ----

    def _check_format(self, bars: List[_KLineBar]) -> Tuple[float, List[QualityIssue]]:
        """格式校验。

        - OHLCV 都是数字
        - 价格 > 0
        - 成交量 ≥ 0
        - time_key 格式正确

        Returns:
            (得分, 问题列表)
        """
        issues: List[QualityIssue] = []
        max_score = SCORE_WEIGHTS["format"]
        bad_bars = 0  # 有格式错误的 K 线数量
        max_report = 10  # 最多报告 10 个格式问题

        for i, bar in enumerate(bars):
            if len(issues) >= max_report:
                break

            bar_has_error = False

            # time_key 格式
            if not bar.time_key or _parse_time_key(bar.time_key) is None:
                bar_has_error = True
                if len(issues) < max_report:
                    issues.append(QualityIssue(
                        level="error",
                        category="format",
                        message=f"第 {i} 根 K 线 time_key 格式错误: {bar.time_key!r}",
                        fix_suggestion="time_key 应为 YYYY-MM-DD 或 YYYY-MM-DD HH:MM:SS 格式",
                    ))
                continue

            # 价格字段检查
            for field_name in ["open", "high", "low", "close"]:
                val = getattr(bar, field_name)
                if not _is_number(val):
                    bar_has_error = True
                    if len(issues) < max_report:
                        issues.append(QualityIssue(
                            level="error",
                            category="format",
                            message=f"第 {i} 根 K 线 {field_name} 不是有效数字: {val!r}",
                            fix_suggestion=f"请确保 {field_name} 为有效的数字类型",
                        ))
                elif val <= 0:
                    bar_has_error = True
                    if len(issues) < max_report:
                        issues.append(QualityIssue(
                            level="error",
                            category="format",
                            message=f"第 {i} 根 K 线 {field_name} ≤ 0: {val}",
                            fix_suggestion=f"价格必须大于 0，请检查数据源",
                        ))

            # 成交量检查
            if not _is_number(bar.volume):
                bar_has_error = True
                if len(issues) < max_report:
                    issues.append(QualityIssue(
                        level="error",
                        category="format",
                        message=f"第 {i} 根 K 线 volume 不是有效数字: {bar.volume!r}",
                        fix_suggestion="请确保 volume 为有效的数字类型",
                    ))
            elif bar.volume < 0:
                bar_has_error = True
                if len(issues) < max_report:
                    issues.append(QualityIssue(
                        level="error",
                        category="format",
                        message=f"第 {i} 根 K 线 volume < 0: {bar.volume}",
                        fix_suggestion="成交量不能为负数，请检查数据源",
                    ))

            if bar_has_error:
                bad_bars += 1

        # 评分：按有格式错误的 K 线比例扣分
        total_bars = len(bars)
        if total_bars == 0:
            return 0.0, issues

        bad_ratio = min(1.0, bad_bars / total_bars)
        # 每有 1% 的坏 bar 扣 2% 的分（最高扣 100%）
        score = max_score * max(0.0, 1 - bad_ratio * 2.0)
        return max(0.0, round(score, 2)), issues

    # ---- 第三层：逻辑校验 ----

    def _check_logic(self, bars: List[_KLineBar]) -> Tuple[float, List[QualityIssue]]:
        """逻辑校验。

        - high ≥ max(open, close)
        - low ≤ min(open, close)
        - 涨跌幅在合理范围内
        - 成交量为 0 时价格应该不变

        Returns:
            (得分, 问题列表)
        """
        issues: List[QualityIssue] = []
        max_score = SCORE_WEIGHTS["logic"]
        logic_errors = 0
        max_report = 10

        for i, bar in enumerate(bars):
            if len(issues) >= max_report:
                break

            # 跳过格式错误的 bar
            if bar.high <= 0 or bar.low <= 0 or bar.open <= 0 or bar.close <= 0:
                continue

            # high ≥ max(open, close)
            if bar.high < max(bar.open, bar.close):
                logic_errors += 1
                if len(issues) < max_report:
                    issues.append(QualityIssue(
                        level="error",
                        category="logic",
                        message=(
                            f"第 {i} 根 K 线 high < max(open, close): "
                            f"high={bar.high}, open={bar.open}, close={bar.close}"
                        ),
                        fix_suggestion="最高价不应小于开盘价和收盘价的较大者",
                    ))

            # low ≤ min(open, close)
            if bar.low > min(bar.open, bar.close):
                logic_errors += 1
                if len(issues) < max_report:
                    issues.append(QualityIssue(
                        level="error",
                        category="logic",
                        message=(
                            f"第 {i} 根 K 线 low > min(open, close): "
                            f"low={bar.low}, open={bar.open}, close={bar.close}"
                        ),
                        fix_suggestion="最低价不应大于开盘价和收盘价的较小者",
                    ))

            # 成交量为 0 时价格应该不变
            if bar.volume == 0 and bar.open != bar.close:
                logic_errors += 1
                if len(issues) < max_report:
                    issues.append(QualityIssue(
                        level="warning",
                        category="logic",
                        message=(
                            f"第 {i} 根 K 线成交量为 0 但价格有变化: "
                            f"open={bar.open}, close={bar.close}"
                        ),
                        fix_suggestion="零成交时开盘价应等于收盘价，请检查数据",
                    ))

        # 涨跌幅校验（需要前一根 K 线）
        limit_violations = 0
        price_limit = self._price_limit
        if price_limit > 0 and len(bars) >= 2:
            for i in range(1, len(bars)):
                if len(issues) >= max_report:
                    break
                prev_close = bars[i - 1].close
                curr_close = bars[i].close
                if prev_close <= 0 or curr_close <= 0:
                    continue
                change_pct = (curr_close - prev_close) / prev_close
                if abs(change_pct) > price_limit + 0.001:  # 加 0.1% 容差
                    limit_violations += 1
                    if limit_violations <= 3:
                        issues.append(QualityIssue(
                            level="warning",
                            category="logic",
                            message=(
                                f"第 {i} 根 K 线涨跌幅 {change_pct*100:.2f}% "
                                f"超过限制 ±{price_limit*100:.0f}%"
                            ),
                            fix_suggestion=(
                                "请确认是否为除权除息日或特殊情况，"
                                "否则可能数据有误"
                            ),
                        ))

        total_bars = len(bars)
        if total_bars == 0:
            return 0.0, issues

        # 评分
        error_ratio = min(1.0, logic_errors / total_bars)
        limit_ratio = min(1.0, limit_violations / max(1, total_bars - 1))
        score = max_score * (1 - error_ratio * 0.7 - limit_ratio * 0.3)
        return max(0.0, round(score, 2)), issues

    # ---- 第四层：时序校验 ----

    def _check_timing(self, bars: List[_KLineBar]) -> Tuple[float, List[QualityIssue]]:
        """时序校验。

        - 时间严格升序
        - 没有重复时间点
        - 间隔均匀（日线间隔 1 天，分钟线间隔对应分钟数）

        Returns:
            (得分, 问题列表)
        """
        issues: List[QualityIssue] = []
        max_score = SCORE_WEIGHTS["timing"]

        if len(bars) < 2:
            return max_score, issues

        # 解析所有时间戳
        timestamps: List[datetime] = []
        parse_errors = 0
        for bar in bars:
            dt = _parse_time_key(bar.time_key)
            if dt is not None:
                timestamps.append(dt)
            else:
                parse_errors += 1

        if parse_errors > 0:
            issues.append(QualityIssue(
                level="warning",
                category="timing",
                message=f"有 {parse_errors} 根 K 线的 time_key 无法解析",
                fix_suggestion="请确保所有 time_key 格式正确",
            ))

        if len(timestamps) < 2:
            return max_score * 0.5, issues

        # 检查重复时间点
        unique_count = len(set(timestamps))
        duplicate_count = len(timestamps) - unique_count
        if duplicate_count > 0:
            issues.append(QualityIssue(
                level="error",
                category="timing",
                message=f"存在 {duplicate_count} 个重复的时间点",
                fix_suggestion="请检查数据中是否有重复 K 线，应去重后使用",
            ))

        # 检查是否严格升序
        is_ascending = all(
            timestamps[i] < timestamps[i + 1]
            for i in range(len(timestamps) - 1)
        )
        if not is_ascending:
            issues.append(QualityIssue(
                level="error",
                category="timing",
                message="K 线时间顺序非严格升序",
                fix_suggestion="请按时间升序排列 K 线数据",
            ))

        # 间隔均匀性校验（仅对规则间隔的周期）
        interval = _get_bar_interval_seconds(self.period)
        uneven_count = 0
        if interval and interval > 0 and is_ascending:
            tolerance = interval * 0.1  # 10% 容差
            for i in range(1, len(timestamps)):
                gap = (timestamps[i] - timestamps[i - 1]).total_seconds()
                # 跳过隔夜/隔周等大间隔（仅检查同日内的分钟线间隔）
                if _is_minute_period(self.period):
                    # 分钟线：只检查间隔小于 2 倍预期的（大于的可能是午间休市）
                    if gap < interval * 2 and abs(gap - interval) > tolerance:
                        uneven_count += 1
                else:
                    # 日线：检查是否为 1 天间隔（允许周末/假日跳空）
                    if gap == 0:
                        uneven_count += 1

            if uneven_count > 0:
                issues.append(QualityIssue(
                    level="warning",
                    category="timing",
                    message=f"有 {uneven_count} 个间隔不均匀",
                    fix_suggestion="请检查 K 线数据的时间间隔是否正确",
                ))

        # 评分
        total_pairs = len(timestamps) - 1
        if total_pairs <= 0:
            return max_score, issues

        # 严重问题：非升序或重复
        if not is_ascending or duplicate_count > 0:
            score = max_score * 0.4
        elif uneven_count > 0:
            uneven_ratio = uneven_count / total_pairs
            score = max_score * (1 - uneven_ratio * 0.5)
        else:
            score = max_score

        # parse_errors 也扣分
        if parse_errors > 0:
            score *= (1 - min(0.5, parse_errors / len(bars)))

        return max(0.0, round(score, 2)), issues

    # ---- 第五层：异常值检测 ----

    def _check_outliers(self, bars: List[_KLineBar]) -> Tuple[float, List[QualityIssue]]:
        """异常值检测。

        - 3-sigma 检测（价格、成交量，需 ≥ 3 根）
        - 相邻涨跌幅超阈值（需 ≥ 2 根）
        - 成交量异常放大（> 20 日均量的 10 倍，需 ≥ 25 根）

        Returns:
            (得分, 问题列表)
        """
        issues: List[QualityIssue] = []
        max_score = SCORE_WEIGHTS["outlier"]

        if len(bars) < 2:
            return max_score, issues

        outlier_count = 0
        max_report = 10

        # 收盘价 3-sigma 检测
        closes = [bar.close for bar in bars if bar.close > 0]
        if len(closes) >= 3:
            close_std = _compute_std(closes)
            close_mean = sum(closes) / len(closes)
            if close_std > 0:
                for i, bar in enumerate(bars):
                    if bar.close <= 0:
                        continue
                    z_score = abs(bar.close - close_mean) / close_std
                    if z_score > OUTLIER_SIGMA:
                        outlier_count += 1
                        if len(issues) < max_report:
                            issues.append(QualityIssue(
                                level="warning",
                                category="outlier",
                                message=(
                                    f"第 {i} 根 K 线收盘价 {bar.close} 为 3-sigma 异常值 "
                                    f"(z={z_score:.2f}, mean={close_mean:.2f}, std={close_std:.2f})"
                                ),
                                fix_suggestion="请确认是否为除权除息或重大事件导致的正常价格变动",
                            ))

        # 成交量 3-sigma 检测
        volumes = [bar.volume for bar in bars if bar.volume > 0]
        if len(volumes) >= 3:
            vol_std = _compute_std(volumes)
            vol_mean = sum(volumes) / len(volumes)
            if vol_std > 0:
                for i, bar in enumerate(bars):
                    if bar.volume <= 0:
                        continue
                    z_score = abs(bar.volume - vol_mean) / vol_std
                    if z_score > OUTLIER_SIGMA:
                        outlier_count += 1
                        if len(issues) < max_report:
                            issues.append(QualityIssue(
                                level="warning",
                                category="outlier",
                                message=(
                                    f"第 {i} 根 K 线成交量 {bar.volume:.0f} 为 3-sigma 异常值 "
                                    f"(z={z_score:.2f})"
                                ),
                                fix_suggestion="请确认是否为放量上涨/下跌等正常市场行为",
                            ))

        # 相邻涨跌幅超阈值检测
        large_change_count = 0
        for i in range(1, len(bars)):
            prev_close = bars[i - 1].close
            curr_close = bars[i].close
            if prev_close <= 0 or curr_close <= 0:
                continue
            change_pct = abs((curr_close - prev_close) / prev_close)
            if change_pct > ADJACENT_CHANGE_THRESHOLD:
                large_change_count += 1
                if len(issues) < max_report:
                    issues.append(QualityIssue(
                        level="warning",
                        category="outlier",
                        message=(
                            f"第 {i} 根 K 线相邻涨跌幅 {change_pct*100:.2f}% "
                            f"超过阈值 {ADJACENT_CHANGE_THRESHOLD*100:.0f}%"
                        ),
                        fix_suggestion="请确认是否为除权除息日或重大事件导致",
                    ))

        # 成交量异常放大检测（20 日均量的 10 倍）
        volume_spike_count = 0
        window = min(20, len(bars))
        if window >= 5:
            for i in range(window, len(bars)):
                recent_vols = [bars[j].volume for j in range(i - window, i) if bars[j].volume > 0]
                if not recent_vols:
                    continue
                avg_vol = sum(recent_vols) / len(recent_vols)
                if avg_vol > 0 and bars[i].volume > avg_vol * VOLUME_SPIKE_THRESHOLD:
                    volume_spike_count += 1
                    if len(issues) < max_report:
                        issues.append(QualityIssue(
                            level="warning",
                            category="outlier",
                            message=(
                                f"第 {i} 根 K 线成交量异常放大: "
                                f"{bars[i].volume:.0f} / {avg_vol:.0f} = "
                                f"{bars[i].volume/avg_vol:.1f}x"
                            ),
                            fix_suggestion="请确认是否为放量行情等正常市场行为",
                        ))

        # 评分
        total_bars = len(bars)
        if total_bars == 0:
            return 0.0, issues

        outlier_ratio = min(1.0, outlier_count / total_bars)
        large_change_ratio = min(1.0, large_change_count / max(1, total_bars - 1))
        spike_ratio = min(1.0, volume_spike_count / max(1, total_bars - window))

        # 异常值比例不超过 5% 视为正常
        if outlier_ratio <= 0.05 and large_change_ratio <= 0.02 and spike_ratio <= 0.05:
            score = max_score
        else:
            penalty = (
                max(0, outlier_ratio - 0.02) * 2
                + max(0, large_change_ratio - 0.01) * 2
                + max(0, spike_ratio - 0.02) * 1.5
            )
            score = max_score * max(0.2, 1 - penalty)

        return max(0.0, round(score, 2)), issues

    # ---- 工具方法 ----

    def _compute_hash(self, bars: List[_KLineBar]) -> str:
        """计算 K 线数据的哈希值，用于版本比对。"""
        if not bars:
            return ""
        # 用首尾时间 + 数量 + 最后一根收盘价做快速哈希
        content = f"{bars[0].time_key}|{bars[-1].time_key}|{len(bars)}|{bars[-1].close}"
        return hashlib.md5(content.encode()).hexdigest()
