"""
实时订阅应用服务(v2.1 方式 C)

- 封装 RealtimeSubscriber 的订阅/取消订阅
- 提供 REST API 给前端控制订阅标的

v2.8 审计修复：消除应用层对基础设施具体类的直接依赖，
通过构造函数注入 PositionRepository 接口。

v2.9（2026-06-22）：ABC → Protocol 迁移，引用新协议名 RealtimeMarketDataRepository。
"""
from __future__ import annotations

import logging
from typing import Optional, Protocol

from domains.market_data.repositories import RealtimeMarketDataRepository

logger = logging.getLogger(__name__)


class IPositionReader(Protocol):
    """持仓读取接口（应用层定义的抽象端口，避免依赖基础设施具体类）

    v2.9 注：保留 I 前缀因其为应用层内部端口（非领域仓储），与 P1-7 的领域仓储迁移无关。
    """

    def list(self) -> list:
        """返回当前持仓列表，每个元素需有 code 和 shares 属性"""
        ...


class RealtimeSubscriptionService:
    """实时订阅应用服务"""

    def __init__(
        self,
        subscriber,
        repo: RealtimeMarketDataRepository,
        position_reader: Optional[IPositionReader] = None,
    ):
        self.subscriber = subscriber
        self.repo = repo
        self._position_reader = position_reader

    def set_position_reader(self, reader: IPositionReader) -> None:
        """注入持仓读取接口（支持延迟注入，避免循环依赖）"""
        self._position_reader = reader

    def subscribe(self, code: str, subtypes: Optional[list[str]] = None) -> dict:
        """动态添加订阅，返回 OpenD 订阅结果"""
        return self.subscriber.subscribe(code, subtypes)

    def unsubscribe(self, code: str, subtypes: Optional[list[str]] = None) -> dict:
        """动态移除订阅，返回 OpenD 反订阅结果"""
        return self.subscriber.unsubscribe(code, subtypes)

    def get_recent_ticks(self, code: str, limit: int = 100) -> list[dict]:
        """查询最近 tick(回放/对照)"""
        ticks = self.repo.get_recent_ticks(code, limit)
        return [t.to_dict() for t in ticks]

    def query_subscription(self) -> dict:
        """查询富途订阅状态（额度 + 订阅列表）"""
        return self.subscriber.query_subscription()

    def get_local_subscription_status(self) -> dict:
        """本地维护的订阅状态"""
        return self.subscriber.get_local_subscription_status()

    def get_realtime_kline(self, code: str, ktype: str) -> Optional[dict]:
        """查询实时合成 K 线"""
        kline = self.repo.get_latest_kline(code, ktype)
        if kline is None:
            return None
        return kline.to_dict()

    def get_latest_order_book(self, code: str) -> Optional[dict]:
        """查询最新五档盘口"""
        ob = self.repo.get_latest_order_book(code)
        if ob is None:
            return None
        return ob.to_dict()

    def auto_subscribe_portfolio_stocks(self) -> dict:
        """自动订阅持仓股的 QUOTE + ORDER_BOOK

        通过注入的 position_reader 接口读取当前持仓，
        为每只持仓股订阅 3 秒快照和五档盘口。
        """
        if self._position_reader is None:
            logger.warning("Position reader not injected, skip auto-subscribe")
            return {"subscribed": [], "error": "position_reader not injected"}

        try:
            positions = self._position_reader.list()
            # 过滤掉 shares=0 的记录
            held_codes = [p.code for p in positions if p.shares > 0]
        except Exception as e:
            logger.warning("Failed to read portfolio positions: %s", e)
            return {"subscribed": [], "error": str(e)}

        results = []
        for code in held_codes:
            # 订阅 QUOTE（3秒快照）+ ORDER_BOOK（五档盘口）
            r = self.subscribe(code, ["QUOTE", "ORDER_BOOK"])
            results.append({"code": code, "result": r})

        logger.info("Auto-subscribed %d portfolio stocks: %s", len(held_codes), held_codes)
        return {"subscribed": held_codes, "results": results}
