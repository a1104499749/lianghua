"""
market_data API 路由入口（v4.0 DDD 子路由聚合）

按职责拆分为：
- kline.py    : K 线查询 / 保存 / 摘要 / 因子 / markers
- futu.py     : futu-api 拉取 / 快照 / 搜索 / 状态 / 额度
- realtime.py : 实时行情订阅 / tick / 合成 K 线 / 盘口
- prefetch.py : 分层异步预取任务
"""
from __future__ import annotations

from fastapi import APIRouter

from .kline import router as kline_router
from .futu import router as futu_router
from .realtime import router as realtime_router
from .prefetch import router as prefetch_router

router = APIRouter()

router.include_router(kline_router)
router.include_router(futu_router)
router.include_router(realtime_router)
router.include_router(prefetch_router)
