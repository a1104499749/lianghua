"""
FutuMarketDataRepository — futu-api 仓储实现（v2.7 DDD）

包装 FutuClient，实现 IMarketDataRepository 全部接口。
- 本地缓存优先（SQLite），缓存缺失时回源 futu-api
- fetch_kline / fetch_and_cache_kline：主动拉取
- get_snapshot / search_stock：实时行情
- is_futu_available：OpenD 可用性检测（不抛异常）

v2 §2.2 ADR-006：依赖注入用 Protocol/ABC，本类是 IMarketDataRepository 的实现。
"""
from __future__ import annotations

import logging
from typing import List, Optional

import pandas as pd

from domains.market_data.repositories import IMarketDataRepository
from infrastructure.market_data.futu_client import FutuClient
from infrastructure.market_data.repositories import SQLiteMarketDataRepository

logger = logging.getLogger(__name__)

# 复权类型映射：API 层 NONE/FORWARD/BACKWARD → futu autype none/qfq/hfq
_ADJUST_MAP = {
    "NONE": "none",
    "FORWARD": "qfq",
    "BACKWARD": "hfq",
    "qfq": "qfq",
    "hfq": "hfq",
    "none": "none",
}

# futu K 线返回字段 → 统一字段
_KLINE_COLUMNS = ["time_key", "open", "high", "low", "close", "volume", "turnover"]


