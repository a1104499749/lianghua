"""
基本面因子模块（待实现）

这些因子需要 Phase 4 的基本面数据支持（财务报表、估值数据等）。
当前仅创建占位类，在数据就绪前调用 calculate() 会抛出 NotImplementedError。
"""

import pandas as pd

from .base import BaseFactor


class _FundamentalFactorBase(BaseFactor):
    """基本面因子基类

    提供统一的 raise-not-implemented 行为。
    Phase 4 数据源就绪后，子类只需覆写 calculate 方法。
    """

    def calculate(self, df: pd.DataFrame) -> pd.Series:
        """计算因子值

        Raises:
            NotImplementedError: 需要 Phase 4 基本面数据支持
        """
        raise NotImplementedError(
            f"因子 '{self.get_name()}' 需要 Phase 4 基本面数据支持，当前不可用。"
        )


class PEFactor(_FundamentalFactorBase):
    """市盈率因子

    计算公式: PE = 股价 / 每股收益
    经济学含义: 衡量每单位盈利的市场价格，PE 越低通常表示越便宜。
    """

    def get_name(self) -> str:
        return "pe"

    def get_category(self) -> str:
        return "fundamental"

    def get_description(self) -> str:
        return "市盈率(PE) = 股价 / 每股收益，越低越便宜"


class PBFactor(_FundamentalFactorBase):
    """市净率因子

    计算公式: PB = 股价 / 每股净资产
    经济学含义: 衡量每单位净资产的市场价格，PB < 1 表示可能被低估。
    """

    def get_name(self) -> str:
        return "pb"

    def get_category(self) -> str:
        return "fundamental"

    def get_description(self) -> str:
        return "市净率(PB) = 股价 / 每股净资产，PB<1可能被低估"


class PSFactor(_FundamentalFactorBase):
    """市销率因子

    计算公式: PS = 市值 / 营业收入
    经济学含义: 衡量每单位营收的市场估值，适用于亏损或微利企业。
    """

    def get_name(self) -> str:
        return "ps"

    def get_category(self) -> str:
        return "fundamental"

    def get_description(self) -> str:
        return "市销率(PS) = 市值 / 营业收入，适用于亏损企业估值"


class ROEFactor(_FundamentalFactorBase):
    """净资产收益率因子

    计算公式: ROE = 净利润 / 净资产
    经济学含义: 衡量公司运用股东资本的盈利能力，ROE 越高越好。
    """

    def get_name(self) -> str:
        return "roe"

    def get_category(self) -> str:
        return "fundamental"

    def get_description(self) -> str:
        return "净资产收益率(ROE) = 净利润 / 净资产，越高越好"


class ROAFactor(_FundamentalFactorBase):
    """总资产收益率因子

    计算公式: ROA = 净利润 / 总资产
    经济学含义: 衡量公司运用全部资产的盈利能力。
    """

    def get_name(self) -> str:
        return "roa"

    def get_category(self) -> str:
        return "fundamental"

    def get_description(self) -> str:
        return "总资产收益率(ROA) = 净利润 / 总资产"


class RevenueGrowthFactor(_FundamentalFactorBase):
    """营收增长率因子

    计算公式: revenue_growth = (本期营收 - 上期营收) / 上期营收
    经济学含义: 衡量公司营收的增长速度，高增长通常给予更高估值。
    """

    def get_name(self) -> str:
        return "revenue_growth"

    def get_category(self) -> str:
        return "fundamental"

    def get_description(self) -> str:
        return "营收同比增长率，高增长通常给予更高估值"


class ProfitGrowthFactor(_FundamentalFactorBase):
    """利润增长率因子

    计算公式: profit_growth = (本期净利润 - 上期净利润) / 上期净利润
    经济学含义: 衡量公司净利润的增长速度，是价值投资的重要参考。
    """

    def get_name(self) -> str:
        return "profit_growth"

    def get_category(self) -> str:
        return "fundamental"

    def get_description(self) -> str:
        return "净利润同比增长率，价值投资的重要参考指标"


class DividendYieldFactor(_FundamentalFactorBase):
    """股息率因子

    计算公式: dividend_yield = 每股股息 / 股价
    经济学含义: 衡量股东获得的现金回报率，高股息率适合稳健型投资者。
    """

    def get_name(self) -> str:
        return "dividend_yield"

    def get_category(self) -> str:
        return "fundamental"

    def get_description(self) -> str:
        return "股息率 = 每股股息 / 股价，高股息率适合稳健投资者"
