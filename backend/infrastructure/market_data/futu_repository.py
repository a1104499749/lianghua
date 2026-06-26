"""
FutuMarketDataRepository — futu-api 仓储实现（v3.7 DDD 严格重构）

包装 FutuClient，实现 MarketDataRepository 协议（全部接口）。
- 本地缓存优先（SQLite），缓存缺失时回源 futu-api
- get_kline：缓存 → 去重 → 额度检查 → 锁 → 回源（高层 API，集成全部守卫）
- fetch_kline：直接调 futu-api，不写缓存（低层 API，不做任何守卫）
- fetch_and_cache_kline：调 futu-api + 写 SQLite 缓存 + 触发 on_kline_ready 回调
- get_snapshot / search_stock：实时行情
- is_futu_available：委托 FutuClient.is_opend_available()（公开方法）

v3.6 严格 DDD 重构（按用户标准：无妥协/无补丁/无向后兼容/代码优雅）：
- 删 _is_recently_fetched / _mark_recently_fetched（旧版残留，未实现，调用即 AttributeError）
- 删 _check_opend（已重命名为 FutuClient.is_opend_available）
- 删 fetch_and_cache_kline 内的 5 分钟去重（单一职责：去重是 get_kline 的职责）
  - 旧设计把去重放在 fetch_and_cache_kline 会误伤 prefetch 的年度分段（同样 (code, kline_type) 不同 start/end）
- get_kline：缓存 → 5 分钟去重 → OpenD 可用性 → 额度守卫 → 进程级 fetch 锁 → 预占 → 回源

v3.7 扩展：fetch_and_cache_kline 完成后触发 on_kline_ready 回调
- 任务依赖图（RFC-0005）：让下游消费者（factor_task 等）能在 K 线写入缓存后立即被唤醒
- 回调通过构造函数注入（on_kline_ready 参数），仓储不直接依赖应用服务（避免循环 import）

v3.9 重构：移除 set_on_kline_ready setter 方法（违反 P0-7 — 禁止 setter 反模式），
改为构造函数注入 on_kline_ready 参数。当 svc ↔ repo 循环依赖时，由 service_providers
使用延迟绑定容器（lazy callback wrapper）解决。

v2.9（2026-06-22）：ABC → Protocol 迁移，移除显式继承（Protocol 结构子类型）。
"""
from __future__ import annotations

import logging
import threading
from typing import Callable, List, Optional

import pandas as pd

from infrastructure.market_data.futu_client import FutuClient
from infrastructure.market_data.repositories import SQLiteMarketDataRepository

logger = logging.getLogger(__name__)

# 复权类型映射：API 层 NONE/QFQ/HFQ → futu autype none/qfq/hfq
_ADJUST_MAP = {
    "NONE": "none",
    "QFQ": "qfq",
    "HFQ": "hfq",
    "qfq": "qfq",
    "hfq": "hfq",
    "none": "none",
}

# futu autype → API 层复权（反向映射，用于写缓存时标记 adjust_type）
_REVERSE_ADJUST_MAP = {
    "none": "NONE",
    "qfq": "QFQ",
    "hfq": "HFQ",
}

# futu K 线返回字段 → 统一字段
_KLINE_COLUMNS = ["time_key", "open", "high", "low", "close", "volume", "turnover"]

# v3.7：K 线就绪回调签名（DI 装配时由 TieredPrefetchService 注入）
KLineReadyCallback = Callable[[str, str], None]


