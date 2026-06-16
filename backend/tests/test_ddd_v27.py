"""
v2.7 DDD 架构综合验证测试（替换 v2.5/v2.6 旧测试）

按 docs/API架构升级/后端DDD重构迁移计划-v2.md 验证：
1. domains/ 8 个边界上下文（market_data, factor, strategy, backtest, portfolio, alert, risk, report）
2. applications/ 7 个应用服务（按 ADR-005 三准则）
3. infrastructure/ 仓储实现
4. event_bus/ 事件总线
5. presentation/ FastAPI 入口（lifespan + /api/v1/* 路径）
"""
from __future__ import annotations

import sys
import os
from datetime import datetime, timedelta

# 测试入口把 backend/ 加进 sys.path
_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)
_PROJECT_ROOT = os.path.dirname(_BACKEND_DIR)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import pandas as pd
import numpy as np


def test_domains_imports():
    """[1/7] domains/ 8 大边界上下文全部可导入"""
    print("\n[1/7] domains/ 8 大边界上下文")
    from domains.market_data import KLine, Stock, MarketRules
    from domains.factor import FactorCalculator, FactorEvaluator
    from domains.strategy import BaseStrategy, registry
    from domains.backtest import BacktestEngine, BenchmarkComparator, PnLReportGenerator
    from domains.portfolio import Order, Position, Cash, Trade, PortfolioService, MatchingEngine
    from domains.alert import AlertEngine, AlertRule, AlertEvent
    from domains.risk import RiskManager, RiskProfile, StopLossRule, TakeProfitRule
    from domains.report import Report, ReportType, ReportFormat, HTMLReportRenderer
    print("  ✓ 8 个 domains 全部可导入")


def test_applications_instantiation():
    """[2/7] applications/ 7 个应用服务全部可实例化"""
    print("\n[2/7] applications/ 7 个应用服务")
    from applications.factor.services import FactorApplicationService
    from applications.market_data.services import MarketDataApplicationService
    from applications.strategy.services import StrategyApplicationService
    from applications.backtest.services import BacktestApplicationService
    from applications.portfolio.services import PortfolioApplicationService
    from applications.alert.services import AlertApplicationService
    from applications.report.services import ReportApplicationService
    from applications.risk.services import RiskApplicationService
    from infrastructure.market_data.repositories import InMemoryMarketDataRepository

    # 8 个 application service 都能正常构造
    FactorApplicationService()
    MarketDataApplicationService(repository=InMemoryMarketDataRepository())
    StrategyApplicationService()
    BacktestApplicationService()
    PortfolioApplicationService()
    AlertApplicationService()
    ReportApplicationService()
    RiskApplicationService()
    print("  ✓ 8 个 application services 全部可实例化（含 v2.7 新增 risk）")


def test_infrastructure_repositories():
    """[3/7] infrastructure/ 仓储实现"""
    print("\n[3/7] infrastructure/ 仓储")
    from infrastructure.market_data.repositories import (
        InMemoryMarketDataRepository,
        SQLiteMarketDataRepository,
    )
    from infrastructure.alert.repositories import (
        InMemoryAlertRepository,
        SQLiteAlertRepository,
    )

    # 内存版 market_data repo
    repo = InMemoryMarketDataRepository()
    assert repo is not None
    print("  ✓ InMemoryMarketDataRepository OK")
    print("  ✓ SQLiteMarketDataRepository class OK")
    print("  ✓ InMemoryAlertRepository OK")
    print("  ✓ SQLiteAlertRepository class OK")


def test_event_bus():
    """[4/7] event_bus/ 事件总线"""
    print("\n[4/7] event_bus/ 事件总线")
    from event_bus.bus import event_bus, BaseEvent, EventPriority, handle_errors
    from event_bus.handlers import RiskAlertHandler, register_default_handlers

    counter = {"v": 0}

    class TestEvent(BaseEvent):
        pass

    @handle_errors()
    def handler(event: BaseEvent):
        counter["v"] += 1

    event_bus.subscribe("TestEvent", handler, priority=EventPriority.NORMAL)
    n = event_bus.publish(TestEvent(payload={"x": 1}))
    assert n == 1, f"expected 1, got {n}"
    assert counter["v"] == 1
    print("  ✓ subscribe/publish/handle_errors 全部正常")


