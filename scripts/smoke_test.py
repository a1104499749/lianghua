"""FastAPI 冒烟测试 - 验证关键端点"""
import sys
from pathlib import Path

# 设置 sys.path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from fastapi.testclient import TestClient
from web.main import app

client = TestClient(app)

print("=" * 60)
print("FastAPI 冒烟测试")
print("=" * 60)

results = []

def test(name, method, path, **kwargs):
    try:
        if method == "GET":
            r = client.get(path, **kwargs)
        elif method == "POST":
            r = client.post(path, **kwargs)
        body_preview = (r.text or "")[:150].replace("\n", " ")
        ok = 200 <= r.status_code < 500
        results.append((name, path, r.status_code, ok, body_preview))
        print(f"  [{r.status_code}] {name:30s} {path:50s} ok={ok}")
    except Exception as e:
        results.append((name, path, "EXC", False, str(e)[:100]))
        print(f"  [EXC] {name:30s} {path:50s} err={str(e)[:80]}")

# 1. OpenAPI schema
test("OpenAPI Schema", "GET", "/openapi.json")

# 2. 健康/系统级
test("Stocks List", "GET", "/api/stocks/list")
test("Market Snapshot", "GET", "/api/market_snapshot", params={"code": "000001.HK"})

# 3. Finance
test("Finance Income", "GET", "/api/finance/000001.HK/income")
test("Finance Balance", "GET", "/api/finance/000001.HK/balance")
test("Finance Metrics", "GET", "/api/finance/metrics", params={"code": "000001.HK"})

# 4. Trades
test("Trades List", "GET", "/api/trades")
test("Trade Summary", "GET", "/api/trades/summary")
test("Trade Holdings", "GET", "/api/trades/holdings")
test("Trade Performance", "GET", "/api/trades/performance")
test("Monthly PnL", "GET", "/api/trades/monthly_pnl")

# 5. Events
test("Events List", "GET", "/api/events", params={"code": "000001.HK"})
test("Subscriptions", "GET", "/api/events/subscriptions")
test("Presets", "GET", "/api/events/presets")

# 6. Factors
test("Factors List", "GET", "/api/factors/list")
test("Factor Values", "GET", "/api/factors/values", params={"code": "000001.HK", "kline_type": "day", "factor_id": "ma_cross"})

# 7. Stats
test("Stats Factor", "GET", "/api/stats/factor", params={"code": "000001.HK"})

# 8. Risk
test("Risk Presets", "GET", "/api/risk/presets")
test("Risk Current", "GET", "/api/risk/current")

# 9. Backtest
test("Backtest Results", "GET", "/api/backtest_results")

# 10. Strategies
test("Strategies List", "GET", "/api/strategies/list")

# 11. Alerts
test("Alert Rules", "GET", "/api/alert/rules")

# 12. Analysis
test("Analysis Trace", "GET", "/api/analysis/trace", params={"code": "000001.HK"})

# 13. Trace
test("Trace KLine", "GET", "/api/trace/kline", params={"code": "000001.HK"})

# 14. Market
test("Market Status", "GET", "/api/market/status")

# 15. Scheduler
test("Scheduler Status", "GET", "/api/scheduler/status")

# 16. Data ops
test("Fetch Stock", "GET", "/api/fetch_stock", params={"code": "000001.HK"})

# 17. Indicators
test("Indicators List", "GET", "/api/indicators/list")

print("=" * 60)
total = len(results)
ok_count = sum(1 for r in results if r[3])
print(f"测试结果: {ok_count}/{total} 端点响应正常 (HTTP < 500)")
print("=" * 60)
sys.exit(0 if ok_count == total else 1)
