"""
市场数据仓储接口（v2.7 DDD domains/market_data/repositories.py）

接口定义放在领域层，具体实现在 infrastructure/market_data/repositories.py。
v2.7 扩展：支持 futu-api 实时拉取、搜索、快照、复权、多周期。

v2.9（2026-06-22）：ABC → Protocol 迁移（P1-7），去掉 I 前缀，
与 portfolio/risk/report/backtest 领域对齐。
"""
from __future__ import annotations

from typing import Any, List, Optional, Protocol

import pandas as pd


from domains.market_data.entities import TieredPrefetchTask, RealtimeTick, RealtimeKline, RealtimeOrderBook


class PrefetchTaskRepository(Protocol):
    """K 线分层预取任务仓储接口

    用于持久化预取任务状态，支持应用重启后恢复未完成的分钟数据拉取。
    """

    def save(self, task: TieredPrefetchTask) -> None:
        """保存或更新任务状态"""
        ...

    def get(self, task_id: str) -> Optional[TieredPrefetchTask]:
        """根据任务 ID 查询任务"""
        ...

    def list_by_code(
        self, code: str, status: Optional[str] = None
    ) -> List[TieredPrefetchTask]:
        """列出某只股票的任务，可按状态过滤"""
        ...

    def list_running(self) -> List[TieredPrefetchTask]:
        """列出所有未完成（pending/running）的任务，用于重启后恢复"""
        ...


class RealtimeMarketDataRepository(Protocol):
    """实时市场数据仓储接口(v2.1 方式 C)"""

    def save_tick(self, tick: RealtimeTick) -> None: ...
    def save_kline(self, kline: RealtimeKline) -> None: ...
    def save_order_book(self, ob: RealtimeOrderBook) -> None: ...
    def get_recent_ticks(self, code: str, limit: int = 100) -> List[RealtimeTick]: ...
    def get_latest_kline(self, code: str, ktype: str) -> Optional[RealtimeKline]: ...
    def get_latest_order_book(self, code: str) -> Optional[RealtimeOrderBook]: ...

    def save_ticks_batch(self, ticks: List[RealtimeTick]) -> None:
        """批量写入 tick（实现应使用单事务批量 INSERT，避免每条独立 commit）

        P2-3 修复：SQLite 实现使用单事务批量 INSERT。
        """
        ...

    def save_order_books_batch(self, order_books: List[RealtimeOrderBook]) -> None:
        """批量写入五档盘口（实现应使用单事务批量 INSERT）"""
        ...


class HandlerRegistry(Protocol):
    """处理器注册表协议(v2.2 热更核心)

    职责：管理 (SubType → Handler) 的映射关系，支持运行时替换。
    不关心 handler 的具体实现和创建方式——那是 infrastructure 的事。
    """

    def get_handler(self, subtype: str) -> Any: ...
    def get_all_handlers(self) -> dict[str, Any]: ...
    def reload_all(self) -> int: ...
    def reload(self, subtype: str) -> int: ...

    @property
    def version(self) -> int: ...


