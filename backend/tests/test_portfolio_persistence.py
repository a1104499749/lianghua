"""
portfolio 持久化测试（v2.7 Phase B3）

验证 SQLitePositionRepository / SQLiteTradeRepository / SQLiteCashRepository
的 CRUD 行为，以及 PortfolioApplicationService 端到端持久化流程。
"""
from __future__ import annotations

import os
import sys

import pytest

# 把 backend/ 加入 sys.path
_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from domains.portfolio.entities import (
    Cash, Order, OrderSide, OrderStatus, OrderType, Position, Trade,
)
from infrastructure.portfolio.repositories import (
    SQLiteCashRepository,
    SQLiteOrderRepository,
    SQLitePositionRepository,
    SQLiteTradeRepository,
)


@pytest.fixture
def tmp_db_path(tmp_path):
    """使用 pytest tmp_path fixture，pytest 自动清理（Windows 友好）"""
    return str(tmp_path / "test_portfolio.db")


# ===== Position 仓储 =====

class TestSQLitePositionRepository:
    def test_save_and_get(self, tmp_db_path):
        repo = SQLitePositionRepository(db_path=tmp_db_path)
        pos = Position(
            code="SH.600000", name="浦发银行",
            shares=1000, entry_price=10.5, entry_date="2024-01-15",
            current_price=11.0, available_shares=1000,
        )
        repo.save(pos)
        loaded = repo.get("SH.600000")
        assert loaded is not None
        assert loaded.code == "SH.600000"
        assert loaded.shares == 1000
        assert loaded.entry_price == 10.5
        assert loaded.available_shares == 1000
        assert loaded.side == OrderSide.BUY

    def test_list(self, tmp_db_path):
        repo = SQLitePositionRepository(db_path=tmp_db_path)
        repo.save(Position(code="SH.600000", name="", shares=100, entry_price=10, entry_date="2024-01-01"))
        repo.save(Position(code="SZ.000001", name="", shares=200, entry_price=15, entry_date="2024-01-02"))
        positions = repo.list()
        assert len(positions) == 2

    def test_update(self, tmp_db_path):
        repo = SQLitePositionRepository(db_path=tmp_db_path)
        pos = Position(code="SH.600000", name="", shares=100, entry_price=10, entry_date="2024-01-01")
        repo.save(pos)
        pos.shares = 200
        pos.realized_pnl = 500.0
        repo.update(pos)
        loaded = repo.get("SH.600000")
        assert loaded.shares == 200
        assert loaded.realized_pnl == 500.0

    def test_delete(self, tmp_db_path):
        repo = SQLitePositionRepository(db_path=tmp_db_path)
        repo.save(Position(code="SH.600000", name="", shares=100, entry_price=10, entry_date="2024-01-01"))
        assert repo.delete("SH.600000") is True
        assert repo.get("SH.600000") is None
        assert repo.delete("SH.600000") is False


# ===== Trade 仓储 =====

class TestSQLiteTradeRepository:
    def test_save_and_list(self, tmp_db_path):
        repo = SQLiteTradeRepository(db_path=tmp_db_path)
        trade = Trade(
            trade_id="t1", order_id="o1", code="SH.600000",
            side=OrderSide.BUY, price=10.5, shares=100,
            timestamp="2024-01-15T10:00:00",
            commission=5.0, cash_flow=-1055.0,
        )
        repo.save(trade)
        trades = repo.list()
        assert len(trades) == 1
        assert trades[0].trade_id == "t1"
        assert trades[0].side == OrderSide.BUY

    def test_list_by_code(self, tmp_db_path):
        repo = SQLiteTradeRepository(db_path=tmp_db_path)
        repo.save(Trade(trade_id="t1", order_id="o1", code="SH.600000", side=OrderSide.BUY,
                        price=10, shares=100, timestamp="2024-01-01"))
        repo.save(Trade(trade_id="t2", order_id="o2", code="SZ.000001", side=OrderSide.SELL,
                        price=15, shares=200, timestamp="2024-01-02"))
        result = repo.list(code="SH.600000")
        assert len(result) == 1
        assert result[0].code == "SH.600000"

    def test_list_by_order_id(self, tmp_db_path):
        repo = SQLiteTradeRepository(db_path=tmp_db_path)
        repo.save(Trade(trade_id="t1", order_id="o1", code="SH.600000", side=OrderSide.BUY,
                        price=10, shares=100, timestamp="2024-01-01"))
        repo.save(Trade(trade_id="t2", order_id="o2", code="SH.600000", side=OrderSide.BUY,
                        price=11, shares=50, timestamp="2024-01-02"))
        result = repo.list(order_id="o1")
        assert len(result) == 1
        assert result[0].order_id == "o1"


