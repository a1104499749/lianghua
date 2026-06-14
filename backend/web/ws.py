"""
WebSocket 实时推送模块
- 分析进度推送
- 异常事件实时告警
- 回测状态更新
"""
from flask_sock import Sock
import json
import logging
import threading
import numpy as np

logger = logging.getLogger(__name__)

# WebSocket 连接管理 - 使用锁保护并发访问
_ws_clients = set()
_ws_lock = threading.Lock()


def _to_json_safe(obj):
    """转换 numpy 类型为 Python 原生类型"""
    if isinstance(obj, dict):
        return {k: _to_json_safe(v) for k, v in obj.items()}
    elif isinstance(obj, (list, tuple)):
        return [_to_json_safe(i) for i in obj]
    elif isinstance(obj, (np.bool_,)):
        return bool(obj)
    elif isinstance(obj, (np.integer,)):
        return int(obj)
    elif isinstance(obj, (np.floating,)):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    return obj


def init_websocket(app):
    """初始化 WebSocket"""
    sock = Sock(app)

    @sock.route('/ws')
    def ws_handler(ws):
        """WebSocket 连接处理"""
        with _ws_lock:
            _ws_clients.add(ws)
        logger.info(f"WebSocket client connected. Total: {len(_ws_clients)}")
        try:
            while True:
                # 保持连接，接收客户端心跳
                data = ws.receive(timeout=30)
                if data:
                    try:
                        msg = json.loads(data)
                        if msg.get('type') == 'ping':
                            ws.send(json.dumps({"type": "pong"}))
                    except (json.JSONDecodeError, TypeError):
                        logger.debug(f"Invalid WebSocket message: {data}")
        except Exception as e:
            logger.debug(f"WebSocket client disconnected: {e}")
        finally:
            with _ws_lock:
                _ws_clients.discard(ws)
            logger.info(f"WebSocket client removed. Total: {len(_ws_clients)}")


def get_client_count():
    """获取当前连接数"""
    with _ws_lock:
        return len(_ws_clients)


def broadcast(message: dict):
    """向所有连接的客户端广播消息（线程安全）"""
    dead = set()
    # 拷贝一份避免长时间持锁
    with _ws_lock:
        clients = set(_ws_clients)

    # 先转换 numpy 类型，再序列化
    safe_message = _to_json_safe(message)
    payload = json.dumps(safe_message, ensure_ascii=False)
    for ws in clients:
        try:
            ws.send(payload)
        except Exception:
            dead.add(ws)

    if dead:
        with _ws_lock:
            _ws_clients.difference_update(dead)
        logger.debug(f"Cleaned {len(dead)} dead WebSocket connections")


def broadcast_progress(data):
    """推送任务进度（data 必须为 dict）"""
    if not isinstance(data, dict):
        logger.warning(f"broadcast_progress expected dict, got {type(data).__name__}: {data!r}")
        data = {"task_id": str(data), "progress": 0, "status": "unknown", "detail": ""}
    broadcast({
        "type": "progress",
        "task_id": data.get("task_id", ""),
        "progress": data.get("progress", 0),
        "current": data.get("current", 0),
        "total": data.get("total", 0),
        "status": data.get("status", ""),
        "detail": data.get("detail", "")
    })


def broadcast_anomaly(code: str, anomaly: dict):
    """推送异常事件"""
    broadcast({
        "type": "anomaly",
        "code": code,
        "data": anomaly
    })


def broadcast_backtest_result(code: str, result: dict):
    """推送回测结果"""
    broadcast({
        "type": "backtest_result",
        "code": code,
        "data": result
    })


def broadcast_alert(code: str, rule_name: str, rule_id: str,
                    trigger_data: dict, trigger_time: str = ""):
    """推送预警触发事件"""
    broadcast({
        "type": "alert",
        "code": code,
        "rule_name": rule_name,
        "rule_id": rule_id,
        "trigger_data": trigger_data,
        "trigger_time": trigger_time
    })


def broadcast_signal_alert(
    code: str,
    name: str,
    kline_type: str,
    feature_id: str,
    sub_type: str,
    direction: int,
    params: dict,
    time_key: str,
    price: float,
    factor_value: dict,
    evaluations: dict,
):
    """推送因子系统事件信号 (signal_alert 格式，对齐实操手册 §7.5)

    Args:
        code: 股票代码
        name: 股票名
        kline_type: K线类型
        feature_id: 事件ID (ma_cross / volume_spike ...)
        sub_type: 子类型 (golden_cross / spike_3x ...)
        direction: +1 / -1 / 0
        params: 参数
        time_key: 触发时间
        price: 触发时收盘价
        factor_value: 触发时各因子值快照
        evaluations: 各持有期的评测结果 { "5": {sample_size, win_rate, ...}, ... }
    """
    broadcast({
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
        }
    })


def broadcast_event_detected(
    code: str,
    name: str,
    kline_type: str,
    event_row: dict,
    evaluations: dict = None,
):
    """推送事件检测结果（事件行直接转）

    event_row 期望字段: time_key, feature_id, sub_type, direction,
    params_hash, trigger_price, factor_values
    """
    broadcast_signal_alert(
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
