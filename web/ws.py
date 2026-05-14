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

logger = logging.getLogger(__name__)

# WebSocket 连接管理 - 使用锁保护并发访问
_ws_clients = set()
_ws_lock = threading.Lock()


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

    payload = json.dumps(message, ensure_ascii=False)
    for ws in clients:
        try:
            ws.send(payload)
        except Exception:
            dead.add(ws)

    if dead:
        with _ws_lock:
            _ws_clients.difference_update(dead)
        logger.debug(f"Cleaned {len(dead)} dead WebSocket connections")


def broadcast_progress(task_id: str, progress: int, status: str, detail: str = ""):
    """推送任务进度"""
    broadcast({
        "type": "progress",
        "task_id": task_id,
        "progress": progress,
        "status": status,
        "detail": detail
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