# ===== Cash 仓储 =====

class TestSQLiteCashRepository:
    def test_initial_state(self, tmp_db_path):
        repo = SQLiteCashRepository(db_path=tmp_db_path, initial_cash=500_000)
        cash = repo.load()
        assert cash.available == 500_000
        assert cash.frozen == 0.0
        assert cash.total == 500_000

    def test_save_and_reload(self, tmp_db_path):
        repo = SQLiteCashRepository(db_path=tmp_db_path, initial_cash=1_000_000)
        cash = repo.load()
        cash.freeze(200_000)
        repo.save(cash)

        # 重新加载（模拟进程重启）
        repo2 = SQLiteCashRepository(db_path=tmp_db_path, initial_cash=1_000_000)
        cash2 = repo2.load()
        assert cash2.available == 800_000
        assert cash2.frozen == 200_000
        assert cash2.total == 1_000_000


# ===== 端到端：PortfolioService + 4 个 SQLite 仓储 =====

class TestPortfolioServiceWithSQLite:
    def test_submit_and_execute_buy_persists(self, tmp_db_path):
        from domains.portfolio.services import PortfolioService
        svc = PortfolioService(
            order_repo=SQLiteOrderRepository(db_path=tmp_db_path),
            position_repo=SQLitePositionRepository(db_path=tmp_db_path),
            trade_repo=SQLiteTradeRepository(db_path=tmp_db_path),
            cash_repo=SQLiteCashRepository(db_path=tmp_db_path, initial_cash=1_000_000),
            initial_cash=1_000_000,
        )
        # 提交买单
        order = svc.submit_order(
            code="SH.600000", side="buy", shares=100,
            price=10.0, order_type="market", time_key="2024-01-15",
        )
        assert order.status == OrderStatus.PENDING

        # 执行订单
        order, trade = svc.execute_order(order, current_price=10.0, current_date="2024-01-15")
        assert order.status == OrderStatus.FILLED
        assert trade is not None

        # 验证持仓已持久化
        pos = svc.position_repo.get("SH.600000")
        assert pos is not None
        assert pos.shares == 100
        assert pos.entry_price == 10.0

        # 验证成交记录已持久化
        trades = svc.trade_repo.list()
        assert len(trades) == 1
        assert trades[0].code == "SH.600000"

        # 验证资金已扣减
        cash = svc.cash_repo.load()
        assert cash.available < 1_000_000
        assert cash.frozen == 0.0  # 成交后冻结资金已结算

    def test_persistence_across_service_restart(self, tmp_db_path):
        """验证进程重启后状态可恢复"""
        from domains.portfolio.services import PortfolioService
        # 第一次：提交并执行买单
        svc1 = PortfolioService(
            order_repo=SQLiteOrderRepository(db_path=tmp_db_path),
            position_repo=SQLitePositionRepository(db_path=tmp_db_path),
            trade_repo=SQLiteTradeRepository(db_path=tmp_db_path),
            cash_repo=SQLiteCashRepository(db_path=tmp_db_path, initial_cash=1_000_000),
            initial_cash=1_000_000,
        )
        order = svc1.submit_order(
            code="SH.600000", side="buy", shares=100,
            price=10.0, order_type="market", time_key="2024-01-15",
        )
        svc1.execute_order(order, current_price=10.0, current_date="2024-01-15")

        # 第二次：新建 service（模拟重启），从 SQLite 恢复
        svc2 = PortfolioService(
            order_repo=SQLiteOrderRepository(db_path=tmp_db_path),
            position_repo=SQLitePositionRepository(db_path=tmp_db_path),
            trade_repo=SQLiteTradeRepository(db_path=tmp_db_path),
            cash_repo=SQLiteCashRepository(db_path=tmp_db_path, initial_cash=1_000_000),
            initial_cash=1_000_000,
        )
        # 持仓应能从 SQLite 恢复
        positions = svc2.position_repo.list()
        assert len(positions) == 1
        assert positions[0].code == "SH.600000"
        assert positions[0].shares == 100

        # 资金应能从 SQLite 恢复（已扣减）
        cash = svc2.cash_repo.load()
        assert cash.available < 1_000_000
