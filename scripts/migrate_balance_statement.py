"""
对账单 JSON 迁移脚本

将 data/BalanceStatement/ 下的旧项目导出 JSON 导入 portfolio.db：
- SecuritiesBalanceStatement.json -> trades
- ProofOfStake.json -> positions

用途：一次性/可重复执行（按 trade_id / code 幂等）。
不依赖第三方库，使用 Python 标准库即可运行。
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
BALANCE_DIR = DATA_DIR / "BalanceStatement"
PORTFOLIO_DB = DATA_DIR / "portfolio.db"

TRADE_FIELDS = [
    "trade_id",
    "order_id",
    "code",
    "name",
    "side",
    "business_type",
    "price",
    "shares",
    "amount",
    "timestamp",
    "settle_date",
    "commission",
    "stamp_tax",
    "transfer_fee",
    "cash_flow",
    "other_fee",
    "source_pdf",
]


def normalize_code(code_raw: str, market: str = "") -> str:
    """对账单原始代码 -> 项目标准代码（SH./SZ./HK.）"""
    code = str(code_raw).strip()
    market = str(market).strip()
    if market in ("上海", "沪") or market.startswith("上海"):
        return f"SH.{code.zfill(6)}"
    if market in ("深圳", "深") or market.startswith("深圳"):
        return f"SZ.{code.zfill(6)}"
    if market in ("香港", "港股通", "HK"):
        return f"HK.{code}"
    code_padded = code.zfill(6)
    first = code_padded[0]
    if first in ("6", "5", "9"):
        return f"SH.{code_padded}"
    if first in ("0", "1", "2", "3"):
        return f"SZ.{code_padded}"
    return code_padded


def get_existing_columns(conn: sqlite3.Connection, table: str) -> set[str]:
    """查询数据库中指定表已有的列名。"""
    cur = conn.execute("PRAGMA table_info({})".format(table))
    return {row[1] for row in cur.fetchall()}


def filter_records_to_columns(
    records: list[dict[str, Any]], columns: set[str]
) -> list[dict[str, Any]]:
    """将记录字典裁剪为仅包含表中存在的列。"""
    return [{k: v for k, v in record.items() if k in columns} for record in records]


def stable_trade_id(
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


def init_tables(conn: sqlite3.Connection) -> None:
    """初始化 portfolio.db 中 trades / positions 表（若不存在）。"""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS trades (
            trade_id TEXT PRIMARY KEY,
            order_id TEXT,
            code TEXT NOT NULL,
            name TEXT,
            side TEXT NOT NULL,
            business_type TEXT,
            price REAL NOT NULL,
            shares INTEGER NOT NULL,
            amount REAL,
            timestamp TEXT,
            settle_date TEXT,
            commission REAL DEFAULT 0,
            stamp_tax REAL DEFAULT 0,
            transfer_fee REAL DEFAULT 0,
            cash_flow REAL DEFAULT 0,
            source_pdf TEXT
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS positions (
            code TEXT PRIMARY KEY,
            name TEXT,
            shares INTEGER NOT NULL,
            available_shares INTEGER DEFAULT 0,
            entry_price REAL NOT NULL,
            entry_date TEXT,
            current_price REAL DEFAULT 0,
            market_value REAL DEFAULT 0,
            unrealized_pnl REAL DEFAULT 0,
            unrealized_pnl_pct REAL DEFAULT 0,
            realized_pnl REAL DEFAULT 0,
            side TEXT DEFAULT 'BUY'
        )
        """
    )
    conn.commit()


