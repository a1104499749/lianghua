"""
富途 OpenAPI 客户端（v2.7 DDD infrastructure/market_data/futu_client.py）

- 连接管理（懒加载 + TCP 预检）
- 请求限流（最小间隔 0.1s）
- 数据转换（统一为 pandas DataFrame）
- 自动重试（@futu_retry tenacity 装饰器）

v2 plan §2.3: market_data 边界上下文的外部服务适配器。
依赖 shared.infrastructure.retry 提供重试。
"""
import time
import logging
from datetime import datetime, timedelta
from functools import wraps
from typing import Optional, Tuple, List
import pandas as pd

# DDD 路径统一
from shared.infrastructure.retry import futu_retry

logger = logging.getLogger(__name__)


class FutuClient:
    """富途 OpenAPI 客户端（v3.6 严格 DDD 重构）

    职责：纯 SDK 薄壳 — 连接管理 + 数据转换。

    v3.6 重构（按用户标准：无妥协/无补丁/无向后兼容/代码优雅）：
    - 公开方法：is_opend_available()（TCP 探测 + 5s 缓存）
    - 内部组件（composition 持有，不再散落字段）：
      - FutuRateLimiter（30s/60次令牌桶）
      - OpendState（5s TCP 可用性缓存）
    - 公开方法：get_history_kl_quota 返回 (bool, (used, remain, detail)) tuple（v3.7）
    - 公开方法：get_history_kline 自动分页
    - 公开方法：get_cur_kline 实时 K 线
    - 公开方法：get_market_snapshot 实时快照
    - 公开方法：search_stock 搜索股票
    """

    def __init__(self, host: str = "127.0.0.1", port: int = 11111):
        self.host = host
        self.port = port
        self._quote_ctx = None
        # 内部组件（composition 持有，不再散落字段）
        from .futu_opend_state import OpendState
        from .futu_rate_limiter import FutuRateLimiter
        self._opend_state = OpendState()
        self._rate_limiter = FutuRateLimiter()

    def _acquire_rate_limit(self) -> None:
        """futu 限流（30s/60次令牌桶，超限 sleep 等最老请求出窗）

        仅供内部 SDK 调用使用，业务层无需感知。
        """
        self._rate_limiter.acquire()

    def is_opend_available(self) -> bool:
        """OpenD 是否可用（TCP 探测 + 5s 缓存）

        公开方法：仓储层通过此方法判断是否能回源 futu-api。
        实现：委托给 OpendState 组件（5s TTL）。
        """
        from .futu_opend_state import check_opend_tcp
        if self._opend_state.is_fresh():
            return self._opend_state.is_available_now()
        available = check_opend_tcp(self.host, self.port)
        self._opend_state.update(available)
        return available

    def _get_ctx(self):
        """获取行情上下文（懒加载，OpenD 不可用时快速失败）"""
        if self._quote_ctx is None:
            if not self.is_opend_available():
                raise ConnectionError(
                    f"富途 OpenD 未运行或无法连接 ({self.host}:{self.port})，"
                    f"请先启动 OpenD 后再使用行情相关功能"
                )
            from futu import OpenQuoteContext
            self._quote_ctx = OpenQuoteContext(host=self.host, port=self.port)
            logger.info(f"Connected to Futu OpenD at {self.host}:{self.port}")
        return self._quote_ctx

    def normalize_code(self, code: str) -> str:
        """
        标准化股票代码格式（添加市场前缀）
        - 已有前缀（如 SZ.002594）：直接返回
        - 6位数字且以6开头（沪市）：返回 SH.代码
        - 6位数字且以0或3开头（深市）：返回 SZ.代码
        - 5位数字（港股）：返回 HK.代码
        - 其他（美股等）：返回 US.代码
        """
        code = str(code).strip()
        if '.' in code:
            # 已有市场前缀
            return code
        if len(code) == 6 and code.isdigit():
            # A股：沪市(6开头)或深市(0/3开头)
            if code.startswith('6'):
                return f'SH.{code}'
            else:
                return f'SZ.{code}'
        elif len(code) == 5 and code.isdigit():
            # 港股
            return f'HK.{code}'
        else:
            # 美股或其他
            return f'US.{code.upper()}'

    def close(self):
        """关闭连接"""
        if self._quote_ctx:
            self._quote_ctx.close()
            self._quote_ctx = None
            logger.info("Futu connection closed")

    @futu_retry(max_attempts=3, min_wait=1.0, max_wait=10.0)
    def get_history_kline(
        self,
        code: str,
        start: str = None,
        end: str = None,
        ktype: str = "K_DAY",
        autype: str = "qfq",
        max_count: int = 1000,
        total_max_count: int = 5000,
    ) -> Tuple[bool, pd.DataFrame]:
        """
        获取历史K线数据

        Args:
            code: 股票代码 (如 "SH.601138" 或 "002594")
            start: 开始日期 "YYYY-MM-DD"
            end: 结束日期 "YYYY-MM-DD"
            ktype: K线类型 K_1M/K_5M/K_15M/K_30M/K_60M/K_DAY/K_WEEK/K_MON
            autype: 复权类型 qfq/hfq/none
            max_count: 每页最大返回数量
            total_max_count: 总共最大返回数量（防止 1 分钟线一次性拉 5 万条）

        Returns:
            (成功标志, DataFrame)
        """
        # 标准化股票代码格式
        code = self.normalize_code(code)
        
        self._acquire_rate_limit()
        ctx = self._get_ctx()

        from futu import KLType, AuType, RET_OK

        # Build kl_map safely — skip types not available in current Futu SDK
        _kl_candidates = [
            "K_1M", "K_3M", "K_5M", "K_10M", "K_15M", "K_30M",
            "K_60M", "K_120M", "K_DAY", "K_WEEK", "K_MON",
            "K_QUARTER", "K_YEAR",
        ]
        kl_map = {k: getattr(KLType, k) for k in _kl_candidates if hasattr(KLType, k)}
        au_map = {"qfq": AuType.QFQ, "hfq": AuType.HFQ, "none": AuType.NONE}

        kl_type = kl_map.get(ktype, KLType.K_DAY)
        au_type = au_map.get(autype, AuType.QFQ)

        all_data = []
        page_req_key = None
        max_pages = 50  # safety limit to prevent infinite pagination
        page_count = 0
        total_count = 0

        while page_count < max_pages:
            page_count += 1
            if page_req_key:
                ret, data, page_req_key = ctx.request_history_kline(
                    code, start=start, end=end,
                    ktype=kl_type, autype=au_type, max_count=max_count,
                    page_req_key=page_req_key
                )
            else:
                ret, data, page_req_key = ctx.request_history_kline(
                    code, start=start, end=end,
                    ktype=kl_type, autype=au_type, max_count=max_count
                )

            if ret != RET_OK:
                logger.error(f"Failed to get kline for {code}: {data}")
                return False, pd.DataFrame()

            if not data.empty:
                all_data.append(data)
                total_count += len(data)

            if not page_req_key or total_count >= total_max_count:
                break

        if page_count >= max_pages:
            logger.warning(f"Pagination hit max_pages={max_pages} for {code} {ktype}")

        # 合并所有页数据并截断到 total_max_count
        if all_data:
            result = pd.concat(all_data, ignore_index=True) if len(all_data) > 1 else all_data[0]
            if len(result) > total_max_count:
                result = result.iloc[:total_max_count].copy()
            logger.info(f"Fetched {len(result)} {ktype} bars for {code} ({page_count} pages)")
            return True, result
        else:
            logger.warning(f"No data returned for {code} {ktype}")
            return True, pd.DataFrame()

    def get_latest_bar(
        self,
        code: str,
        ktype: str = "K_DAY",
        autype: str = "qfq"
    ) -> Tuple[bool, pd.DataFrame]:
        """
        获取最新一根K线（包括今日未收盘的数据）。
        
        request_history_kline 在交易时段可能不包含今日数据，
        此方法通过 request_history_kline 请求今日当天的数据来补充。
        对于已收盘的市场，返回的就是今日收盘数据；
        对于未收盘的市场，返回的是当前实时K线。
        
        Args:
            code: 股票代码
            ktype: K线类型
            autype: 复权类型
        
        Returns:
            (成功标志, DataFrame)
        """
        today = datetime.now().strftime('%Y-%m-%d')
        return self.get_history_kline(code, start=today, end=today, ktype=ktype, autype=autype, max_count=1)

    def get_history_kl_quota(
        self, get_detail: bool = False
    ) -> Tuple[bool, Tuple[int, int, list]]:
        """获取历史 K 线额度（官方 API）

        Returns:
            (成功标志, (used_quota, remain_quota, detail_list))
            - 当 get_detail=False 时，detail_list 为 []
            - 当 get_detail=True 时，detail_list 含已请求的股票代码列表

        v3.7 修复（RFC-0002）：原 v3.6 只处理 DataFrame，但 SDK 在 get_detail=False
        时返回 tuple (used, remain, [])。原版"兜底"把 tuple 当 DataFrame 用，
        触发 AttributeError，导致上游 futu_quota 误判"额度不足"。

        修复后：统一返回 Tuple[bool, Tuple[int, int, list]]，与 futu_quota 期望对齐。

        Args:
            get_detail: 是否返回详细股票列表（一般不需，我们用 FutuDedup 自己维护）
        """
        self._acquire_rate_limit()
        ctx = self._get_ctx()
        from futu import RET_OK

        ret, data = ctx.get_history_kl_quota(get_detail=get_detail)
        if ret != RET_OK or data is None:
            logger.warning(f"Failed to get history kl quota: ret={ret} data={data!r}")
            return False, (0, 0, [])

        # 情况 1: DataFrame（get_detail=True 或新 SDK）
        if isinstance(data, pd.DataFrame):
            if len(data) > 0 and "remain_quota" in data.columns:
                used = int(data["used_quota"].iloc[0]) if "used_quota" in data.columns else 0
                remain = int(data["remain_quota"].iloc[0])
                detail_raw = data["detail_list"].iloc[0] if "detail_list" in data.columns else None
                detail = list(detail_raw) if detail_raw else []
            else:
                used, remain, detail = 0, 0, []
            logger.info(f"History KL quota (DataFrame): used={used} remain={remain}")
            return True, (used, remain, detail)

        # 情况 2: tuple（get_detail=False 时的常见返回）
        # 实际形态：(used: int, remain: int, detail_list: list)
        if isinstance(data, tuple) and len(data) == 3:
            used_raw, remain_raw, detail_raw = data
            used = int(used_raw) if used_raw is not None else 0
            remain = int(remain_raw) if remain_raw is not None else 0
            detail = list(detail_raw) if detail_raw else []
            logger.info(f"History KL quota (tuple): used={used} remain={remain}")
            return True, (used, remain, detail)

        # 情况 3: 未知类型（不抛异常，返回空 tuple 让上游处理）
        logger.warning(
            f"Unexpected quota data type: {type(data).__name__}, value: {data!r}"
        )
        return False, (0, 0, [])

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
        # 标准化股票代码格式
        code = self.normalize_code(code)
        
        self._acquire_rate_limit()
        ctx = self._get_ctx()

        from futu import KLType, AuType, RET_OK

        _kl_candidates = [
            "K_1M", "K_3M", "K_5M", "K_10M", "K_15M", "K_30M",
            "K_60M", "K_120M", "K_DAY", "K_WEEK", "K_MON",
            "K_QUARTER", "K_YEAR",
        ]
        kl_map = {k: getattr(KLType, k) for k in _kl_candidates if hasattr(KLType, k)}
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

    @futu_retry(max_attempts=3, min_wait=1.0, max_wait=10.0)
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
        # 标准化股票代码格式
        code = self.normalize_code(code)
        
        self._acquire_rate_limit()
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
        # 标准化股票代码格式
        code = self.normalize_code(code)
        
        self._acquire_rate_limit()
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
        self._acquire_rate_limit()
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
        self._acquire_rate_limit()
        ctx = self._get_ctx()
        from futu import RET_OK, SortField

        ret, data = ctx.get_plate_stock(plate_code, sort_field=SortField.VOLUME, ascend=False)
        if ret == RET_OK:
            return True, data
        else:
            logger.error(f"Failed to get plate stock for {plate_code}: {data}")
            return False, pd.DataFrame()

    @futu_retry(max_attempts=3, min_wait=1.0, max_wait=10.0)
    def get_market_snapshot(self, code_list: list) -> Tuple[bool, pd.DataFrame]:
        """
        获取市场快照（实时行情）

        Args:
            code_list: 股票代码列表，如 ["SH.601138", "SZ.002594"] 或 ["002594", "600905"]
        Returns:
            (成功标志, DataFrame)
        """
        # 标准化股票代码格式
        normalized_codes = [self.normalize_code(code) for code in code_list]
        
        self._acquire_rate_limit()
        ctx = self._get_ctx()
        from futu import RET_OK

        ret, data = ctx.get_market_snapshot(normalized_codes)
        if ret == RET_OK:
            logger.info(f"Got market snapshot for {len(code_list)} stocks")
            return True, data
        else:
            logger.error(f"Failed to get market snapshot: {data}")
            return False, pd.DataFrame()

    def search_stock(self, keyword: str) -> Tuple[bool, pd.DataFrame]:
        """
        搜索股票 - 通过生成可能的代码并查询快照来实现
        参考 C# StockQueryService.QueryFromFutuApiAsync:
        1. 生成可能的股票代码
        2. 逐个查询 get_market_snapshot（避免一个无效代码导致整个请求失败）
        3. 过滤掉无效结果（名称为空或与搜索词相同）

        Args:
            keyword: 搜索关键词（股票代码或名称的一部分）
        Returns:
            (成功标志, DataFrame 包含 code, name, last_price, market)
        """
        possible_codes = self._generate_possible_codes(keyword)
        if not possible_codes:
            logger.warning(f"No possible codes generated for keyword: {keyword}")
            return False, pd.DataFrame()

        try:
            from futu import RET_OK

            results = []
            seen_codes = set()

            # 逐个查询，避免一个无效代码导致整个请求失败
            for code in possible_codes:
                self._acquire_rate_limit()
                ctx = self._get_ctx()
                ret, snapshot = ctx.get_market_snapshot([code])
                if ret != RET_OK:
                    logger.debug(f"Failed to get snapshot for {code}: {snapshot}")
                    continue

                for _, row in snapshot.iterrows():
                    name = str(row.get('name', '')).strip()
                    actual_code = str(row.get('code', '')).strip()
                    # 跳过无效结果
                    if not name or name == keyword or not actual_code or actual_code in seen_codes:
                        continue
                    seen_codes.add(actual_code)
                    market = self._parse_market(actual_code)
                    last_price = float(row.get('last_price', 0))
                    prev_close = float(row.get('prev_close_price', last_price))
                    change_rate = (
                        ((last_price - prev_close) / prev_close * 100)
                        if prev_close > 0 else 0.0
                    )
                    results.append({
                        'code': actual_code,
                        'name': name,
                        'last_price': last_price,
                        'market': market,
                        'change_rate': change_rate,
                    })

            if results:
                logger.info(f"Search '{keyword}': found {len(results)} results")
            else:
                logger.info(f"Search '{keyword}': no valid results from {len(possible_codes)} codes")
            return bool(results), pd.DataFrame(results) if results else pd.DataFrame()

        except ImportError:
            logger.warning("futu module not installed, search_stock unavailable")
            return False, pd.DataFrame()
        except Exception as e:
            logger.error(f"search_stock error for '{keyword}': {e}")
            return False, pd.DataFrame()

    def _parse_market(self, code: str) -> str:
        """
        从股票代码解析市场
        参考 C# StockQueryService.ParseMarket
        """
        if code.startswith('SH.'):
            return 'SH'
        elif code.startswith('SZ.'):
            return 'SZ'
        elif code.startswith('HK.'):
            return 'HK'
        elif code.startswith('US.'):
            return 'US'
        return 'SH'

    def _generate_possible_codes(self, input_str: str) -> list:
        """
        根据输入生成可能的股票代码列表
        参考 C# StockQueryService.GeneratePossibleStockCodes:
        - 带市场前缀: 直接返回
        - 纯数字1-6位: SH/SZ，5位额外加HK
        - 非纯数字: US
        """
        codes = []
        input_str = input_str.strip()

        if not input_str:
            return codes

        # 如果已经带市场前缀
        if input_str.startswith(('SH.', 'SZ.', 'HK.', 'US.')):
            codes.append(input_str.upper())
            return codes

        # 纯数字：A股/港股代码
        if input_str.isdigit():
            if len(input_str) >= 1 and len(input_str) <= 6:
                # A股：沪市和深市
                codes.append(f'SH.{input_str}')
                codes.append(f'SZ.{input_str}')
                # 5位数字可能是港股
                if len(input_str) == 5:
                    codes.append(f'HK.{input_str}')
        else:
            # 非纯数字：可能是美股代码（如 AAPL、TSLA）
            codes.append(f'US.{input_str.upper()}')

        return codes

    def get_stock_basicinfo(self, market: str, stock_type: str, code_list: list = None) -> Tuple[bool, pd.DataFrame]:
        """获取股票基本信息"""
        # 标准化股票代码格式
        if code_list:
            code_list = [self.normalize_code(code) for code in code_list]
        
        self._acquire_rate_limit()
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

    @futu_retry(max_attempts=3, min_wait=1.0, max_wait=10.0)
    def get_financials_statements(
        self, code: str, statement_type: int = 1,
        financial_type: int = None, currency_code: str = None,
        num: int = 50
    ) -> Tuple[bool, dict]:
        """获取财务报表
        Args:
            code: 股票代码
            statement_type: 1=利润表, 2=资产负债表, 3=现金流量表, 4=关键指标
            financial_type: 财报类型（10=单季报+年报, 11=累计季报）
            currency_code: 币种代码（CNY/USD/HKD），None=原始货币
            num: 每页返回数量（1~50）
        Returns:
            (成功标志, 字典含 structure_list/report_list/next_key)
        """
        # 标准化股票代码格式
        code = self.normalize_code(code)
        
        try:
            self._acquire_rate_limit()
            ctx = self._get_ctx()
            from futu import RET_OK

            kwargs = {
                "statement_type": statement_type,
                "num": num,
            }
            if financial_type is not None:
                kwargs["financial_type"] = financial_type
            if currency_code is not None:
                kwargs["currency_code"] = currency_code

            ret, data = ctx.get_financials_statements(code, **kwargs)
            if ret == RET_OK:
                logger.info(f"get_financials_statements OK for {code}, type={statement_type}")
                return True, data
            logger.error(f"get_financials_statements failed: {data}")
            return False, {}
        except Exception as e:
            logger.error(f"get_financials_statements error: {e}")
            return False, {}

    @futu_retry(max_attempts=3, min_wait=1.0, max_wait=10.0)
    def get_company_profile_api(self, code: str) -> Tuple[bool, dict]:
        """获取公司概况
        Args:
            code: 股票代码
        Returns:
            (成功标志, 公司概况字典)
        """
        # 标准化股票代码格式
        code = self.normalize_code(code)
        
        try:
            self._acquire_rate_limit()
            ctx = self._get_ctx()
            from futu import RET_OK

            ret, data = ctx.get_company_profile(code)
            if ret == RET_OK and data is not None and not (hasattr(data, 'empty') and data.empty):
                profile = {}
                if hasattr(data, 'iterrows'):
                    # data is a DataFrame with columns: name, value, field_type
                    for _, row in data.iterrows():
                        field_name = str(row.get('name', '')).strip()
                        field_value = row.get('value', '')
                        if field_name and field_value:
                            profile[field_name] = str(field_value)
                    profile['raw_json'] = data.to_json(orient='records', force_ascii=False)
                elif isinstance(data, dict):
                    profile = data
                    profile['raw_json'] = str(data)

                # 映射到标准字段
                mapped = {
                    'name': profile.get('公司名称', profile.get('name', '')),
                    'market': profile.get('市场', profile.get('market', '')),
                    'industry': profile.get('行业', profile.get('industry', '')),
                    'sector': profile.get('板块', profile.get('sector', '')),
                    'description': profile.get('公司简介', profile.get('description', '')),
                    'website': profile.get('公司网站', profile.get('website', '')),
                    'employees': None,
                    'ipo_date': profile.get('上市日期', profile.get('ipo_date', '')),
                    'market_cap': None,
                    'shares_outstanding': None,
                    'raw_json': profile.get('raw_json', ''),
                }
                # 尝试解析数字字段
                try:
                    emp_str = profile.get('员工人数', '')
                    if emp_str:
                        mapped['employees'] = int(float(str(emp_str).replace(',', '')))
                except (ValueError, TypeError):
                    pass
                try:
                    mc_str = profile.get('总市值', '')
                    if mc_str:
                        mapped['market_cap'] = float(str(mc_str).replace(',', ''))
                except (ValueError, TypeError):
                    pass
                try:
                    so_str = profile.get('总股本', '')
                    if so_str:
                        mapped['shares_outstanding'] = float(str(so_str).replace(',', ''))
                except (ValueError, TypeError):
                    pass
                return True, mapped
            logger.error(f"get_company_profile failed: {data}")
            return False, {}
        except Exception as e:
            logger.error(f"get_company_profile error: {e}")
            return False, {}
