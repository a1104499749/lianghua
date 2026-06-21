"""futu OpenD TCP 可用性状态机（v3.5 提取）

职责：单一职责 — 探测 OpenD TCP 连接 + 5s 缓存可用性。

设计原则（v3.5 严格 DDD 重构）：
- 独立组件，不混入 FutuClient
- 用 time.monotonic()（不受系统时钟调整影响）
- 状态用 dataclass 包装（清晰 + 不可变优先）
"""
from __future__ import annotations

import logging
import socket
import time
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class OpendState:
    """OpenD 可用性状态（5s 缓存）

    v3.5：原 FutuClient._opend_cache_ts / _opend_available / _opend_cache_ttl 三个独立字段
    合并为一个 dataclass，逻辑更清晰。
    """
    is_available: bool | None = None  # None=未探测
    last_check_at: float = 0.0
    cache_ttl: float = 5.0  # 秒

    def is_fresh(self) -> bool:
        """缓存是否在 TTL 内有效"""
        if self.is_available is None:
            return False
        return (time.monotonic() - self.last_check_at) < self.cache_ttl

    def is_available_now(self) -> bool:
        """当前是否可用（仅在缓存新鲜时返回 True）"""
        return self.is_fresh() and self.is_available is True

    def update(self, available: bool) -> None:
        """更新探测结果"""
        self.is_available = available
        self.last_check_at = time.monotonic()


def check_opend_tcp(host: str, port: int, timeout: float = 1.0) -> bool:
    """TCP 连接测试（futu OpenD 11111 端口）

    Args:
        host: OpenD 主机（默认 127.0.0.1）
        port: OpenD 端口（默认 11111）
        timeout: TCP 连接超时（秒）

    Returns:
        True=OpenD 可用, False=不可用
    """
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        result = sock.connect_ex((host, port))
        sock.close()
        return result == 0
    except Exception as e:
        logger.debug(f"futu OpenD TCP check {host}:{port} failed: {e}")
        return False
