"""
富途 API 客户端封装
- 连接管理
- 请求限流
- 数据转换
"""
import time
import logging
from datetime import datetime, timedelta
from typing import Optional, Tuple, List
import pandas as pd

logger = logging.getLogger(__name__)


class FutuClient:
    """富途 OpenAPI 客户端"""

    def __init__(self, host: str = "127.0.0.1", port: int = 11111):
        self.host = host
        self.port = port
        self._quote_ctx = None
        self._last_request_time = 0
        self._min_interval = 0.1  # 最小请求间隔(秒)

    def _get_ctx(self):
        """获取行情上下文（懒加载）"""
        if self._quote_ctx is None:
            from futu import OpenQuoteContext
            self._quote_ctx = OpenQuoteContext(host=self.host, port=self.port)
            logger.info(f"Connected to Futu OpenD at {self.host}:{self.port}")
        return self._quote_ctx

    def _rate_limit(self):
        """请求限流"""
        now = time.time()
        elapsed = now - self._last_request_time
        if elapsed < self._min_interval:
            time.sleep(self._min_interval - elapsed)
        self._last_request_time = time.time()

    def close(self):
        """关闭连接"""
        if self._quote_ctx:
            self._quote_ctx.close()
            self._quote_ctx = None
            logger.info("Futu connection closed")

    def get_history_kline(
        self,
        code: str,
        start: str = None,
        end: str = None,
        ktype: str = "K_DAY",
        autype: str = "qfq",
        max_count: int = 1000
    ) -> Tuple[bool, pd.DataFrame]:
        """
        获取历史K线数据

        Args:
            code: 股票代码 (如 "SH.601138")
            start: 开始日期 "YYYY-MM-DD"
            end: 结束日期 "YYYY-MM-DD"
            ktype: K线类型 K_1M/K_5M/K_15M/K_30M/K_60M/K_DAY/K_WEEK/K_MON
            autype: 复权类型 qfq/hfq/none
            max_count: 最大返回数量

        Returns:
            (成功标志, DataFrame)
        """
        self._rate_limit()
        ctx = self._get_ctx()

        from futu import KLType, AuType, RET_OK

        kl_map = {
            "K_1M": KLType.K_1M, "K_5M": KLType.K_5M,
            "K_15M": KLType.K_15M, "K_30M": KLType.K_30M,
            "K_60M": KLType.K_60M, "K_DAY": KLType.K_DAY,
            "K_WEEK": KLType.K_WEEK, "K_MON": KLType.K_MON,
        }
        au_map = {"qfq": AuType.QFQ, "hfq": AuType.HFQ, "none": AuType.NONE}

        kl_type = kl_map.get(ktype, KLType.K_DAY)
        au_type = au_map.get(autype, AuType.QFQ)

        ret, data, _ = ctx.request_history_kline(
            code, start=start, end=end,
            ktype=kl_type, autype=au_type, max_count=max_count
        )

        if ret == RET_OK:
            logger.info(f"Fetched {len(data)} {ktype} bars for {code}")
            return True, data
        else:
            logger.error(f"Failed to get kline for {code}: {data}")
            return False, pd.DataFrame()

    def get_cur_kline(
        self,
        code: str,
        num: int = 100,
        ktype: str = "K_DAY",
        autype: str = "qfq"
    ) -> Tuple[bool, pd.DataFrame]:
        """
        获取最近N根K线

        Args:
            code: 股票代码
            num: K线数量 (最大1000)
            ktype: K线类型
            autype: 复权类型
        """
        self._rate_limit()
        ctx = self._get_ctx()

        from futu import KLType, AuType, RET_OK

        kl_map = {
            "K_1M": KLType.K_1M, "K_5M": KLType.K_5M,
            "K_15M": KLType.K_15M, "K_30M": KLType.K_30M,
            "K_60M": KLType.K_60M, "K_DAY": KLType.K_DAY,
            "K_WEEK": KLType.K_WEEK, "K_MON": KLType.K_MON,
        }
        au_map = {"qfq": AuType.QFQ, "hfq": AuType.HFQ, "none": AuType.NONE}

        kl_type = kl_map.get(ktype, KLType.K_DAY)
        au_type = au_map.get(autype, AuType.QFQ)

        ret, data = ctx.get_cur_kline(code, num, kl_type, autype=au_type)

        if ret == RET_OK:
            logger.info(f"Fetched {len(data)} current {ktype} bars for {code}")
            return True, data
        else:
            logger.error(f"Failed to get cur kline for {code}: {data}")
            return False, pd.DataFrame()

    def get_capital_flow(
        self,
        code: str,
        period_type: str = "DAY",
        start: str = None,
        end: str = None
    ) -> Tuple[bool, pd.DataFrame]:
        """
        获取资金流向

        Args:
            code: 股票代码
            period_type: INTRADAY/DAY/WEEK/MONTH
            start: 开始日期
            end: 结束日期
        """
        self._rate_limit()
        ctx = self._get_ctx()

        from futu import PeriodType, RET_OK

        pt_map = {
            "INTRADAY": PeriodType.INTRADAY,
            "DAY": PeriodType.DAY,
            "WEEK": PeriodType.WEEK,
            "MONTH": PeriodType.MONTH,
        }
        pt = pt_map.get(period_type, PeriodType.DAY)

        ret, data = ctx.get_capital_flow(code, period_type=pt, start=start, end=end)

        if ret == RET_OK:
            logger.info(f"Fetched {len(data)} capital flow records for {code}")
            return True, data
        else:
            logger.error(f"Failed to get capital flow for {code}: {data}")
            return False, pd.DataFrame()

    def get_capital_distribution(self, code: str) -> Tuple[bool, pd.DataFrame]:
        """获取资金分布（当前快照）"""
        self._rate_limit()
        ctx = self._get_ctx()
        from futu import RET_OK

        ret, data = ctx.get_capital_distribution(code)
        if ret == RET_OK:
            return True, data
        else:
            logger.error(f"Failed to get capital distribution for {code}: {data}")
            return False, pd.DataFrame()

    def get_owner_plate(self, code_list: list) -> Tuple[bool, pd.DataFrame]:
        """获取股票所属板块"""
        self._rate_limit()
        ctx = self._get_ctx()
        from futu import RET_OK

        ret, data = ctx.get_owner_plate(code_list)
        if ret == RET_OK:
            return True, data
        else:
            logger.error(f"Failed to get owner plate: {data}")
            return False, pd.DataFrame()

    def get_plate_stock(self, plate_code: str) -> Tuple[bool, pd.DataFrame]:
        """获取板块内股票列表"""
        self._rate_limit()
        ctx = self._get_ctx()
        from futu import RET_OK, SortField

        ret, data = ctx.get_plate_stock(plate_code, sort_field=SortField.VOLUME, ascend=False)
        if ret == RET_OK:
            return True, data
        else:
            logger.error(f"Failed to get plate stock for {plate_code}: {data}")
            return False, pd.DataFrame()

    def get_stock_basicinfo(self, market: str, stock_type: str, code_list: list = None) -> Tuple[bool, pd.DataFrame]:
        """获取股票基本信息"""
        self._rate_limit()
        ctx = self._get_ctx()
        from futu import RET_OK, Market, SecurityType

        mkt_map = {"HK": Market.HK, "US": Market.US, "SH": Market.SH, "SZ": Market.SZ}
        st_map = {"STOCK": SecurityType.STOCK, "ETF": SecurityType.ETF, "IDX": SecurityType.IDX}

        mkt = mkt_map.get(market, Market.SH)
        st = st_map.get(stock_type, SecurityType.STOCK)

        ret, data = ctx.get_stock_basicinfo(mkt, st, code_list=code_list)
        if ret == RET_OK:
            return True, data
        else:
            return False, pd.DataFrame()
