"""对账单迁移脚本单元测试"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

# 将项目根目录加入路径以导入 scripts/ 下的模块
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from scripts.migrate_balance_statement import (
    init_tables,
    normalize_code,
    parse_positions,
    parse_trades,
    stable_trade_id,
    upsert_positions,
    upsert_trades,
)


def _in_memory_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    init_tables(conn)
    return conn


def test_normalize_code():
    assert normalize_code("600000") == "SH.600000"
    assert normalize_code("000001") == "SZ.000001"
    assert normalize_code("300001") == "SZ.300001"
    assert normalize_code("00700", "HK") == "HK.00700"
    assert normalize_code("123456", "上海") == "SH.123456"


def test_stable_trade_id_is_deterministic():
    args = ("stmt.pdf", "20260105", "SH.600000", "证券买入", 10.0, 100, 1000.0)
    assert stable_trade_id(*args) == stable_trade_id(*args)
    assert stable_trade_id(*args) != stable_trade_id(*args[:-1], 1001.0)


def test_parse_trades_filters_non_trade_rows():
    raw = [
        {"业务说明": "基金赎回拨入", "证券代码": "004771", "成交价格": 0.0, "成交数量": 100},
        {"业务说明": "证券买入", "证券代码": "600000", "成交价格": 10.0, "成交数量": 100, "成交金额": 1000.0, "交收日期": "20260105"},
        {"业务说明": "证券卖出", "证券代码": "000001", "成交价格": 12.0, "成交数量": 50, "成交金额": 600.0, "交收日期": "20260105"},
    ]
    trades = parse_trades(raw, source_pdf="test.pdf")
    assert len(trades) == 2
    assert trades[0]["side"] == "BUY"
    assert trades[0]["code"] == "SH.600000"
    assert trades[1]["side"] == "SELL"
    assert trades[1]["code"] == "SZ.000001"


def test_upsert_trades_is_idempotent():
    conn = _in_memory_conn()
    raw = [
        {"业务说明": "证券买入", "证券代码": "600000", "成交价格": 10.0, "成交数量": 100, "成交金额": 1000.0, "交收日期": "20260105"},
    ]
    trades = parse_trades(raw, source_pdf="test.pdf")
    assert upsert_trades(conn, trades) == 1
    assert upsert_trades(conn, trades) == 1
    cur = conn.execute("SELECT COUNT(*) FROM trades")
    assert cur.fetchone()[0] == 1
    conn.close()


def test_parse_positions_ignores_zero_shares_and_header():
    raw = [
        {"资金账号": "资金账号", "证券代码": "600000", "股份余额": 100},
        {"证券代码": "000001", "股份余额": 0, "买入成本": 0.0, "最新价": 10.0},
        {"证券代码": "000002", "市场": "深圳", "股份余额": 200, "股份可用": 150, "买入成本": 2000.0, "最新价": 12.0, "浮盈浮亏": 200.0},
    ]
    positions = parse_positions(raw)
    assert len(positions) == 1
    pos = positions[0]
    assert pos["code"] == "SZ.000002"
    assert pos["shares"] == 200
    assert pos["available_shares"] == 150
    assert pos["entry_price"] == 10.0


def test_upsert_positions_updates_existing():
    conn = _in_memory_conn()
    today = "2026-06-19"
    positions = [
        {"code": "SZ.000002", "name": "A", "shares": 100, "available_shares": 100, "entry_price": 10.0, "entry_date": today, "current_price": 12.0, "unrealized_pnl": 200.0, "unrealized_pnl_pct": 0.2, "realized_pnl": 0, "side": "buy"},
    ]
    assert upsert_positions(conn, positions) == 1

    positions[0]["shares"] = 150
    positions[0]["current_price"] = 13.0
    assert upsert_positions(conn, positions) == 1

    cur = conn.execute("SELECT shares, current_price FROM positions WHERE code=?", ("SZ.000002",))
    row = cur.fetchone()
    assert row == (150, 13.0)
    conn.close()
