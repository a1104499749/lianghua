"""
券商对账单导入服务（v2.7 Phase B3）

将旧项目导出的 JSON 对账单解析并写入 portfolio.db：
- SecuritiesBalanceStatement.json -> trades
- ProofOfStake.json -> positions

所有代码统一归一化为 SH./SZ. 前缀。
"""
from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from domains.portfolio.entities import OrderSide, Position, Trade
from domains.portfolio.repositories import (
    PositionRepository,
    TradeRepository,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class StatementPaths:
    """对账单文件路径集合"""

    securities_balance: Path
    proof_of_stake: Path


class CodeNormalizer:
    """对账单原始代码 -> 项目标准代码（SH./SZ.）"""

    @staticmethod
    def from_market(code: str, market: str) -> str:
        """根据市场字段归一化"""
        if not code:
            return ""
        code = str(code).strip()
        market = str(market).strip()
        prefix = ""
        if market in ("上海", "沪") or market.startswith("上海"):
            prefix = "SH."
        elif market in ("深圳", "深") or market.startswith("深圳"):
            prefix = "SZ."
        elif market in ("香港", "港股通", "HK"):
            prefix = "HK."
        return f"{prefix}{code}" if prefix else CodeNormalizer.from_code(code)

    @staticmethod
    def from_code(code: str) -> str:
        """无市场字段时按首位推断"""
        if not code:
            return ""
        code = str(code).strip().zfill(6)
        first = code[0]
        if first in ("6", "5", "9"):
            return f"SH.{code}"
        if first in ("0", "1", "2", "3"):
            return f"SZ.{code}"
        return code


class SecuritiesBalanceStatementParser:
    """交易记录对账单解析器"""

    def parse(self, raw: List[Dict[str, Any]], source_pdf: str = "") -> List[Trade]:
        trades: List[Trade] = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            business = str(item.get("业务说明", "")).strip()
            code_raw = str(item.get("证券代码", "")).strip()
            if not business or not code_raw:
                continue
            # 仅保留真实买卖成交
            is_buy = "买" in business and "卖" not in business
            is_sell = "卖" in business
            if not is_buy and not is_sell:
                continue
            side = OrderSide.BUY if is_buy else OrderSide.SELL
            settle_date = str(item.get("交收日期", "")).strip()
            code = CodeNormalizer.from_code(code_raw)
            price = float(item.get("成交价格", 0) or 0)
            quantity = int(float(item.get("成交数量", 0) or 0))
            amount = float(item.get("成交金额", 0) or 0)
            commission = float(item.get("总佣金", 0) or 0)
            stamp_tax = float(item.get("印花税", 0) or 0)
            transfer_fee = float(item.get("过户费", 0) or 0)
            other_fee = float(item.get("其他费", 0) or 0)
            cash_flow = float(item.get("资金发生数", 0) or 0)
            name = str(item.get("证券名称", "")).strip()
            pdf = str(item.get("source_pdf", source_pdf)).strip()
            trade_id = self._stable_id(pdf, settle_date, code, business, price, quantity, amount)
            trades.append(
                Trade(
                    trade_id=trade_id,
                    order_id="",
                    code=code,
                    side=side,
                    price=price,
                    shares=quantity,
                    timestamp=settle_date,
                    commission=commission,
                    stamp_tax=stamp_tax,
                    transfer_fee=transfer_fee,
                    cash_flow=cash_flow,
                    name=name,
                    business_type=business,
                    settle_date=settle_date,
                    amount=amount,
                    other_fee=other_fee,
                    source_pdf=pdf,
                )
            )
        return trades

    @staticmethod
    def _stable_id(
        source_pdf: str,
        settle_date: str,
        code: str,
        business: str,
        price: float,
        shares: int,
        amount: float,
    ) -> str:
        key = f"{source_pdf}:{settle_date}:{code}:{business}:{price}:{shares}:{amount}"
        return hashlib.md5(key.encode("utf-8")).hexdigest()


class ProofOfStakeParser:
    """持仓对账单解析器"""

    def parse(self, raw: List[Dict[str, Any]], source_pdf: str = "") -> List[Position]:
        positions: List[Position] = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            # 跳过表头行
            if str(item.get("资金账号", "")).strip() == "资金账号":
                continue
            code_raw = str(item.get("证券代码", "")).strip()
            if not code_raw:
                continue
            market = str(item.get("市场", "")).strip()
            code = CodeNormalizer.from_market(code_raw, market)
            name = str(item.get("证券名称", "")).strip()
            shares = int(float(item.get("股份余额", 0) or 0))
            available = int(float(item.get("股份可用", 0) or 0))
            if shares <= 0:
                continue
            market_value = float(item.get("市值", 0) or 0)
            buy_cost = float(item.get("买入成本", 0) or 0)
            current_price = float(item.get("最新价", 0) or 0)
            unrealized_pnl = float(item.get("浮盈浮亏", 0) or 0)
            entry_price = buy_cost / shares if shares > 0 and buy_cost > 0 else current_price
            today = datetime.now().strftime("%Y-%m-%d")
            pos = Position(
                code=code,
                name=name,
                shares=shares,
                entry_price=entry_price,
                entry_date=today,
                current_price=current_price,
                unrealized_pnl=unrealized_pnl,
                available_shares=available,
                side=OrderSide.BUY,
            )
            if current_price > 0 and entry_price > 0:
                pos.mark_to_market(current_price, today)
            positions.append(pos)
        return positions


class StatementImportService:
    """对账单导入应用服务

    职责：读取旧项目 JSON 对账单，解析后写入 portfolio SQLite 仓储。
    """

    def __init__(
        self,
        trade_repo: TradeRepository,
        position_repo: PositionRepository,
        default_paths: Optional[StatementPaths] = None,
    ):
        self.trade_repo = trade_repo
        self.position_repo = position_repo
        self.default_paths = default_paths
        self._trade_parser = SecuritiesBalanceStatementParser()
        self._position_parser = ProofOfStakeParser()

    def import_trades(self, path: Path) -> Dict[str, Any]:
        """导入 SecuritiesBalanceStatement.json 到 trades"""
        if not path.exists():
            raise FileNotFoundError(f"交易对账单不存在: {path}")
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            raise ValueError("对账单 JSON 应为数组")
        trades = self._trade_parser.parse(raw, source_pdf=path.name)
        for trade in trades:
            self.trade_repo.save(trade)
        return {
            "file": str(path),
            "imported": len(trades),
            "sample_codes": list({t.code for t in trades})[:10],
        }

    def import_positions(self, path: Path) -> Dict[str, Any]:
        """导入 ProofOfStake.json 到 positions"""
        if not path.exists():
            raise FileNotFoundError(f"持仓对账单不存在: {path}")
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            raise ValueError("持仓 JSON 应为数组")
        positions = self._position_parser.parse(raw, source_pdf=path.name)
        for pos in positions:
            self.position_repo.save(pos)
        return {
            "file": str(path),
            "imported": len(positions),
            "codes": [p.code for p in positions],
        }

    def sync_all(self, paths: Optional[StatementPaths] = None) -> Dict[str, Any]:
        """一次性导入交易 + 持仓

        Args:
            paths: 对账单路径集合。若为 None，则使用构造时注入的 default_paths。
                   两者均为空时抛 ValueError。
        """
        effective_paths = paths or self.default_paths
        if effective_paths is None:
            raise ValueError(
                "StatementPaths 未提供：请传入 paths 参数或在构造时注入 default_paths"
            )
        trade_result = self.import_trades(effective_paths.securities_balance)
        position_result = self.import_positions(effective_paths.proof_of_stake)
        return {
            "trades": trade_result,
            "positions": position_result,
        }