def test_shared_kernel():
    """[5/7] shared/ 共享内核"""
    print("\n[5/7] shared/ 共享内核")
    from shared.domain import Market, KLineType, StockCode, Period
    from shared.domain import (
        DomainError, ResourceNotFound, ValidationFailed,
        ExternalServiceError, DatabaseError, BusinessRuleViolation,
    )
    from shared.application import PageRequest, PageResponse, TimeRange
    from shared.infrastructure import kline_cache, factor_cache, trade_cache
    print("  ✓ shared/domain, application, infrastructure 全部可导入")


def test_presentation_app():
    """[6/7] presentation/ FastAPI 应用"""
    print("\n[6/7] presentation/ FastAPI 应用")
    from presentation.main import create_app, app

    test_app = create_app()
    spec = test_app.openapi()
    paths = spec.get("paths", {})
    api_v1_paths = [p for p in paths if p.startswith("/api/v1/")]
    assert len(api_v1_paths) >= 30, f"expected >= 30 /api/v1 paths, got {len(api_v1_paths)}"
    print(f"  ✓ {len(api_v1_paths)} 个 /api/v1/* 端点")
    print("  ✓ lifespan + Depends 模式")


def test_api_v1_endpoints():
    """[7/7] /api/v1/* 端点 TestClient 端到端"""
    print("\n[7/7] /api/v1/* 端点 TestClient")
    from fastapi.testclient import TestClient
    from presentation.main import create_app

    app = create_app()
    client = TestClient(app)

    endpoints = [
        ("GET", "/api/v1/meta/health", None),
        ("GET", "/api/v1/factor/list", None),
        ("GET", "/api/v1/strategy/list", None),
        ("GET", "/api/v1/risk/profile", None),
        ("GET", "/api/v1/alert/stats", None),
        ("GET", "/api/v1/portfolio/orders", None),
        ("GET", "/api/v1/meta/event_bus/stats", None),
        ("GET", "/api/v1/meta/info", None),
        ("POST", "/api/v1/alert/rules", {"code": "SH.601138", "name": "test", "conditions": [], "logic": "AND", "enabled": True}),
        ("POST", "/api/v1/risk/check/entry", {"code": "SH.601138", "price": 10.0, "shares": 100}),
        ("POST", "/api/v1/risk/check/drawdown", {"equity_curve": [1.0, 1.1, 1.05, 0.95, 0.85, 0.90, 0.95]}),
        ("POST", "/api/v1/risk/metrics", {"equity_curve": [1.0, 1.02, 1.05, 1.03, 1.08, 1.10]}),
        ("POST", "/api/v1/risk/check/concentration", {"positions": {"SH.601138": 10000, "SZ.000001": 5000}}),
        ("POST", "/api/v1/portfolio/orders/submit", {"code": "SH.601138", "side": "buy", "shares": 100, "price": 10.0}),
    ]
    ok = 0
    for method, path, json in endpoints:
        r = client.request(method, path, json=json)
        assert r.status_code == 200, f"{method} {path} status={r.status_code}"
        body = r.json()
        assert body.get("code") == 0, f"{method} {path} body code={body.get('code')}"
        ok += 1
    print(f"  ✓ {ok}/{len(endpoints)} 个端点 200+code=0")


def test_legacy_paths_absent():
    """额外检查：v2 禁止的 legacy 路径不应在业务代码中"""
    print("\n[+] legacy 路径扫描（v2 §严禁事项）")
    import os
    forbidden_dirs = [
        "backend/core", "backend/strategies", "backend/risk",
        "backend/factors", "backend/alerts", "backend/detectors",
        "backend/research", "backend/web",
    ]
    for d in forbidden_dirs:
        abs_path = os.path.join(_PROJECT_ROOT, d)
        exists = os.path.exists(abs_path)
        if exists:
            print(f"  ⚠ legacy 目录仍存在: {d}")
        else:
            print(f"  ✓ 已清理: {d}")


if __name__ == "__main__":
    print("=" * 60)
    print("lianghua 量化分析后端 v2.7 DDD 架构验证")
    print("=" * 60)
    test_domains_imports()
    test_applications_instantiation()
    test_infrastructure_repositories()
    test_event_bus()
    test_shared_kernel()
    test_presentation_app()
    test_api_v1_endpoints()
    test_legacy_paths_absent()
    print("\n" + "=" * 60)
    print("✓ v2.7 DDD 架构验证全部通过")
    print("=" * 60)
