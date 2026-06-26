"""业务级广播器实现（applications/realtime/broadcasters.py）

RFC-0001: 实现 6 个类型化广播器（包装 ws_hub.broadcast）

设计
=====
- 6 个类每个对应一个 Protocol
- 每个类的 ``__call__`` 方法负责组装 payload + 调用 ``ws_hub.broadcast``
- 命名与旧 ``presentation.ws.broadcast_*`` 函数**一一对应**
- presentation 层在 deps.py 中 ``new()`` 后注入到 application service

与 ``domains/alert/notifier.py`` 的协同
======================================
- ``domains/alert/notifier.py:AlertNotifier`` 接收 ``AlertBroadcaster`` Protocol
- presentation/deps.py: ``AlertNotifier(broadcaster=AlertBroadcasterImpl())``
- ``AlertBroadcasterImpl`` 就是本文件实现的类
- 这样 AlertNotifier → AlertBroadcasterImpl → ws_hub.broadcast 形成完整链路
  且每一层都不知道 presentation 的存在
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from infrastructure.realtime import ws_hub
from shared.domain.broadcasting import (
    AlertBroadcaster,
    AnomalyBroadcaster,
    BacktestResultBroadcaster,
    EventDetectedBroadcaster,
    ProgressBroadcaster,
    RealtimeQuoteBroadcaster,
    SignalAlertBroadcaster,
)


# ========== 因子计算进度 ==========

class ProgressBroadcasterImpl:
    """因子计算 / K线拉取进度广播器实现（包装 ws_hub.broadcast）

    v3.8 修复：转发 data['type'] 字段作为 WS 事件 type，而非硬编码 'progress'。
    这样调用方可以指定事件类型（如 'factor_calc_progress' / 'kline_fetch_progress'）。
    向后兼容：data 中无 type 字段时默认 'progress'。
    """

    def __call__(self, data: Dict[str, Any]) -> None:
        if not isinstance(data, dict):
            import logging
            logging.getLogger(__name__).warning(
                f"ProgressBroadcasterImpl expected dict, got {type(data).__name__}: {data!r}"
            )
            data = {"task_id": str(data), "progress": 0, "status": "unknown", "detail": ""}
        ws_hub.broadcast({
            "type": data.get("type", "progress"),
            "task_id": data.get("task_id", ""),
            "progress": data.get("progress", 0),
            "current": data.get("current", 0),
            "total": data.get("total", 0),
            "status": data.get("status", ""),
            "detail": data.get("detail", ""),
        })


# ========== 异常事件 ==========

class AnomalyBroadcasterImpl:
    """异常事件广播器实现"""

    def __call__(self, code: str, anomaly: Dict[str, Any]) -> None:
        ws_hub.broadcast({
            "type": "anomaly",
            "code": code,
            "data": anomaly,
        })


# ========== 回测结果 ==========

class BacktestResultBroadcasterImpl:
    """回测结果广播器实现"""

    def __call__(self, code: str, result: Dict[str, Any]) -> None:
        ws_hub.broadcast({
            "type": "backtest_result",
            "code": code,
            "data": result,
        })


# ========== 预警触发 ==========

class AlertBroadcasterImpl:
    """预警触发广播器实现

    与 ``domains.alert.notifier.AlertNotifier`` 配对使用。
    """

    def __call__(
        self,
        code: str,
        rule_name: str,
        rule_id: str,
        trigger_data: Dict[str, Any],
        trigger_time: str = "",
    ) -> None:
        ws_hub.broadcast({
            "type": "alert",
            "code": code,
            "rule_name": rule_name,
            "rule_id": rule_id,
            "trigger_data": trigger_data,
            "trigger_time": trigger_time,
        })


# ========== 因子系统信号 ==========

class SignalAlertBroadcasterImpl:
    """因子系统信号广播器实现（对齐实操手册 §7.5 的 signal_alert 格式）"""

    def __call__(
        self,
        code: str,
        name: str,
        kline_type: str,
        feature_id: str,
        sub_type: str,
        direction: int,
        params: Dict[str, Any],
        time_key: str,
        price: float,
        factor_value: Dict[str, Any],
        evaluations: Dict[str, Any],
    ) -> None:
        ws_hub.broadcast({
            "type": "signal_alert",
            "data": {
                "code": code,
                "name": name,
                "kline_type": kline_type,
                "feature_id": feature_id,
                "sub_type": sub_type,
                "direction": direction,
                "params": params or {},
                "time_key": time_key,
                "price": price,
                "factor_value": factor_value or {},
                "evaluations": evaluations or {},
            },
        })


# ========== 事件检测 ==========

class EventDetectedBroadcasterImpl:
    """事件检测广播器实现（内部转调 SignalAlertBroadcasterImpl）"""

    def __init__(self, signal_impl: Optional[SignalAlertBroadcasterImpl] = None) -> None:
        # 默认自建一个 SignalAlertBroadcasterImpl（避免循环依赖）
        self._signal_impl = signal_impl or SignalAlertBroadcasterImpl()

    def __call__(
        self,
        code: str,
        name: str,
        kline_type: str,
        event_row: Dict[str, Any],
        evaluations: Optional[Dict[str, Any]] = None,
    ) -> None:
        self._signal_impl(
            code=code,
            name=name,
            kline_type=kline_type,
            feature_id=event_row.get("feature_id", ""),
            sub_type=event_row.get("sub_type", ""),
            direction=int(event_row.get("direction", 0) or 0),
            params={},
            time_key=str(event_row.get("time_key", "")),
            price=float(event_row.get("trigger_price", 0) or 0),
            factor_value=event_row.get("factor_values", {}) or {},
            evaluations=evaluations or {},
        )


# ========== 实时行情 ==========

class RealtimeQuoteBroadcasterImpl:
    """实时行情广播器实现(v2.1 方式 C)

    v2.2.1 扩展：随 QUOTE 推送一起广播日内 OHLC，让前端直接用 series.update
    刷新最后一根 K 线，无需再从其他接口拉取日内 high/low。

    v2.8 审计修复 P2-1：新增 broadcast_order_book 方法，激活 sink.py 中的盘口广播。
    """

    def __call__(
        self,
        code: str,
        price: float,
        volume: int,
        turnover: float,
        timestamp_ms: int,
        open_price: float = 0.0,
        high_price: float = 0.0,
        low_price: float = 0.0,
        prev_close: float = 0.0,
    ) -> None:
        ws_hub.broadcast({
            "type": "realtime_quote",
            "data": {
                "code": code,
                "price": price,
                "volume": volume,
                "turnover": turnover,
                "timestamp_ms": timestamp_ms,
                "open_price": open_price,
                "high_price": high_price,
                "low_price": low_price,
                "prev_close": prev_close,
            },
        })

    def broadcast_order_book(self, order_book: Any) -> None:
        """广播五档盘口数据

        Args:
            order_book: RealtimeOrderBook 实体，需有 code/timestamp_ms/bid/ask 属性
        """
        ws_hub.broadcast({
            "type": "realtime_orderbook",
            "data": {
                "code": order_book.code,
                "timestamp_ms": order_book.timestamp_ms,
                "bid": order_book.bid,
                "ask": order_book.ask,
            },
        })


# ========== Protocol 静态检查自证（运行时 assertion） ==========

def _verify_protocols() -> None:
    """运行时检查：所有 Impl 都符合对应 Protocol（@runtime_checkable）"""
    assert isinstance(ProgressBroadcasterImpl(), ProgressBroadcaster)
    assert isinstance(AnomalyBroadcasterImpl(), AnomalyBroadcaster)
    assert isinstance(BacktestResultBroadcasterImpl(), BacktestResultBroadcaster)
    assert isinstance(AlertBroadcasterImpl(), AlertBroadcaster)
    assert isinstance(SignalAlertBroadcasterImpl(), SignalAlertBroadcaster)
    assert isinstance(EventDetectedBroadcasterImpl(), EventDetectedBroadcaster)
    assert isinstance(RealtimeQuoteBroadcasterImpl(), RealtimeQuoteBroadcaster)
