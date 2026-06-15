"""
Virtual Bar - 维护"未完成 K 线"的状态机 (V2 §5.2)

核心职责：
- 累积 tick 数据到 current_bar
- 检测 4 类异动事件
- 提供 K 线收盘时的定稿方法
- 异动类事件 cooldown 去重（实操手册 v1.1 §7.6 / 消费端规范 v1.1.1 §6.5）
"""
from __future__ import annotations

import logging
import time as _time
from typing import Optional, List, Dict, Any
from datetime import datetime
import pandas as pd

logger = logging.getLogger(__name__)


class VirtualBar:
    """维护"未完成 K 线"的状态机

    状态机：
    - 盘前（9:30 前）→ 当前 tick 累积成新 K 线
    - 盘中（9:30-15:00）→ 当前 K 线累积 ticks，每 3s 检测一次
    - 收盘（15:00 后）→ 当前 K 线定稿写入盘后库

    Cooldown（异动类去重）：
    - 同一 (sub_type, direction) 在 30s 内不重复触发
    - 实操手册 v1.1 §7.6 / 消费端 UI 规范 v1.1.1 §6.5
    - 解决 `virtual_bar.py:on_tick()` 异动事件无 cooldown 去重 的问题
    """

    # 异动类 cooldown 秒数（按秒数计）
    ABNORMAL_COOLDOWN_SECONDS = 30

    def __init__(self, code: str, kline_type: str):
        self.code = code
        self.kline_type = kline_type
        self.current_bar: Optional[Dict[str, Any]] = None  # 当前未完成 K 线
        self.last_close: Optional[float] = None  # 上一根 K 线收盘价
        self.volume_5min_ma: float = 0  # 5 分钟均量
        self.recent_volumes: List[float] = []  # 最近 5 分钟的 volume（每根 1 分钟线）
        self.tick_count: int = 0  # 当前 bar 累积的 tick 数
        self.last_tick_time: Optional[str] = None
        # 异动检测阈值（默认）
        self.jump_threshold_pct: float = 3.0  # 单 tick 价格变化 > 3%
        self.volume_surge_multiplier: float = 5.0  # 5 分钟均量倍数
        self.order_sweep_ratio: float = 0.8  # 主动买入占比 > 80%
        # 异动类 cooldown 状态：(sub_type, direction) -> last_trigger_monotonic_ts
        # 用 monotonic 时钟避免 wall clock 跳变影响
        self._last_abnormal_ts: Dict[tuple, float] = {}

    def _cooldown_blocked(self, sub_type: str, direction: int) -> bool:
        """判断当前异动事件是否在 cooldown 窗口内

        Returns:
            True  → 仍处于 cooldown，应丢弃
            False → 不在 cooldown，允许触发
        """
        key = (sub_type, direction)
        now = _time.monotonic()
        last = self._last_abnormal_ts.get(key)
        if last is None:
            return False
        return (now - last) < self.ABNORMAL_COOLDOWN_SECONDS

    def _mark_cooldown(self, sub_type: str, direction: int) -> None:
        """记录 cooldown 触发时间戳"""
        self._last_abnormal_ts[(sub_type, direction)] = _time.monotonic()

    def on_tick(self, tick: Dict[str, Any]) -> List[Dict[str, Any]]:
        """处理一个 tick，返回触发的异动事件列表

        Args:
            tick: {
                "price": float,         # 当前价
                "volume": float,        # 成交量（增量）
                "timestamp": str,       # 时间戳
                "active_buy_vol": float  # 主动买入量（可选）
            }

        Returns:
            触发的异动事件列表，每条事件格式：
            {
                "code": str,
                "kline_type": str,
                "sub_type": str,        # abnormal_jump / volume_surge / order_sweep / price_limit
                "value": float,
                "tick_time": str,
                "direction": int        # +1/-1/0
            }
        """
        events = []
        price = tick.get("price")
        volume = tick.get("volume", 0)
        timestamp = tick.get("timestamp") or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        active_buy_vol = tick.get("active_buy_vol", 0)

        if price is None or price <= 0:
            return events

        # 1. 累积到 current_bar
        if self.current_bar is None:
            self.current_bar = {
                "open": price,
                "high": price,
                "low": price,
                "close": price,
                "volume": volume,
                "tick_count": 1,
                "start_time": timestamp,
                "active_buy_vol": active_buy_vol,
            }
        else:
            bar = self.current_bar
            bar["high"] = max(bar["high"], price)
            bar["low"] = min(bar["low"], price)
            bar["close"] = price
            bar["volume"] += volume
            bar["tick_count"] += 1
            bar["active_buy_vol"] += active_buy_vol

        # 更新最近 5 分钟 volume
        self.recent_volumes.append(volume)
        if len(self.recent_volumes) > 5:
            self.recent_volumes.pop(0)
        if self.recent_volumes:
            self.volume_5min_ma = sum(self.recent_volumes) / len(self.recent_volumes)

        self.tick_count += 1
        self.last_tick_time = timestamp

        # 2. 检测 abnormal_jump
        if self.last_close is not None and self.last_close > 0:
            change_pct = abs((price - self.last_close) / self.last_close * 100)
            if change_pct >= self.jump_threshold_pct:
                direction = 1 if price > self.last_close else -1
                if not self._cooldown_blocked("abnormal_jump", direction):
                    self._mark_cooldown("abnormal_jump", direction)
                    events.append({
                        "code": self.code,
                        "kline_type": self.kline_type,
                        "sub_type": "abnormal_jump",
                        "value": change_pct,
                        "tick_time": timestamp,
                        "direction": direction,
                        "raw_data": {
                            "last_close": self.last_close,
                            "current_price": price,
                            "change_pct": change_pct,
                        }
                    })

        # 3. 检测 volume_surge
        if self.volume_5min_ma > 0 and volume > 0:
            ratio = volume / self.volume_5min_ma if self.volume_5min_ma > 0 else 0
            if ratio >= self.volume_surge_multiplier:
                if not self._cooldown_blocked("volume_surge", 0):
                    self._mark_cooldown("volume_surge", 0)
                    events.append({
                        "code": self.code,
                        "kline_type": self.kline_type,
                        "sub_type": "volume_surge",
                        "value": ratio,
                        "tick_time": timestamp,
                        "direction": 0,
                        "raw_data": {
                            "current_volume": volume,
                            "5min_avg_volume": self.volume_5min_ma,
                            "ratio": ratio,
                        }
                    })

        # 4. 检测 order_sweep
        if self.current_bar and self.current_bar["volume"] > 0:
            sweep_ratio = self.current_bar["active_buy_vol"] / self.current_bar["volume"]
            if sweep_ratio >= self.order_sweep_ratio:
                if not self._cooldown_blocked("order_sweep", 1):
                    self._mark_cooldown("order_sweep", 1)
                    events.append({
                        "code": self.code,
                        "kline_type": self.kline_type,
                        "sub_type": "order_sweep",
                        "value": sweep_ratio,
                        "tick_time": timestamp,
                        "direction": 1,
                        "raw_data": {
                            "active_buy_vol": self.current_bar["active_buy_vol"],
                            "total_volume": self.current_bar["volume"],
                            "ratio": sweep_ratio,
                        }
                    })

        # 5. 检测 price_limit（涨跌停 - 简化版：变化率 >= 9.5%）
        if self.last_close is not None and self.last_close > 0:
            change_pct = (price - self.last_close) / self.last_close * 100
            if change_pct >= 9.5:
                if not self._cooldown_blocked("price_limit", 1):
                    self._mark_cooldown("price_limit", 1)
                    events.append({
                        "code": self.code,
                        "kline_type": self.kline_type,
                        "sub_type": "price_limit",
                        "value": change_pct,
                        "tick_time": timestamp,
                        "direction": 1,
                        "raw_data": {
                            "last_close": self.last_close,
                            "current_price": price,
                            "change_pct": change_pct,
                            "limit_type": "limit_up",
                        }
                    })
            elif change_pct <= -9.5:
                if not self._cooldown_blocked("price_limit", -1):
                    self._mark_cooldown("price_limit", -1)
                    events.append({
                        "code": self.code,
                        "kline_type": self.kline_type,
                        "sub_type": "price_limit",
                        "value": change_pct,
                        "tick_time": timestamp,
                        "direction": -1,
                        "raw_data": {
                            "last_close": self.last_close,
                            "current_price": price,
                            "change_pct": change_pct,
                            "limit_type": "limit_down",
                        }
                    })

        return events

    def on_bar_close(self) -> Optional[Dict[str, Any]]:
        """K 线收盘时调用：定稿 current_bar，滚动 volume_5min_ma

        Returns:
            定稿的 K 线 dict
        """
        if self.current_bar is None:
            return None
        bar = dict(self.current_bar)
        # 更新 last_close 用于下一根 bar 的 jump 检测
        self.last_close = bar["close"]
        # 重置 current_bar
        self.current_bar = None
        # 重置 tick_count
        self.tick_count = 0
        return bar

    def get_current_state(self) -> Dict[str, Any]:
        """获取当前状态（用于调试/UI）"""
        return {
            "code": self.code,
            "kline_type": self.kline_type,
            "current_bar": self.current_bar,
            "last_close": self.last_close,
            "volume_5min_ma": self.volume_5min_ma,
            "tick_count": self.tick_count,
            "last_tick_time": self.last_tick_time,
        }

    def reset(self) -> None:
        """重置所有状态"""
        self.current_bar = None
        self.last_close = None
        self.volume_5min_ma = 0
        self.recent_volumes = []
        self.tick_count = 0
        self.last_tick_time = None
        self._last_abnormal_ts.clear()
