"""
K 线 Repository（Phase 1 — DAGKLineRepository）

通过 DAG 引擎获取 K 线数据，对领域层透明。
实现 MarketDataRepository Protocol，与现有 FutuMarketDataRepository /
SQLiteMarketDataRepository 完全兼容，可通过依赖注入无缝切换。

设计原则：
- 只有 K 线相关方法走 DAG 引擎（get_kline / fetch_kline / fetch_and_cache_kline 等）
- 股票查询、实时行情、快照、搜索等直接委托给底层 repo
- 领域层零改动（完全兼容 MarketDataRepository Protocol）

asset_id 格式：
    kline:{code}:{kline_type}:{adjust_type}
    例: kline:SZ.000001:K_DAY:QFQ
"""
from __future__ import annotations

import logging
from typing import List, Optional

import pandas as pd

from data_infrastructure.assets.base import AssetPriority
from data_infrastructure.dag.engine import DAGEngineImpl

logger = logging.getLogger(__name__)

# 默认等待超时（秒）
_DEFAULT_WAIT_TIMEOUT = 10.0


class DAGKLineRepository:
    """基于 DAG 引擎的 K 线仓储实现

    实现 domains.market_data.repositories.MarketDataRepository Protocol。

    核心思路：
    - K 线相关方法：构造 asset_id → 提交 DAG 引擎 → 等待就绪 → 返回数据
    - 非 K 线方法：直接委托给底层 repo（_underlying_repo）
    - 质量校验：从 DAG 引擎获取数据后，可选择性通过质量引擎校验（Phase 2 完善）

    Attributes:
        _dag_engine: DAG 引擎实例
        _underlying_repo: 底层 MarketDataRepository（非 K 线方法委托给它）
        _wait_timeout: 等待 DAG 就绪的超时时间（秒）
        _priority: 默认提交优先级
    """

    def __init__(
        self,
        dag_engine: DAGEngineImpl,
        underlying_repo: object,
        wait_timeout: float = _DEFAULT_WAIT_TIMEOUT,
        priority: AssetPriority = AssetPriority.P1,
    ) -> None:
        """初始化 DAG K 线仓储

        Args:
            dag_engine: DAG 引擎实例
            underlying_repo: 底层 MarketDataRepository 实例
                - K 线方法由 DAG 引擎 + KLineProvider 负责
                - 非 K 线方法直接委托给此 repo
            wait_timeout: 等待 DAG 就绪的超时时间（秒）
            priority: 默认提交优先级
        """
        self._dag_engine = dag_engine
        self._underlying_repo = underlying_repo
        self._wait_timeout = wait_timeout
        self._priority = priority

    # ────────── K 线基础读写（走 DAG 引擎）──────────

    def get_kline(
        self,
        code: str,
        kline_type: str = "K_DAY",
        start: Optional[str] = None,
        end: Optional[str] = None,
        adjust: str = "NONE",
        count: int = 0,
    ) -> pd.DataFrame:
        """获取 K 线数据（通过 DAG 引擎）

        工作流程：
        1. 构造 asset_id: kline:{code}:{kline_type}:{adjust}
        2. 提交 DAG 引擎（P1 优先级）
        3. 等待就绪（wait_for_asset）
        4. 从 DAG 引擎获取数据并返回
        5. 如超时则 fallback 到底层 repo 的 get_kline

        Args:
            code: 股票代码
            kline_type: K 线周期
            start: 开始日期（Phase 1 暂不支持，完整数据由 DAG 加载）
            end: 结束日期
            adjust: 复权类型
            count: 返回最近 N 条（0 = 不限）

        Returns:
            K 线 DataFrame
        """
        asset_id = self._build_asset_id(code, kline_type, adjust)

        # 提交到 DAG 引擎
        self._dag_engine.submit(asset_id, priority=self._priority)

        # 等待就绪
        ready = self._dag_engine.wait_for_asset(asset_id, timeout=self._wait_timeout)

        if ready:
            data = self._dag_engine.get_asset_data(asset_id)
            if data is not None:
                df = self._to_dataframe(data)
                # 应用 count / start / end 过滤
                df = self._apply_filters(df, start, end, count)
                return df
            else:
                logger.warning(
                    f"[DAGKLineRepository] 资产就绪但数据为空: {asset_id}"
                )

        # 超时或数据为空，fallback 到底层 repo
        logger.warning(
            f"[DAGKLineRepository] DAG 等待超时或数据为空，fallback 到底层 repo: "
            f"{asset_id}"
        )
        return self._underlying_get_kline(code, kline_type, start, end, adjust, count)

    def count_kline(
        self,
        code: str,
        kline_type: str = "K_DAY",
        start: Optional[str] = None,
        end: Optional[str] = None,
        adjust: str = "NONE",
    ) -> int:
        """统计 K 线缓存条数（委托底层 repo）

        count_kline 是轻量查询，不走 DAG 调度，直接查询底层 repo。

        Args:
            code: 股票代码
            kline_type: K 线周期
            start: 开始日期
            end: 结束日期
            adjust: 复权类型

        Returns:
            缓存条数
        """
        count_method = getattr(self._underlying_repo, "count_kline", None)
        if callable(count_method):
            return count_method(code, kline_type, start, end, adjust)
        # fallback：get_kline 后取长度
        df = self.get_kline(code, kline_type, start, end, adjust, count=0)
        return len(df) if df is not None else 0

    def save_kline(self, code: str, kline_type: str, df: pd.DataFrame) -> int:
        """保存 K 线数据（委托底层 repo）

        写入操作直接走底层 repo，DAG 引擎通过 invalidate 级联失效。

        Args:
            code: 股票代码
            kline_type: K 线周期
            df: K 线 DataFrame

        Returns:
            写入行数
        """
        result = self._underlying_repo.save_kline(code, kline_type, df)

        # 使 DAG 中对应资产失效，触发重新加载
        asset_id = self._build_asset_id(code, kline_type, "NONE")
        try:
            self._dag_engine.invalidate(asset_id, cascade=True)
        except Exception as e:
            logger.debug(
                f"[DAGKLineRepository] 失效资产失败 {asset_id}: {e}"
            )

        return result

    def clear_kline(
        self,
        code: Optional[str] = None,
        kline_type: Optional[str] = None,
    ) -> int:
        """清空 K 线缓存（委托底层 repo）

        Args:
            code: 股票代码；None 表示全部股票
            kline_type: K 线周期；None 表示全部周期

        Returns:
            删除的行数
        """
        result = self._underlying_repo.clear_kline(code, kline_type)
        # 使 DAG 中相关资产失效（粗略失效，后续按需细化）
        # Phase 1 先不做精细化失效，依赖自然过期
        return result

    def peek_kline_any_adjust(self, code: str, kline_type: str) -> bool:
        """快查：任意复权类型下 K 线缓存是否已存在

        委托底层 repo，不走 DAG。

        Args:
            code: 股票代码
            kline_type: K 线周期

        Returns:
            True = 缓存命中，False = 缓存缺失
        """
        peek = getattr(self._underlying_repo, "peek_kline_any_adjust", None)
        if callable(peek):
            return peek(code, kline_type)
        # fallback：尝试各复权类型
        for adj in ["NONE", "QFQ", "HFQ"]:
            df = self._underlying_get_kline(code, kline_type, adjust=adj, count=1)
            if df is not None and not df.empty:
                return True
        return False

    def list_codes(self) -> List[str]:
        """列出所有股票代码（委托底层 repo）"""
        return self._underlying_repo.list_codes()

    # ────────── 股票基本信息（直接委托）──────────

    def get_stock(self, code: str) -> Optional[dict]:
        """获取股票基本信息（直接委托底层 repo）"""
        return self._underlying_repo.get_stock(code)

    def save_stock(self, stock: dict) -> int:
        """保存股票基本信息（直接委托底层 repo）"""
        return self._underlying_repo.save_stock(stock)

    # ────────── futu-api 实时拉取（走 DAG 引擎 + 底层回源）──────────

    def fetch_kline(
        self,
        code: str,
        kline_type: str = "K_DAY",
        start: Optional[str] = None,
        end: Optional[str] = None,
        adjust: str = "qfq",
        count: int = 1000,
    ) -> pd.DataFrame:
        """从 futu-api 拉取 K 线（优先 DAG，fallback 底层 repo）

        fetch_kline 语义是"强制回源"，但在 DAG 架构下，我们仍然优先
        使用 DAG 引擎的缓存（因为 DAG 本身有缓存机制）。如果需要强制刷新，
        应先 invalidate 再 get_kline。

        Args:
            code: 股票代码
            kline_type: K 线周期
            start: 开始日期
            end: 结束日期
            adjust: 复权类型
            count: 最大返回数量

        Returns:
            K 线 DataFrame
        """
        # 与 get_kline 类似，但优先级更高（P0）
        asset_id = self._build_asset_id(code, kline_type, adjust.upper())

        self._dag_engine.submit(asset_id, priority=AssetPriority.P0)
        ready = self._dag_engine.wait_for_asset(asset_id, timeout=self._wait_timeout)

        if ready:
            data = self._dag_engine.get_asset_data(asset_id)
            if data is not None:
                df = self._to_dataframe(data)
                df = self._apply_filters(df, start, end, count)
                return df

        # fallback
        fetch_method = getattr(self._underlying_repo, "fetch_kline", None)
        if callable(fetch_method):
            return fetch_method(code, kline_type, start, end, adjust, count)
        return pd.DataFrame()

    def fetch_and_cache_kline(
        self,
        code: str,
        kline_type: str = "K_DAY",
        start: Optional[str] = None,
        end: Optional[str] = None,
        adjust: str = "qfq",
        count: int = 1000,
    ) -> pd.DataFrame:
        """从 futu-api 拉取 K 线并写入缓存

        走 DAG 引擎流程，DAG 引擎内部的 KLineProvider 会处理缓存。

        Args:
            code: 股票代码
            kline_type: K 线周期
            start: 开始日期
            end: 结束日期
            adjust: 复权类型
            count: 最大返回数量

        Returns:
            K 线 DataFrame
        """
        # 先失效再提交，确保走回源路径
        asset_id = self._build_asset_id(code, kline_type, adjust.upper())
        try:
            self._dag_engine.invalidate(asset_id, cascade=False)
        except Exception:
            pass

        self._dag_engine.submit(asset_id, priority=AssetPriority.P0)
        ready = self._dag_engine.wait_for_asset(asset_id, timeout=self._wait_timeout)

        if ready:
            data = self._dag_engine.get_asset_data(asset_id)
            if data is not None:
                df = self._to_dataframe(data)
                df = self._apply_filters(df, start, end, count)
                return df

        # fallback 到底层 repo
        fetch_cache = getattr(self._underlying_repo, "fetch_and_cache_kline", None)
        if callable(fetch_cache):
            return fetch_cache(code, kline_type, start, end, adjust, count)
        return pd.DataFrame()

    def get_snapshot(self, codes: List[str]) -> pd.DataFrame:
        """获取实时行情快照（直接委托底层 repo，实时数据不走 DAG）"""
        snapshot = getattr(self._underlying_repo, "get_snapshot", None)
        if callable(snapshot):
            return snapshot(codes)
        return pd.DataFrame()

    def search_stock(self, keyword: str) -> pd.DataFrame:
        """搜索股票（直接委托底层 repo）"""
        search = getattr(self._underlying_repo, "search_stock", None)
        if callable(search):
            return search(keyword)
        return pd.DataFrame()

    def is_futu_available(self) -> bool:
        """检测 futu OpenD 是否可用（直接委托底层 repo）"""
        check = getattr(self._underlying_repo, "is_futu_available", None)
        if callable(check):
            return check()
        return False

    # ────────── 内部工具方法 ──────────

    @staticmethod
    def _build_asset_id(code: str, kline_type: str, adjust: str) -> str:
        """构造 K 线 asset_id

        Args:
            code: 股票代码
            kline_type: K 线周期
            adjust: 复权类型

        Returns:
            asset_id 字符串
        """
        adj = adjust.upper() if adjust else "NONE"
        return f"kline:{code}:{kline_type}:{adj}"

    @staticmethod
    def _to_dataframe(data: object) -> pd.DataFrame:
        """将数据转换为 DataFrame

        Args:
            data: 原始数据（可能是 DataFrame 或其他格式）

        Returns:
            pandas DataFrame
        """
        if isinstance(data, pd.DataFrame):
            return data
        if data is None:
            return pd.DataFrame()
        # 尝试从 list[dict] 等转换
        try:
            return pd.DataFrame(data)
        except Exception:
            return pd.DataFrame()

    @staticmethod
    def _apply_filters(
        df: pd.DataFrame,
        start: Optional[str] = None,
        end: Optional[str] = None,
        count: int = 0,
    ) -> pd.DataFrame:
        """对 DataFrame 应用 start / end / count 过滤

        Args:
            df: 原始 DataFrame
            start: 开始日期
            end: 结束日期
            count: 返回最近 N 条（0 = 不限）

        Returns:
            过滤后的 DataFrame
        """
        if df is None or df.empty:
            return pd.DataFrame()

        result = df.copy()

        if start and "time_key" in result.columns:
            result = result[result["time_key"] >= start]
        if end and "time_key" in result.columns:
            result = result[result["time_key"] <= end]

        if count > 0 and len(result) > count:
            result = result.tail(count).reset_index(drop=True)

        return result

    def _underlying_get_kline(
        self,
        code: str,
        kline_type: str = "K_DAY",
        start: Optional[str] = None,
        end: Optional[str] = None,
        adjust: str = "NONE",
        count: int = 0,
    ) -> pd.DataFrame:
        """调用底层 repo 的 get_kline（fallback 路径）"""
        get_kline = getattr(self._underlying_repo, "get_kline", None)
        if callable(get_kline):
            return get_kline(code, kline_type, start, end, adjust, count)
        return pd.DataFrame()

    # ────────── 属性 ──────────

    @property
    def dag_engine(self) -> DAGEngineImpl:
        """DAG 引擎实例（只读）"""
        return self._dag_engine

    @property
    def underlying_repo(self) -> object:
        """底层 MarketDataRepository 实例（只读）"""
        return self._underlying_repo