class MarketDataRepository(Protocol):
    """市场数据仓储接口"""

    # ---------- K 线基础读写 ----------

    def get_kline(
        self,
        code: str,
        kline_type: str = "K_DAY",
        start: Optional[str] = None,
        end: Optional[str] = None,
        adjust: str = "NONE",
        count: int = 0,
    ) -> pd.DataFrame:
        """获取 K 线数据（优先本地缓存，缓存缺失时由实现决定是否回源）

        Args:
            code: 股票代码（如 SZ.000725）
            kline_type: K线周期
            start: 开始日期 YYYY-MM-DD
            end: 结束日期 YYYY-MM-DD
            adjust: 复权类型 NONE/QFQ/HFQ
            count: 返回最近 N 条（0 = 不限）。
                   SQL 层 LIMIT 拦截：避免 5W/9W 行 K_1M 拉满内存 + 9W 行 JSON 序列化。
                   默认 0：完整数据，供因子计算/回测使用。
                   K线 API 默认 1000：UI 展示。
        """
        ...

    def count_kline(
        self,
        code: str,
        kline_type: str = "K_DAY",
        start: Optional[str] = None,
        end: Optional[str] = None,
        adjust: str = "NONE",
    ) -> int:
        """统计 K 线缓存条数（不返回数据，仅返回 COUNT）

        用于高效获取缓存中的总条数，避免为了获取 count 而传输大量数据。

        Args:
            code: 股票代码
            kline_type: K线周期
            start: 开始日期 YYYY-MM-DD
            end: 结束日期 YYYY-MM-DD
            adjust: 复权类型

        Returns:
            缓存中的条数
        """
        ...

    def save_kline(self, code: str, kline_type: str, df: pd.DataFrame) -> int:
        """保存 K 线数据，返回写入行数"""
        ...

    def clear_kline(
        self,
        code: Optional[str] = None,
        kline_type: Optional[str] = None,
    ) -> int:
        """清空本地 K 线缓存。

        Args:
            code: 股票代码；None 表示全部股票
            kline_type: K 线周期；None 表示全部周期

        Returns:
            删除的行数
        """
        ...

    def peek_kline_any_adjust(self, code: str, kline_type: str) -> bool:
        """快查：任意复权类型下 K 线缓存是否已存在（v3.8 — 任务依赖图）

        v3.8 重构：从 peek_kline(code, kline_type, adjust) 改为不带 adjust 参数。
        原设计有 adjust 命名空间不一致问题：仓储 fetch_and_cache_kline 默认
        adjust="qfq"（写入 adjust_type="QFQ"），而 add_waiter 默认 adjust="NONE"，
        导致快路径 peek_kline(adjust="NONE") 在缓存 adjust_type="QFQ" 时永远
        找不到数据，错误走慢路径并超时失败（RFC-0005 实战中暴露）。

        v3.8 修正：任务依赖图关心"任何 adjust 是否就绪"——具体 adjust 由调用方
        后续 get_kline 决定，本方法只回答"缓存里有没有这一 (code, kline_type) 数据"。

        单一职责：仅查询缓存是否命中，不触发任何 futu-api 调用、不写缓存。
        用于：(code, kline_type) 任务依赖图的快路径检查。

        Args:
            code: 股票代码
            kline_type: K线周期

        Returns:
            True = 缓存命中（>=1 行），False = 缓存缺失或查询异常
        """
        ...

    def list_codes(self) -> List[str]:
        """列出所有股票代码"""
        ...

    def get_stock(self, code: str) -> Optional[dict]:
        """获取股票基本信息"""
        ...

    def save_stock(self, stock: dict) -> int:
        """保存股票基本信息"""
        ...

    # ---------- futu-api 实时拉取（v2.7 新增）----------

    def fetch_kline(
        self,
        code: str,
        kline_type: str = "K_DAY",
        start: Optional[str] = None,
        end: Optional[str] = None,
        adjust: str = "qfq",
        count: int = 1000,
    ) -> pd.DataFrame:
        """
        从 futu-api 拉取 K 线（不复用本地缓存）。

        Args:
            code: 股票代码（如 SZ.000725）
            kline_type: K_DAY / K_WEEK / K_MON / K_QUARTER / K_YEAR / K_1M / K_3M / K_5M / K_10M / K_15M / K_30M / K_60M / K_120M
            start: 开始日期 YYYY-MM-DD
            end: 结束日期 YYYY-MM-DD
            adjust: 复权类型 qfq(前复权) / hfq(后复权) / none(不复权)
            count: 最大返回数量

        Returns:
            DataFrame，列：time_key / open / high / low / close / volume / turnover
        """
        ...

    def fetch_and_cache_kline(
        self,
        code: str,
        kline_type: str = "K_DAY",
        start: Optional[str] = None,
        end: Optional[str] = None,
        adjust: str = "qfq",
        count: int = 1000,
    ) -> pd.DataFrame:
        """从 futu-api 拉取 K 线并写入本地缓存（fetch + save_kline 组合）"""
        ...

    def get_snapshot(self, codes: List[str]) -> pd.DataFrame:
        """
        获取实时行情快照（futu-api get_market_snapshot）。

        Args:
            codes: 股票代码列表

        Returns:
            DataFrame，列：code / name / last_price / update_time / volume / turnover /
                          change_rate / change_value / open / high / low / prev_close
        """
        ...

    def search_stock(self, keyword: str) -> pd.DataFrame:
        """
        搜索股票（futu-api，通过快照验证）。

        Args:
            keyword: 股票代码或名称片段

        Returns:
            DataFrame，列：code / name / last_price / market
        """
        ...

    def is_futu_available(self) -> bool:
        """检测 futu OpenD 是否可用（不抛异常）"""
        ...
