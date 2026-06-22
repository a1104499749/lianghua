"""futu 历史 K 线额度守卫（v3.5 新增）

职责：单一职责 — 包装官方 `get_history_kl_quota` API，提供额度检查 + 预占 + 释放。

官方限制（API_LIMITS.md）：
- 历史 K 线额度限制：
  - 最近 30 天内，每请求 1 只股票的历史 K 线占 1 个额度
  - 30 天内重复请求同一只股票不会重复累计
  - 同一股票不同周期的 K 线只占 1 个额度
- **调用 `request_history_kline` 前，应先通过 `get_history_kl_quota(get_detail=True)`
  检查剩余额度是否充足**
- **批量获取多只股票 K 线时，先检查额度，确认剩余额度 >= 需要请求的股票数量后再执行**

额度等级（API_LIMITS.md）：
- 开户用户：100
- 总资产达 1 万 HKD：300
- 总资产达 50 万 HKD / 月交易笔数 > 200 / 月交易额 > 200 万 HKD：1000
- 总资产达 500 万 HKD：2000
"""
from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class QuotaState:
    """futu 历史 K 线额度状态（60s 缓存）"""
    remain: int = 0
    used: int = 0
    checked_at: float = 0.0
    cache_ttl: float = 60.0  # 秒（get_history_kl_quota 也走 30s/60 次限流，60s 缓存够用）

    def is_fresh(self) -> bool:
        return (time.monotonic() - self.checked_at) < self.cache_ttl

    def reset(self) -> None:
        self.remain = 0
        self.used = 0
        self.checked_at = 0.0


class FutuQuotaGuard:
    """futu 历史 K 线额度守卫

    v3.5 新增：原 FutuClient / FutuRepository 都没有额度检查，违反官方 API_LIMITS.md 规范。

    工作流：
    1. fetch_kline 入口调 has_quota() 检查
    2. 有额度 → reserve(code) 预占 1 个
    3. futu 调用成功 → 保留预占（实际已消耗）
    4. futu 调用失败 → release(code) 释放
    """

    def __init__(self, futu_client, max_reserved: int = 500):
        """Args:
            futu_client: FutuClient 实例（用于调 get_history_kl_quota）
            max_reserved: 当前进程最大预占数（防止 unbounded growth）
        """
        self._client = futu_client
        self._state = QuotaState()
        self._lock = threading.Lock()
        # 当前进程已预占的代码集合（request 在途）
        self._reserved: set[str] = set()
        self._max_reserved = max_reserved

    def refresh(self) -> None:
        """主动拉取最新额度（每 60s 一次）

        v3.7 修复（RFC-0002）：原 v3.6 把 FutuClient.get_history_kl_quota 的返回值
        当 DataFrame 用，但实际是 (ok, (used, remain, detail))。修正后：
        1. 解包 (ok, quota_tuple)
        2. quota_tuple 是 (used: int, remain: int, detail: list)
        3. 不再依赖 DataFrame API（.empty / .iloc）
        """
        with self._lock:
            if self._state.is_fresh():
                return
        # 锁外调 SDK（避免长时间持锁）
        try:
            ok, quota_tuple = self._client.get_history_kl_quota()
            if not ok or quota_tuple is None:
                logger.warning("futu get_history_kl_quota 调用失败")
                return
            # v3.7: 统一为 tuple 形式 (used, remain, detail)
            if not isinstance(quota_tuple, tuple) or len(quota_tuple) != 3:
                logger.warning(
                    f"futu get_history_kl_quota 返回值不是 (used, remain, detail) tuple: {quota_tuple!r}"
                )
                return
            used, remain, _detail = quota_tuple
            with self._lock:
                self._state.remain = int(remain)
                self._state.used = int(used)
                self._state.checked_at = time.monotonic()
                logger.debug(
                    f"futu K 线额度刷新: remain={self._state.remain} "
                    f"used={self._state.used}"
                )
        except Exception as e:
            logger.warning(f"获取 futu K 线额度失败: {e}")

    def has_quota(self) -> bool:
        """是否有剩余额度（调用前必查）

        Returns:
            True=可请求, False=额度不足
        """
        self.refresh()
        with self._lock:
            return self._state.remain > 0

    def reserve(self, code: str) -> bool:
        """预占 1 个额度（请求前调用）

        Args:
            code: 股票代码（用于去重 + 释放时识别）

        Returns:
            True=预占成功, False=额度不足
        """
        with self._lock:
            if code in self._reserved:
                # 同一只股票已在预占中（同一进程并发去重）
                return True
            if self._state.remain <= 0:
                logger.warning(
                    f"futu K 线额度不足: remain={self._state.remain}, "
                    f"无法预占 {code}"
                )
                return False
            if len(self._reserved) >= self._max_reserved:
                logger.warning(
                    f"futu 预占池已满 ({self._max_reserved})，拒绝 {code}"
                )
                return False
            self._state.remain -= 1
            self._reserved.add(code)
            return True

    def release(self, code: str) -> None:
        """释放预占（请求失败时调用，避免额度泄漏）

        Args:
            code: 股票代码
        """
        with self._lock:
            if code in self._reserved:
                self._reserved.discard(code)
                self._state.remain += 1

    def confirm(self, code: str) -> None:
        """确认预占（请求成功时调用，仅从 reserved 集合移除，额度已实际消耗）"""
        with self._lock:
            self._reserved.discard(code)

    @property
    def state(self) -> QuotaState:
        """当前额度状态（只读）"""
        with self._lock:
            return QuotaState(
                remain=self._state.remain,
                used=self._state.used,
                checked_at=self._state.checked_at,
            )

    def is_fresh(self) -> bool:
        """额度状态是否新鲜（60s 内）"""
        with self._lock:
            return self._state.is_fresh()
