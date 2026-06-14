"""
事件评测引擎

职责：对一组事件，统计它们触发后持有 N 期的胜率与收益。

数据流：
- 输入：事件列表 (DataFrame: time_key, sub_type, direction, ...)
- 输入：K线 DataFrame（含 close, time_key）
- 输出：每个 (sub_type, hold_period) 的胜率/收益统计

关键规则（来自 [因子系统-实操规则手册.md] §4）：
- 持有期：日线 5/10/20/60
- 胜率：持有后 close > 触发 close → 胜
- 样本数 < 5 → 不显示胜率
- 涨跌停过滤：买入信号触发日涨停 → 排除
- 前复权 close（已在 kline_cache 中处理）
"""
from __future__ import annotations

import json
import logging
from typing import List, Dict, Optional, Tuple
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


# ============================================================
# 持有期配置（按 K线类型）
# ============================================================

HOLD_PERIODS = {
    "K_DAY":   [5, 10, 20, 60],
    "K_WEEK":  [4, 8, 12, 24],
    "K_MON":   [3, 6, 12],
    "K_60M":   [8, 24, 48, 96],
    "K_30M":   [16, 48, 96, 192],
    "K_5M":    [60, 240, 480],
    "K_1M":    [240, 600, 1200],
}

# 当前实现范围（按架构边界 §9.2）
SUPPORTED_KLINE_TYPES = ["K_DAY", "K_WEEK", "K_MON", "K_60M"]

MIN_SAMPLE_SIZE = 5  # 样本下限：少于 5 不显示胜率


# ============================================================
# 评测核心
# ============================================================

def _get_future_close(idx: int, kline_df: pd.DataFrame, hold_period: int) -> Optional[float]:
    """获取未来 N 根 K线的 close。返回 None 表示数据不足。"""
    target_idx = idx + hold_period
    if target_idx >= len(kline_df):
        return None
    return float(kline_df.iloc[target_idx]["close"])


def _build_time_index(kline_df: pd.DataFrame) -> Dict[str, int]:
    """time_key -> 行索引"""
    return {str(t): i for i, t in enumerate(kline_df["time_key"].astype(str).tolist())}


def evaluate_events(
    events_df: pd.DataFrame,
    kline_df: pd.DataFrame,
    hold_periods: Optional[List[int]] = None,
    kline_type: str = "K_DAY",
    exclude_limit_up_on_buy: bool = True,
    exclude_limit_down_on_sell: bool = True,
) -> Dict[Tuple[str, str, str, int], Dict]:
    """评测一组事件

    Args:
        events_df: 事件 DataFrame（含 time_key, sub_type, direction, ...）
        kline_df: K线 DataFrame（含 time_key, close）
        hold_periods: 持有期列表（None = 用默认）
        kline_type: K线类型
        exclude_limit_up_on_buy: 看多信号触发日涨停 → 排除
        exclude_limit_down_on_sell: 看空信号触发日跌停 → 排除

    Returns:
        {(sub_type, params_hash, feature_id, hold_period): {stats...}}
    """
    if events_df.empty or kline_df.empty:
        return {}

    if hold_periods is None:
        hold_periods = HOLD_PERIODS.get(kline_type, [5, 10, 20, 60])

    kline_df = kline_df.copy().reset_index(drop=True)
    time_idx = _build_time_index(kline_df)

    # 按 (sub_type, params_hash, feature_id) 分组
    if "params_hash" not in events_df.columns:
        events_df = events_df.copy()
        events_df["params_hash"] = ""
    if "feature_id" not in events_df.columns:
        events_df = events_df.copy()
        events_df["feature_id"] = ""

    results = {}
    for (sub_type, params_hash, feature_id), group in events_df.groupby(
        ["sub_type", "params_hash", "feature_id"], dropna=False
    ):
        # 收集该事件组的所有样本
        samples = []
        for _, ev in group.iterrows():
            t = str(ev.get("time_key", ""))
            if t not in time_idx:
                continue
            idx = time_idx[t]
            direction = int(ev.get("direction", 0))

            # 涨跌停过滤
            row = kline_df.iloc[idx]
            change_rate = float(row.get("change_rate", 0) or 0)
            if exclude_limit_up_on_buy and direction > 0 and change_rate >= 9.5:
                continue
            if exclude_limit_down_on_sell and direction < 0 and change_rate <= -9.5:
                continue

            samples.append({
                "trigger_idx": idx,
                "trigger_close": float(row["close"]),
                "direction": direction,
                "time_key": t,
            })

        if not samples:
            continue

        for hold in hold_periods:
            returns = []
            for s in samples:
                future_close = _get_future_close(s["trigger_idx"], kline_df, hold)
                if future_close is None:
                    continue
                ret = (future_close - s["trigger_close"]) / s["trigger_close"] * 100
                returns.append(ret)

            if not returns:
                continue

            arr = np.array(returns)
            wins = (arr > 0).sum()
            positives = arr[arr > 0]
            negatives = arr[arr < 0]
            win_rate = float(wins / len(arr) * 100) if len(arr) > 0 else 0.0
            avg_return = float(np.mean(arr))
            median_return = float(np.median(arr))
            max_return = float(np.max(arr))
            min_return = float(np.min(arr))
            profit_loss_ratio = (
                float(np.mean(positives) / abs(np.mean(negatives)))
                if len(positives) > 0 and len(negatives) > 0
                else 0.0
            )

            results[(sub_type, params_hash, feature_id, hold)] = {
                "feature_id": feature_id,
                "sub_type": sub_type,
                "params_hash": params_hash,
                "hold_period": hold,
                "sample_size": len(arr),
                "win_count": int(wins),
                "win_rate": round(win_rate, 2),
                "avg_return": round(avg_return, 4),
                "median_return": round(median_return, 4),
                "max_return": round(max_return, 4),
                "min_return": round(min_return, 4),
                "profit_loss_ratio": round(profit_loss_ratio, 4),
                "sample_insufficient": len(arr) < MIN_SAMPLE_SIZE,
            }

    return results


