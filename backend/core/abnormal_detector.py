"""
Abnormal Detector - 异动类检测引擎 (V2 §5.3)

4 类异动事件：
1. abnormal_jump - 单 tick 价格变化 > X%
2. volume_surge - 单 tick 成交量 > 5 分钟均量的 N 倍
3. order_sweep - 单 tick 主动买入占比 > 80%
4. price_limit - 单 tick 触及涨跌停

数据流：
tick → virtual_bar.on_tick() → 异动事件列表
       ↓
       save_realtime_factor (P3 入口)
       ↓
       save_event_log (但不进 event_evaluation)
"""
from __future__ import annotations

import json
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime
import pandas as pd

from core.virtual_bar import VirtualBar

logger = logging.getLogger(__name__)


class AbnormalDetector:
    """异动类检测引擎

    使用方式：
    1. 为每只股票创建一个 AbnormalDetector 实例
    2. 通过 on_tick() 方法喂入 tick 数据
    3. 触发的异动事件会被写入 realtime_factor 表（盘中库）
    4. K 线收盘时调用 on_bar_close() 定稿
    """

    def __init__(self, code: str, kline_type: str, cache=None):
        self.code = code
        self.kline_type = kline_type
        self.cache = cache  # DataCache，可选
        self.virtual_bar = VirtualBar(code, kline_type)
        # 每个 (code, kline_type) 维护一个 sub_type -> last_event_time
        self._last_event_time: Dict[str, str] = {}

    def detect_abnormal(self, tick: Dict[str, Any]) -> List[Dict[str, Any]]:
        """处理 tick，返回异动事件列表（已写入盘中库）

        Args:
            tick: {
                "price": float,
                "volume": float,
                "timestamp": str,
                "active_buy_vol": float (可选)
            }

        Returns:
            触发的异动事件列表
        """
        events = self.virtual_bar.on_tick(tick)

        # 写入盘中库（如果 cache 可用）
        if self.cache and events:
            for event in events:
                self._save_to_realtime(event)

        return events

    def _save_to_realtime(self, event: Dict[str, Any]) -> None:
        """写入 realtime_factor 表（V2 P3 入口）"""
        try:
            raw_data_json = json.dumps(event.get("raw_data", {}), ensure_ascii=False, default=str)
            self.cache.save_realtime_factor(
                code=event["code"],
                kline_type=event["kline_type"],
                feature_id=event["sub_type"],
                value=event["value"],
                tick_time=event["tick_time"],
                raw_data=raw_data_json,
                ttl_seconds=30,  # 30s 过期
            )
        except Exception as e:
            logger.warning(f"save_realtime_factor error: {e}")

    def on_bar_close(self) -> Optional[Dict[str, Any]]:
        """K 线收盘时调用：定稿 current_bar

        Returns:
            定稿的 K 线 dict
        """
        return self.virtual_bar.on_bar_close()

    def get_current_state(self) -> Dict[str, Any]:
        """获取当前状态"""
        return self.virtual_bar.get_current_state()


# 模块级单例管理（每个 code + kline_type 一个 detector）
_detectors: Dict[tuple, AbnormalDetector] = {}


def get_abnormal_detector(code: str, kline_type: str, cache=None) -> AbnormalDetector:
    """获取 AbnormalDetector 单例"""
    key = (code, kline_type)
    if key not in _detectors:
        _detectors[key] = AbnormalDetector(code, kline_type, cache)
    return _detectors[key]


def clear_detectors() -> None:
    """清空所有 detector（用于测试）"""
    _detectors.clear()