class FutuMarketDataRepository:
    """
    futu-api 仓储实现。

    实现 domains.market_data.repositories.MarketDataRepository 协议。

    公开 API 分层（v3.6）：
    - 高层 API（带全部守卫）：get_kline
        - 集成：SQLite 缓存 → 5 分钟去重 → OpenD 可用性 → 额度守卫 → 进程级 fetch 锁 → 预占 → 回源
    - 低层 API（不写缓存、不做守卫）：fetch_kline
    - 低层 API（写缓存、不做守卫）：fetch_and_cache_kline
    - 实时 API：get_snapshot / search_stock
    - 状态 API：is_futu_available / list_codes / get_stock

    业务级独立组件（composition 持有，不混入散落字段）：
    - FutuDedup：5 分钟去重（避免 9 endpoint 重复触发同 (code, kline_type) futu 调用）
    - FutuQuotaGuard：官方要求（API_LIMITS.md）调 request_history_kline 前必查
    - 进程级 _fetch_locks：同一 (code, kline_type) 并发只允许一个回源
    - on_kline_ready：任务依赖图回调（v3.7 — 通过构造函数注入）
    """

    def __init__(
        self,
        futu_client: FutuClient,
        cache_repo: Optional[SQLiteMarketDataRepository] = None,
        auto_fetch_on_cache_miss: bool = True,
        on_kline_ready: Optional[KLineReadyCallback] = None,
    ):
        """
        Args:
            futu_client: FutuClient 实例（已配置 host/port）
            cache_repo: SQLite 缓存仓储（可选，None 表示不缓存）
            auto_fetch_on_cache_miss: get_kline 缓存缺失时是否自动回源 futu-api
            on_kline_ready: K 线就绪回调（任务依赖图 RFC-0005）—
                fetch_and_cache_kline 写入缓存后立即触发。
                签名 (code: str, kline_type: str) -> None
                循环依赖场景下由 service_providers 注入 lazy callback wrapper。
        """
        self._futu = futu_client
        self._cache = cache_repo
        self._auto_fetch = auto_fetch_on_cache_miss
        # 业务级独立组件（composition，不混入散落字段）
        from .futu_dedup import FutuDedup
        from .futu_quota import FutuQuotaGuard
        self._dedup = FutuDedup()
        self._quota_guard = FutuQuotaGuard(futu_client)
        # 进程级 fetch 锁（同一 (code, kline_type) 并发只允许一个回源）
        self._fetch_locks: dict = {}
        self._fetch_lock_guard = threading.Lock()
        # v3.7：K 线就绪回调（任务依赖图 RFC-0005 — 构造函数注入）
        self._on_kline_ready: Optional[KLineReadyCallback] = on_kline_ready

    def peek_kline_any_adjust(self, code: str, kline_type: str) -> bool:
        """K 线缓存快查（v3.8 — 任务依赖图）

        v3.8 修正：删除 adjust 参数。任务依赖图只关心"是否就绪"。
        单一职责：仅查询缓存是否命中（任意 adjust_type），不触发 futu-api、不写缓存。
        委托给 SQLite 缓存仓储（生产）或内存仓储（测试）。
        """
        if self._cache is None:
            return False
        return self._cache.peek_kline_any_adjust(code, kline_type)

    def count_kline(
        self,
        code: str,
        kline_type: str = "K_DAY",
        start: Optional[str] = None,
        end: Optional[str] = None,
        adjust: str = "NONE",
    ) -> int:
        """统计 K 线缓存条数（委托给缓存仓储）

        v2.11 新增：用于 UnifiedKLineService 计算 total_available 字段。
        """
        if self._cache is not None:
            return self._cache.count_kline(code, kline_type, start, end, adjust)
        return 0

    # ---------- K 线高层 API（集成全部守卫）----------

    def get_kline(
        self,
        code: str,
        kline_type: str = "K_DAY",
        start: Optional[str] = None,
        end: Optional[str] = None,
        adjust: str = "NONE",
        count: int = 0,
    ) -> pd.DataFrame:
        """L1 OS page cache → L2 SQLite 缓存 → L3 futu-api 回源

        v3.6 业务流程（单一职责，所有守卫在 get_kline 集中）：
        1. SQLite 缓存
        2. 自动回源开关
        3. OpenD 可用性（5s 缓存）
        4. 5 分钟去重（避免同 (code, kline_type) 重复 fetch）
        5. 官方要求：futu 额度检查
        6. 进程级 fetch 锁：避免并发回源
        7. 预占额度 + 回源 futu-api
        8. 成功 → 确认预占 + 打去重标；失败 → 释放预占
        9. count 截断（v3.3）
        """
        # 1. SQLite 缓存
        if self._cache is not None:
            df = self._cache.get_kline(
                code=code, kline_type=kline_type,
                start=start, end=end, adjust=adjust, count=count,
            )
            if not df.empty:
                return df

        # 2. 缓存缺失 → 是否自动回源
        if not self._auto_fetch:
            return pd.DataFrame()

        # 3. OpenD 可用性
        if not self.is_futu_available():
            logger.warning("futu OpenD 不可用，无法回源拉取 %s %s", code, kline_type)
            return pd.DataFrame()

        # 4. 5 分钟去重（同 (code, kline_type, adjust) 已 fetch 过 → 直接走缓存）
        # 注意：dedup 只阻止完全相同参数的重复回源。如果缓存中指定 adjust 不存在
        # （例如刚拉完 QFQ 又请求 NONE），继续往下走流程拉取所需 adjust 的数据。
        if self._dedup.is_recent(code, kline_type, adjust):
            logger.debug("5 分钟内已 fetch 过 %s %s adjust=%s，跳过 futu 走缓存", code, kline_type, adjust)
            if self._cache is not None:
                df = self._cache.get_kline(
                    code=code, kline_type=kline_type,
                    start=start, end=end, adjust=adjust, count=count,
                )
                if not df.empty:
                    return df
            return pd.DataFrame()

        # 5. 官方要求：调用 request_history_kline 前检查额度
        if not self._quota_guard.has_quota():
            logger.warning(
                "futu K 线额度不足，无法回源 %s %s", code, kline_type
            )
            return pd.DataFrame()

        # 6. 进程级 fetch 锁：避免并发回源同 (code, kline_type)
        # 修复竞态条件：获取锁失败时，等待正在进行的 fetch 完成后再读缓存
        if not self._acquire_fetch_lock(code, kline_type):
            logger.info("已在回源中，等待并发请求完成 %s %s", code, kline_type)
            self._wait_for_fetch(code, kline_type)
            # 等待完成后重新读缓存
            if self._cache is not None:
                df = self._cache.get_kline(
                    code=code, kline_type=kline_type,
                    start=start, end=end, adjust=adjust, count=count,
                )
                if not df.empty:
                    return df
            return pd.DataFrame()

        # 7. 预占额度
        if not self._quota_guard.reserve(code):
            logger.warning("futu 额度预占失败: %s", code)
            self._release_fetch_lock(code, kline_type)
            return pd.DataFrame()

        try:
            autype = _ADJUST_MAP.get(adjust, "qfq")
            # count=0 表示全量，futu max_count=0 表示拉取最大数量（1000+），
            # 对于周/月/季/年等高级周期数据量小，全量拉取
            futu_count = count if count > 0 else 10000
            df = self.fetch_and_cache_kline(
                code=code, kline_type=kline_type,
                start=start, end=end, adjust=autype,
                count=futu_count,
            )
            if not df.empty:
                # 成功：确认预占 + 打 5 分钟去重标（按 adjust 粒度）
                self._quota_guard.confirm(code)
                self._dedup.mark(code, kline_type, adjust)
            else:
                # 失败：释放预占
                self._quota_guard.release(code)
            # v3.3: 回源成功后若调用方要 count 截断，在末尾 tail
            if count > 0 and not df.empty and len(df) > count:
                df = df.tail(count).reset_index(drop=True)
            return df
        except Exception as e:
            logger.error("回源 futu-api 失败 %s %s: %s", code, kline_type, e)
            self._quota_guard.release(code)
            return pd.DataFrame()
        finally:
            self._release_fetch_lock(code, kline_type)

    # ---------- 进程级 fetch 锁 ----------

    def _acquire_fetch_lock(self, code: str, kline_type: str) -> bool:
        """获取 (code, kline_type) 进程级 fetch 锁（防并发回源）
        
        Returns:
            True: 获取成功，当前线程负责执行回源
            False: 锁已被其他线程持有，当前线程应该等待
        """
        key = (code, kline_type)
        with self._fetch_lock_guard:
            if key in self._fetch_locks:
                return False
            # 使用 threading.Event 用于通知等待方
            event = threading.Event()
            self._fetch_locks[key] = event
            return True

    def _wait_for_fetch(self, code: str, kline_type: str, timeout: float = 30.0) -> None:
        """等待正在进行的 fetch 完成
        
        Args:
            code: 股票代码
            kline_type: K 线类型
            timeout: 最大等待时间（秒），默认 30 秒
        """
        key = (code, kline_type)
        event = None
        with self._fetch_lock_guard:
            if key in self._fetch_locks:
                # _fetch_locks[key] 是 Event 对象
                event = self._fetch_locks[key]
        
        if event is not None and isinstance(event, threading.Event):
            # 等待回源完成（最多等待 timeout 秒）
            logger.debug("等待 %s %s 回源完成...", code, kline_type)
            event.wait(timeout=timeout)
            logger.debug("等待完成 %s %s", code, kline_type)
        else:
            # 锁已释放，说明回源已完成
            logger.debug("锁已释放，回源可能已完成 %s %s", code, kline_type)
            pass

    def _release_fetch_lock(self, code: str, kline_type: str) -> None:
        """释放 fetch 锁并通知所有等待方"""
        key = (code, kline_type)
        event = None
        with self._fetch_lock_guard:
            event = self._fetch_locks.pop(key, None)
        # 通知所有等待方
        if event is not None and isinstance(event, threading.Event):
            event.set()

    def save_kline(self, code: str, kline_type: str, df: pd.DataFrame) -> int:
        """写入 SQLite 缓存（若无缓存仓储则返回 0）"""
        if self._cache is None or df is None or df.empty:
            return 0
        return self._cache.save_kline(code, kline_type, df)

    def clear_kline(
        self,
        code: Optional[str] = None,
        kline_type: Optional[str] = None,
    ) -> int:
        """清空本地 SQLite K 线缓存（同时失效对应 dedup 标记，确保后续能回源）"""
        if self._cache is None:
            return 0
        rows = self._cache.clear_kline(code=code, kline_type=kline_type)
        if code and kline_type:
            self._dedup.invalidate(code, kline_type)
        elif code:
            for kt in ("K_DAY", "K_1M", "K_WEEK", "K_MON", "K_QUARTER", "K_YEAR"):
                self._dedup.invalidate(code, kt)
        return rows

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
            logger.error("get_stock %s 失败: %s", code, e)
            return None

    def save_stock(self, stock: dict) -> int:
        """保存股票基本信息到缓存"""
        if self._cache is None:
            return 0
        return self._cache.save_stock(stock)

    # ---------- futu-api 低层 API（无守卫）----------

    def fetch_kline(
        self,
        code: str,
        kline_type: str = "K_DAY",
        start: Optional[str] = None,
        end: Optional[str] = None,
        adjust: str = "qfq",
        count: int = 1000,
    ) -> pd.DataFrame:
        """从 futu-api 拉取 K 线（不写缓存，不做守卫）

        v3.6 单一职责：低层 API，业务层需要"强制回源 + 不写缓存"时使用。
        - 缓存去重、OpenD 检查、额度守卫由调用方（get_kline）负责
        - 应用服务（prefetch 年度分段）直接调此方法，绕过 5 分钟去重
        """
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
        """从 futu-api 拉取 K 线并写入缓存（不做守卫）

        v3.6 单一职责：低层 API，强制回源 + 写缓存，不做去重/额度/锁。
        - 业务层（get_kline）调用此方法前已做完所有守卫
        - 应用服务（prefetch 年度分段）直接调此方法，绕过 5 分钟去重
          → 不同 start/end 的同 (code, kline_type) 段必须分别回源

        v3.7 扩展：写入缓存后立即触发 on_kline_ready 回调（任务依赖图 RFC-0005）
        - 唤醒所有等待该 (code, kline_type) K 线的下游 consumer
        - 失败/空数据时不触发回调
        - 回调异常被 try/except 隔离（仓储层不因 consumer 失败而抛错）
        """
        df = self.fetch_kline(
            code=code, kline_type=kline_type,
            start=start, end=end, adjust=adjust, count=count,
        )
        if df.empty:
            return df

        # 写入缓存（adjust 类型映射回 API 层的 NONE/QFQ/HFQ）
        if self._cache is not None:
            api_adjust = _REVERSE_ADJUST_MAP.get(adjust, "NONE")
            df_with_adjust = df.copy()
            df_with_adjust["adjust_type"] = api_adjust
            self._cache.save_kline(code, kline_type, df_with_adjust)
            logger.info("已缓存 %s %s %s 条", code, kline_type, len(df))

            # v3.7：触发 on_kline_ready 回调（任务依赖图 — 唤醒所有 waiter）
            if self._on_kline_ready is not None:
                try:
                    self._on_kline_ready(code, kline_type)
                except Exception as cb_err:
                    logger.warning(
                        "on_kline_ready 回调异常 %s %s: %s", code, kline_type, cb_err
                    )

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

        # 统一列名：Futu API 原始字段 -> 项目标准字段
        # 注意：price_spread 是盘口价差/最小变动单位，不是涨跌幅，不要映射到 change_rate
        column_map = {
            "open_price": "open",
            "high_price": "high",
            "low_price": "low",
            "prev_close_price": "prev_close",
            "lastPrice": "last_price",
            "openPrice": "open",
            "highPrice": "high",
            "lowPrice": "low",
            "prevClosePrice": "prev_close",
        }
        for raw, standard in column_map.items():
            if raw in df.columns and standard not in df.columns:
                df[standard] = df[raw]

        # 价格类统一转浮点，空字符串/异常值兜底为 0
        numeric_cols = ["last_price", "open", "high", "low", "prev_close"]
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

        # Futu 快照不直接提供 change_value/change_rate，需从 last_price / prev_close 推导
        # 计算顺序：change_value -> change_rate，确保两者同时存在
        if "change_value" not in df.columns:
            df["change_value"] = df["last_price"] - df["prev_close"]
        df["change_value"] = pd.to_numeric(df["change_value"], errors="coerce").fillna(0)

        if "change_rate" not in df.columns:
            df["change_rate"] = (
                (df["change_value"] / df["prev_close"].replace(0, pd.NA)) * 100
            ).fillna(0)
        else:
            # change_rate 归一化：Futu API 可能返回小数（0.0523）或百分比数字（5.23）或带 % 字符串
            rate_raw = df["change_rate"].astype(str).str.replace("%", "", regex=False)
            rate = pd.to_numeric(rate_raw, errors="coerce").fillna(0)
            # 若绝对值 < 1 视为小数，乘以 100
            df["change_rate"] = rate.where(rate.abs() >= 1, rate * 100)

        # 兜底：若 change_rate 仍为 0 但 last/prev 有效，用 (last - prev) / prev 计算真实涨跌幅
        need_recompute = (
            (df["change_rate"] == 0) |
            (df["change_rate"].abs() < 0.001)
        ) & (df["last_price"] > 0) & (df["prev_close"] > 0)
        if need_recompute.any():
            computed = ((df["last_price"] - df["prev_close"]) / df["prev_close"] * 100).fillna(0)
            df.loc[need_recompute, "change_rate"] = computed.loc[need_recompute]

        # 统一输出列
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
        """检测 futu OpenD 是否可用（不抛异常）

        委托 FutuClient.is_opend_available()（公开方法，5s TCP 缓存）。
        """
        try:
            return self._futu.is_opend_available()
        except Exception:
            return False

    def get_quota_info(self) -> dict:
        """查询 futu 历史 K 线额度信息（公开方法，供表现层调用）

        Returns:
            {"remain": int, "used": int, "checked_at": float, "is_fresh": bool}
        """
        state = self._quota_guard.state
        is_fresh = self._quota_guard.is_fresh()
        if not is_fresh:
            # 监控端点主动触发一次 refresh（不阻塞 60s 缓存）
            self._quota_guard.refresh()
            state = self._quota_guard.state
            is_fresh = self._quota_guard.is_fresh()
        return {
            "remain": state.remain,
            "used": state.used,
            "checked_at": state.checked_at,
            "is_fresh": is_fresh,
        }
