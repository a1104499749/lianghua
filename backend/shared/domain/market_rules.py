"""
shared.domain.market_rules — A股交易规则值对象（DDD Shared Kernel）

由 v2.8 DDD 重构从 domains/market_data/services.py 提取到 shared kernel。
依据：00-project-overview.md 全局硬约束 #4
> domain service 不可跨领域直接调用

- BoardType: 板块类型枚举（主板/创业板/科创板/北交所/ST）
- MarketRules: A股交易规则值对象（佣金/印花税/过户费/手数/涨跌幅）

**特性**：
- 纯值对象，无 infrastructure / repository 依赖
- @dataclass(frozen=True) 不可变
- 跨 3 个领域复用：market_data / backtest / portfolio
- 多领域依赖 → 抽到 shared kernel（DDD 标准做法）

**使用方式**：
    from shared.domain.market_rules import MarketRules, BoardType
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class BoardType(Enum):
    """板块类型"""
    MAIN = "main"
    GEM = "gem"        # 创业板
    STAR = "star"      # 科创板
    BSE = "bse"        # 北交所
    ST = "st"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class MarketRules:
    """A股交易规则值对象（DDD Shared Kernel）

    提供 A 股交易的基础规则常量与计算方法：
    - 佣金费率（万3，最低 5 元）
    - 印花税率（千1，仅卖出）
    - 过户费率（十万分1，仅沪市）
    - 整手股数（100）
    - 各板块涨跌幅限制

    约束：
    - 不可变（frozen=True）
    - 纯计算，无外部依赖
    - 多领域共享：market_data / backtest / portfolio
    """
    COMMISSION_RATE: float = 0.0003
    COMMISSION_MIN: float = 5.0
    STAMP_TAX_RATE: float = 0.001
    TRANSFER_FEE_RATE: float = 0.00001
    LOT_SIZE: int = 100

    LIMIT_RATES = {
        BoardType.MAIN: 0.10,
        BoardType.GEM: 0.20,
        BoardType.STAR: 0.20,
        BoardType.BSE: 0.30,
        BoardType.ST: 0.05,
        BoardType.UNKNOWN: 0.10,
    }

    @staticmethod
    def get_board_type(code: str, name: str = "") -> BoardType:
        pure = code.split(".")[-1] if "." in code else code
        if name and ("ST" in name.upper() or "*ST" in name.upper()):
            return BoardType.ST
        if pure.startswith(("688", "689")):
            return BoardType.STAR
        if pure.startswith(("300", "301")):
            return BoardType.GEM
        if pure.startswith(("600", "601", "603", "605", "000", "001", "002", "003")):
            return BoardType.MAIN
        if pure.startswith(("8", "4")):
            return BoardType.BSE
        return BoardType.UNKNOWN

    @staticmethod
    def get_limit_rate(code: str, name: str = "") -> float:
        board = MarketRules.get_board_type(code, name)
        return MarketRules.LIMIT_RATES.get(board, 0.10)

    @staticmethod
    def calc_lot_shares(amount: float, price: float, side: str) -> int:
        """整手计算：买入按手数对齐，卖出可零股"""
        if price <= 0 or amount <= 0:
            return 0
        raw_shares = int(amount / price)
        if side.lower() == "buy":
            return (raw_shares // MarketRules.LOT_SIZE) * MarketRules.LOT_SIZE
        return raw_shares

    @staticmethod
    def is_shanghai(code: str) -> bool:
        pure = code.split(".")[-1] if "." in code else code
        return pure.startswith(("600", "601", "603", "605", "688"))

    @staticmethod
    def calc_buy_cost(price: float, shares: int, code: str = "") -> dict:
        """买入成本 = 佣金(万3，最低5) + 过户费(仅沪市，十万分1)"""
        turnover = price * shares
        commission = max(turnover * MarketRules.COMMISSION_RATE, MarketRules.COMMISSION_MIN)
        transfer_fee = 0.0
        if code and MarketRules.is_shanghai(code):
            transfer_fee = turnover * MarketRules.TRANSFER_FEE_RATE
        total_cost = turnover + commission + transfer_fee
        return {
            "turnover": turnover,
            "commission": round(commission, 2),
            "transfer_fee": round(transfer_fee, 2),
            "total_cost": round(total_cost, 2),
            "net_cost": round(total_cost, 2),
        }

    @staticmethod
    def calc_sell_cost(price: float, shares: int, code: str = "") -> dict:
        """卖出收入 = 佣金(万3，最低5) + 印花税(千1) + 过户费(仅沪市)"""
        turnover = price * shares
        commission = max(turnover * MarketRules.COMMISSION_RATE, MarketRules.COMMISSION_MIN)
        stamp_tax = turnover * MarketRules.STAMP_TAX_RATE
        transfer_fee = 0.0
        if code and MarketRules.is_shanghai(code):
            transfer_fee = turnover * MarketRules.TRANSFER_FEE_RATE
        total_fee = commission + stamp_tax + transfer_fee
        net_revenue = turnover - total_fee
        return {
            "turnover": turnover,
            "commission": round(commission, 2),
            "stamp_tax": round(stamp_tax, 2),
            "transfer_fee": round(transfer_fee, 2),
            "total_fee": round(total_fee, 2),
            "net_revenue": round(net_revenue, 2),
        }


__all__ = [
    "BoardType",
    "MarketRules",
]