def parse_trades(raw: list[dict[str, Any]], source_pdf: str) -> list[dict[str, Any]]:
    trades: list[dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        business = str(item.get("业务说明", "")).strip()
        code_raw = str(item.get("证券代码", "")).strip()
        if not business or not code_raw:
            continue
        is_buy = "买" in business and "卖" not in business
        is_sell = "卖" in business
        if not is_buy and not is_sell:
            continue
        side = "BUY" if is_buy else "SELL"
        settle_date = str(item.get("交收日期", "")).strip()
        code = normalize_code(code_raw)
        price = float(item.get("成交价格", 0) or 0)
        shares = int(float(item.get("成交数量", 0) or 0))
        amount = float(item.get("成交金额", 0) or 0)
        commission = float(item.get("总佣金", 0) or 0)
        stamp_tax = float(item.get("印花税", 0) or 0)
        transfer_fee = float(item.get("过户费", 0) or 0)
        cash_flow = float(item.get("资金发生数", 0) or 0)
        other_fee = float(item.get("其他费", 0) or 0)
        name = str(item.get("证券名称", "")).strip()
        trade_id = stable_trade_id(source_pdf, settle_date, code, business, price, shares, amount)
        trades.append(
            {
                "trade_id": trade_id,
                "order_id": "",
                "code": code,
                "name": name,
                "side": side,
                "business_type": business,
                "price": price,
                "shares": shares,
                "amount": amount,
                "timestamp": settle_date,
                "settle_date": settle_date,
                "commission": commission,
                "stamp_tax": stamp_tax,
                "transfer_fee": transfer_fee,
                "cash_flow": cash_flow,
                "other_fee": other_fee,
                "source_pdf": source_pdf,
            }
        )
    return trades


def parse_positions(raw: list[dict[str, Any]]) -> list[dict[str, Any]]:
    positions: list[dict[str, Any]] = []
    today = datetime.now().strftime("%Y-%m-%d")
    for item in raw:
        if not isinstance(item, dict):
            continue
        if str(item.get("资金账号", "")).strip() == "资金账号":
            continue
        code_raw = str(item.get("证券代码", "")).strip()
        if not code_raw:
            continue
        market = str(item.get("市场", "")).strip()
        code = normalize_code(code_raw, market)
        name = str(item.get("证券名称", "")).strip()
        shares = int(float(item.get("股份余额", 0) or 0))
        available = int(float(item.get("股份可用", 0) or 0))
        if shares <= 0:
            continue
        buy_cost = float(item.get("买入成本", 0) or 0)
        current_price = float(item.get("最新价", 0) or 0)
        unrealized_pnl = float(item.get("浮盈浮亏", 0) or 0)
        entry_price = buy_cost / shares if shares > 0 and buy_cost > 0 else current_price
        cost_basis = entry_price * shares
        unrealized_pnl_pct = (unrealized_pnl / cost_basis) if cost_basis > 0 else 0
        positions.append(
            {
                "code": code,
                "name": name,
                "shares": shares,
                "available_shares": available,
                "entry_price": entry_price,
                "entry_date": today,
                "current_price": current_price,
                "unrealized_pnl": unrealized_pnl,
                "unrealized_pnl_pct": unrealized_pnl_pct,
                "realized_pnl": 0,
                "side": "buy",
            }
        )
    return positions


def upsert_trades(conn: sqlite3.Connection, trades: list[dict[str, Any]]) -> int:
    if not trades:
        return 0
    existing = get_existing_columns(conn, "trades")
    filtered = filter_records_to_columns(trades, existing)
    if not filtered:
        return 0
    fields = [f for f in TRADE_FIELDS if f in existing]
    cols = ", ".join(fields)
    placeholders = ", ".join([f":{f}" for f in fields])
    updates = ", ".join([f"{f}=excluded.{f}" for f in fields if f not in ("trade_id", "order_id")])
    sql = f"""
        INSERT INTO trades ({cols}) VALUES ({placeholders})
        ON CONFLICT(trade_id) DO UPDATE SET {updates}
    """
    conn.executemany(sql, filtered)
    conn.commit()
    return len(filtered)


def upsert_positions(conn: sqlite3.Connection, positions: list[dict[str, Any]]) -> int:
    if not positions:
        return 0
    existing = get_existing_columns(conn, "positions")
    filtered = filter_records_to_columns(positions, existing)
    if not filtered:
        return 0
    fields = list(filtered[0].keys())
    cols = ", ".join(fields)
    placeholders = ", ".join([f":{f}" for f in fields])
    updates = ", ".join([f"{f}=excluded.{f}" for f in fields if f != "code"])
    sql = f"""
        INSERT INTO positions ({cols}) VALUES ({placeholders})
        ON CONFLICT(code) DO UPDATE SET {updates}
    """
    conn.executemany(sql, filtered)
    conn.commit()
    return len(filtered)


def main() -> None:
    securities_balance = BALANCE_DIR / "03001204327438_SecuritiesBalanceStatement.json"
    proof_of_stake = BALANCE_DIR / "03001204327438_ProofOfStake.json"

    if not securities_balance.exists():
        raise FileNotFoundError(f"交易对账单不存在: {securities_balance}")
    if not proof_of_stake.exists():
        raise FileNotFoundError(f"持仓对账单不存在: {proof_of_stake}")

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(PORTFOLIO_DB)
    try:
        init_tables(conn)

        raw_trades = json.loads(securities_balance.read_text(encoding="utf-8"))
        if not isinstance(raw_trades, list):
            raise ValueError("SecuritiesBalanceStatement.json 应为数组")
        trades = parse_trades(raw_trades, source_pdf=securities_balance.name)
        trade_count = upsert_trades(conn, trades)

        raw_positions = json.loads(proof_of_stake.read_text(encoding="utf-8"))
        if not isinstance(raw_positions, list):
            raise ValueError("ProofOfStake.json 应为数组")
        positions = parse_positions(raw_positions)
        position_count = upsert_positions(conn, positions)

        print(f"[migrate] trades={trade_count}, positions={position_count}, db={PORTFOLIO_DB}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