# ============================================================
# 评测结果 → DB 存储格式
# ============================================================

def to_db_records(
    evaluation_results: Dict[Tuple[str, str, str, int], Dict],
    code: str,
    kline_type: str,
) -> List[Dict]:
    """将评测结果转换为 DB 插入格式"""
    records = []
    for key, stats in evaluation_results.items():
        records.append({
            "code": code,
            "kline_type": kline_type,
            "feature_id": stats["feature_id"],
            "sub_type": stats["sub_type"],
            "params_hash": stats["params_hash"],
            "hold_period": stats["hold_period"],
            "sample_size": stats["sample_size"],
            "win_count": stats["win_count"],
            "win_rate": stats["win_rate"],
            "avg_return": stats["avg_return"],
            "median_return": stats["median_return"],
            "max_return": stats["max_return"],
            "min_return": stats["min_return"],
            "profit_loss_ratio": stats["profit_loss_ratio"],
        })
    return records


# ============================================================
# 评测结果 → 前端展示格式
# ============================================================

def to_api_response(
    evaluation_results: Dict[Tuple[str, str, str, int], Dict],
    code: str,
    feature_id: str,
) -> Dict:
    """转换为前端友好的 API 响应"""
    evaluations_by_subtype = {}
    for key, stats in evaluation_results.items():
        sub_type = stats["sub_type"]
        if sub_type not in evaluations_by_subtype:
            evaluations_by_subtype[sub_type] = {
                "feature_id": stats["feature_id"],
                "sub_type": sub_type,
                "params_hash": stats["params_hash"],
                "evaluations": {},
            }
        hold = stats["hold_period"]
        evaluations_by_subtype[sub_type]["evaluations"][str(hold)] = {
            "sample_size": stats["sample_size"],
            "win_count": stats["win_count"],
            "win_rate": stats["win_rate"],
            "avg_return": stats["avg_return"],
            "median_return": stats["median_return"],
            "max_return": stats["max_return"],
            "min_return": stats["min_return"],
            "profit_loss_ratio": stats["profit_loss_ratio"],
            "sample_insufficient": stats["sample_insufficient"],
        }
    return {
        "code": code,
        "feature_id": feature_id,
        "subtype_count": len(evaluations_by_subtype),
        "subtypes": list(evaluations_by_subtype.values()),
    }
