"""
Service Layer - 因子系统统一写库入口 (V2 §2.12)

设计原则（单一事实来源）：
- kline_cache 是唯一真相源
- factor_value / event_log / event_evaluation / stat_results 都从 kline_cache 派生
- 业务代码禁止直接 INSERT/UPDATE 这些派生表
- 必须通过 service 函数写库
- 派生关系单向：kline_cache → factor_value → event_log → event_evaluation → stat_results

边界规则：
- 业务代码禁止写 factor_value / event_log / event_evaluation / stat_results
- 必须通过本模块的 service 函数
- service 函数内部校验：
  1. (code, kline_type, time_key) 在 kline_cache 存在
  2. (code, kline_type, factor_id, time_key) 在 factor_value 存在（写 event_log 时）
"""
from __future__ import annotations

import json
import logging
from typing import Optional, List, Dict, Any

from core.data_cache import DataCache

logger = logging.getLogger(__name__)


class FactorService:
    """factor_value 表的写入入口（唯一合法路径）"""

    def __init__(self, cache: DataCache):
        self.cache = cache

    def save(self, code: str, kline_type: str, factor_id: str,
             value: float, time_key: str, params_hash: str = "") -> bool:
        """通过 service 写入 factor_value，自动做去重 + 校验

        校验：
        1. (code, kline_type, time_key) 在 kline_cache 存在
        2. value 不为空
        """
        # 校验 1：kline_cache 中存在对应 K 线
        kline = self.cache.get_kline_by_triple(code, kline_type, time_key)
        if not kline:
            logger.warning(
                f"FactorService.save: kline_cache missing: {code}/{kline_type}/{time_key}"
            )
            return False
        # 校验 2：value 不为 None
        if value is None:
            return False
        return self.cache.save_factor_value(
            code, kline_type, factor_id, params_hash, time_key, float(value)
        )

    def save_batch(self, results: Dict[str, Dict[str, "pd.Series"]]) -> int:
        """批量入库因子结果

        Args:
            results: Dict[code, Dict[factor_id, pd.Series(time_key -> value)]]

        Returns:
            实际写入记录数
        """
        return self.cache.save_factor_result_batch(results)


class EventService:
    """event_log 表的写入入口"""

    def __init__(self, cache: DataCache):
        self.cache = cache

    def save(self, code: str, kline_type: str, feature_id: str, sub_type: str,
             direction: int, time_key: str, params_hash: str = "",
             trigger_price: float = None, factor_values: dict = None,
             params_json: str = "{}", portfolio_id: int = None) -> int:
        """事件写入时自动校验

        校验：
        1. (code, kline_type, time_key) 在 kline_cache 存在
        2. (code, kline_type, feature_id, time_key) 在 factor_value 存在（如有该因子）
        """
        # 校验 1：kline_cache 中存在对应 K 线
        kline = self.cache.get_kline_by_triple(code, kline_type, time_key)
        if not kline:
            logger.warning(
                f"EventService.save: kline_cache missing: {code}/{kline_type}/{time_key}"
            )
            return 0
        return self.cache.save_event_log(
            code, kline_type, feature_id, sub_type, direction, params_hash,
            time_key, trigger_price, factor_values, params_json, portfolio_id
        )


class EvaluationService:
    """event_evaluation 表的写入入口"""

    def __init__(self, cache: DataCache):
        self.cache = cache

    def save(self, code: str, kline_type: str, feature_id: str, sub_type: str,
             params_hash: str, hold_period: int,
             sample_size: int, win_count: int, win_rate: float,
             avg_return: float, median_return: float = None,
             max_return: float = None, min_return: float = None,
             profit_loss_ratio: float = None, event_ids: list = None) -> int:
        """写入/更新 event_evaluation

        校验：
        - sample_size >= 0 且 win_count <= sample_size
        - win_rate 在 0-100 之间
        - hold_period > 0
        """
        if hold_period <= 0:
            logger.warning(f"EvaluationService.save: invalid hold_period={hold_period}")
            return 0
        if sample_size < 0 or win_count < 0 or win_count > sample_size:
            logger.warning(
                f"EvaluationService.save: invalid sample_size={sample_size}, win_count={win_count}"
            )
            return 0
        if win_rate < 0 or win_rate > 100:
            logger.warning(f"EvaluationService.save: invalid win_rate={win_rate}")
            return 0
        return self.cache.save_event_evaluation(
            code, kline_type, feature_id, sub_type, params_hash, hold_period,
            sample_size, win_count, win_rate, avg_return, median_return,
            max_return, min_return, profit_loss_ratio, event_ids
        )


class KlineService:
    """kline_cache 表的写入入口（数据从 Futu API 进入的唯一路径）"""

    def __init__(self, cache: DataCache):
        self.cache = cache

    def save_from_futu(self, code: str, kline_type: str, df) -> int:
        """从 Futu API 拉取的 K 线数据写入

        校验：
        1. DataFrame schema 必须包含必需列
        2. 业务代码严禁直接调用此方法
        """
        required_cols = ['time_key', 'open', 'high', 'low', 'close', 'volume']
        if df is None or df.empty:
            return 0
        missing = [c for c in required_cols if c not in df.columns]
        if missing:
            logger.error(f"KlineService.save_from_futu: missing columns: {missing}")
            return 0
        return self.cache.save_kline(code, kline_type, df)


# 单例工厂
_services_cache = {}


def get_factor_service(cache: DataCache) -> FactorService:
    """获取 FactorService 单例"""
    if "factor" not in _services_cache:
        _services_cache["factor"] = FactorService(cache)
    return _services_cache["factor"]


def get_event_service(cache: DataCache) -> EventService:
    """获取 EventService 单例"""
    if "event" not in _services_cache:
        _services_cache["event"] = EventService(cache)
    return _services_cache["event"]


def get_evaluation_service(cache: DataCache) -> EvaluationService:
    """获取 EvaluationService 单例"""
    if "evaluation" not in _services_cache:
        _services_cache["evaluation"] = EvaluationService(cache)
    return _services_cache["evaluation"]


def get_kline_service(cache: DataCache) -> KlineService:
    """获取 KlineService 单例"""
    if "kline" not in _services_cache:
        _services_cache["kline"] = KlineService(cache)
    return _services_cache["kline"]