class FutuMarketDataRepository(IMarketDataRepository):
    """
    futu-api 仓储实现。

    策略：
    - get_kline：优先读 SQLite 缓存；缓存空时自动 fetch_and_cache_kline 回源
    - fetch_kline：直接调 futu-api，不写缓存
    - fetch_and_cache_kline：调 futu-api + 写 SQLite 缓存
    - get_snapshot / search_stock：直接调 futu-api（实时数据不缓存）
    - is_futu_available：TCP 预检，不抛异常
    """

    def __init__(
        self,
        futu_client: FutuClient,
        cache_repo: Optional[SQLiteMarketDataRepository] = None,
        auto_fetch_on_cache_miss: bool = True,
    ):
        """
        Args:
            futu_client: FutuClient 实例（已配置 host/port）
            cache_repo: SQLite 缓存仓储（可选，None 表示不缓存）
            auto_fetch_on_cache_miss: get_kline 缓存缺失时是否自动回源 futu-api
        """
        self._futu = futu_client
        self._cache = cache_repo
        self._auto_fetch = auto_fetch_on_cache_miss

    # ---------- K 线基础读写 ----------

    def get_kline(
        self,
        code: str,
        kline_type: str = "K_DAY",
        start: Optional[str] = None,
        end: Optional[str] = None,
        adjust: str = "NONE",
    ) -> pd.DataFrame:
        """优先读缓存，缓存缺失时自动回源 futu-api（若 _auto_fetch=True）"""
        # 1. 先读缓存
        if self._cache is not None:
            df = self._cache.get_kline(
                code=code, kline_type=kline_type,
                start=start, end=end, adjust=adjust,
            )
            if not df.empty:
                return df

        # 2. 缓存缺失，回源 futu-api
        if not self._auto_fetch:
            return pd.DataFrame()

        if not self.is_futu_available():
            logger.warning(f"futu OpenD 不可用，无法回源拉取 {code} {kline_type}")
            return pd.DataFrame()

        try:
            autype = _ADJUST_MAP.get(adjust, "qfq")
            df = self.fetch_and_cache_kline(
                code=code, kline_type=kline_type,
                start=start, end=end, adjust=autype,
            )
            return df
        except Exception as e:
            logger.error(f"回源 futu-api 失败 {code} {kline_type}: {e}")
            return pd.DataFrame()

    def save_kline(self, code: str, kline_type: str, df: pd.DataFrame) -> int:
        """写入 SQLite 缓存（若无缓存仓储则返回 0）"""
        if self._cache is None or df is None or df.empty:
            return 0
        return self._cache.save_kline(code, kline_type, df)

    def list_codes(self) -> List[str]:
        """列出缓存中的所有股票代码"""
        if self._cache is None:
            return []
        return self._cache.list_codes()

    def get_stock(self, code: str) -> Optional[dict]:
        """获取股票基本信息（优先缓存，缓存缺失时从快照推断）"""
        if self._cache is not None:
            stock = self._cache.get_stock(code)
            if stock:
                return stock

        # 缓存缺失，从快照推断
        if not self.is_futu_available():
            return None
        try:
            df = self._futu.get_market_snapshot([code])
            if df.empty:
                return None
            row = df.iloc[0]
            stock = {
                "code": code,
                "name": str(row.get("name", "")),
                "market": self._futu._parse_market(code),
                "lot_size": 100,
                "is_active": True,
            }
            if self._cache is not None:
                self._cache.save_stock(stock)
            return stock
        except Exception as e:
            logger.error(f"get_stock {code} 失败: {e}")
            return None

    def save_stock(self, stock: dict) -> int:
        """保存股票基本信息到缓存"""
        if self._cache is None:
            return 0
        return self._cache.save_stock(stock)

    # ---------- futu-api 实时拉取 ----------

    def fetch_kline(
        self,
        code: str,
        kline_type: str = "K_DAY",
        start: Optional[str] = None,
        end: Optional[str] = None,
        adjust: str = "qfq",
        count: int = 1000,
    ) -> pd.DataFrame:
        """从 futu-api 拉取 K 线（不写缓存）"""
        ok, df = self._futu.get_history_kline(
            code=code, start=start, end=end,
            ktype=kline_type, autype=adjust, max_count=count,
        )
        if not ok or df.empty:
            return pd.DataFrame()

        # 统一列名（futu 返回的列名可能含额外字段）
        available_cols = [c for c in _KLINE_COLUMNS if c in df.columns]
        df = df[available_cols].copy()
        # 标准化 time_key 为字符串
        if "time_key" in df.columns:
            df["time_key"] = df["time_key"].astype(str)
        return df.reset_index(drop=True)

    def fetch_and_cache_kline(
        self,
        code: str,
        kline_type: str = "K_DAY",
        start: Optional[str] = None,
        end: Optional[str] = None,
        adjust: str = "qfq",
        count: int = 1000,
    ) -> pd.DataFrame:
        """从 futu-api 拉取 K 线并写入缓存"""
        df = self.fetch_kline(
            code=code, kline_type=kline_type,
            start=start, end=end, adjust=adjust, count=count,
        )
        if df.empty:
            return df

        # 写入缓存（adjust 类型映射回 API 层的 NONE/FORWARD/BACKWARD）
        if self._cache is not None:
            api_adjust = "NONE"
            if adjust == "qfq":
                api_adjust = "FORWARD"
            elif adjust == "hfq":
                api_adjust = "BACKWARD"
            df_with_adjust = df.copy()
            df_with_adjust["adjust_type"] = api_adjust
            self._cache.save_kline(code, kline_type, df_with_adjust)
            logger.info(f"已缓存 {code} {kline_type} {len(df)} 条")

        return df

    def get_snapshot(self, codes: List[str]) -> pd.DataFrame:
        """获取实时行情快照"""
        if not codes:
            return pd.DataFrame()
        if not self.is_futu_available():
            return pd.DataFrame()

        ok, df = self._futu.get_market_snapshot(codes)
        if not ok or df.empty:
            return pd.DataFrame()

        # 统一列名
        result_cols = [
            "code", "name", "last_price", "update_time", "volume", "turnover",
            "change_rate", "change_value", "open", "high", "low", "prev_close",
        ]
        available = [c for c in result_cols if c in df.columns]
        return df[available].reset_index(drop=True)

    def search_stock(self, keyword: str) -> pd.DataFrame:
        """搜索股票"""
        if not keyword.strip():
            return pd.DataFrame()
        if not self.is_futu_available():
            return pd.DataFrame()

        ok, df = self._futu.search_stock(keyword)
        if not ok or df.empty:
            return pd.DataFrame()
        return df.reset_index(drop=True)

    def is_futu_available(self) -> bool:
        """检测 futu OpenD 是否可用（不抛异常）"""
        try:
            return self._futu._check_opend()
        except Exception:
            return False
