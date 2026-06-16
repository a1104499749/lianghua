"""
全端点冒烟测试 — 覆盖 123 个 API 端点

对每个端点发起请求，验证:
1. 路由可达（不返回 405 Method Not Allowed）
2. 响应为 JSON
3. 响应包含统一格式字段

运行:
    python -m pytest tests/test_api_smoke.py -v -m smoke
"""
import pytest

from conftest import SAMPLE_STOCK, assert_unified_response


# ================================================================
# 辅助：统一 path param 占位
# ================================================================
_CODE = SAMPLE_STOCK
_PORTFOLIO_ID = "999"
_RULE_ID = "test_rule"
_TASK_ID = "test_task"
_SUB_ID = "999"
_ANN_ID = "1"


# ================================================================
# 1. alerts 预警（5 端点）
# ================================================================
class TestAlertsSmoke:

    @pytest.mark.smoke
    def test_get_alert_rules(self, client):
        resp = client.get("/api/alert/rules")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_create_rule_empty_body(self, client):
        resp = client.post("/api/alert/rule", json={})
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_delete_rule(self, client):
        resp = client.delete(f"/api/alert/rule/{_RULE_ID}")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_toggle_rule(self, client):
        resp = client.put(f"/api/alert/rule/{_RULE_ID}/toggle")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_get_alert_history(self, client):
        resp = client.get("/api/alert/history")
        assert_unified_response(resp)


# ================================================================
# 2. data_ops 数据操作（12 端点）
# ================================================================
class TestDataOpsSmoke:

    @pytest.mark.smoke
    def test_fetch_stock(self, client):
        resp = client.post("/api/fetch_stock", json={"code": _CODE})
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_fetch_all(self, client):
        resp = client.post("/api/fetch_all", json={})
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_fetch_status(self, client):
        resp = client.get("/api/fetch_status")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_fetch_cancel(self, client):
        resp = client.post("/api/fetch_cancel")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_data_coverage(self, client):
        resp = client.get(f"/api/data_coverage?code={_CODE}")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_backtest_all(self, client):
        resp = client.post("/api/backtest_all", json={})
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_backtest_status(self, client):
        resp = client.get("/api/backtest_status")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_backtest_results(self, client):
        resp = client.get("/api/backtest_results")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_kline_types(self, client):
        resp = client.get("/api/kline_types")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_search_stocks(self, client):
        resp = client.get("/api/search_stocks?q=601")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_data_stats(self, client):
        resp = client.get(f"/api/data_stats/{_CODE}")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_delete_stock(self, client):
        resp = client.delete(f"/api/stocks/{_CODE}")
        assert_unified_response(resp)


# ================================================================
# 3. events 事件（12 端点）
# ================================================================
class TestEventsSmoke:

    @pytest.mark.smoke
    def test_list_events(self, client):
        resp = client.get(f"/api/events?code={_CODE}")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_get_evaluation(self, client):
        resp = client.get(f"/api/events/evaluation?code={_CODE}")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_list_subscriptions(self, client):
        resp = client.get("/api/events/subscriptions")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_subscribe(self, client):
        resp = client.post("/api/events/subscribe", json={})
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_list_presets(self, client):
        resp = client.get("/api/events/presets")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_apply_preset(self, client):
        resp = client.post("/api/events/apply_preset", json={})
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_unsubscribe(self, client):
        resp = client.delete("/api/events/subscribe/999")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_precompute(self, client):
        resp = client.post("/api/events/precompute", json={})
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_task_status(self, client):
        resp = client.get(f"/api/events/task/{_TASK_ID}")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_event_features(self, client):
        resp = client.get("/api/events/features")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_events_latest(self, client):
        resp = client.get(f"/api/events/latest?code={_CODE}")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_factor_values(self, client):
        resp = client.get(f"/api/factors/values?code={_CODE}")
        assert_unified_response(resp)


# ================================================================
# 4. factors 因子（7 端点）
# ================================================================
class TestFactorsSmoke:

    @pytest.mark.smoke
    def test_list_factors(self, client):
        resp = client.get("/api/factors/list")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_calculate_factor(self, client):
        resp = client.post("/api/factors/calculate", json={"code": _CODE})
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_ic_analysis(self, client):
        resp = client.post("/api/factors/ic_analysis", json={"code": _CODE})
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_layer_backtest(self, client):
        resp = client.post("/api/factors/layer_backtest", json={"code": _CODE})
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_factor_decay(self, client):
        resp = client.post("/api/factors/factor_decay", json={"code": _CODE})
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_pick_stocks(self, client):
        resp = client.post("/api/factors/pick_stocks", json={})
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_clear_factor_cache(self, client):
        resp = client.post("/api/factors/clear_cache", json={})
        assert_unified_response(resp)


# ================================================================
# 5. factor_v2 因子 V2（17 端点）
# ================================================================
class TestFactorV2Smoke:

    @pytest.mark.smoke
    def test_kline_batch(self, client):
        resp = client.get(f"/api/factor_v2/kline/batch?codes={_CODE}")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_factors_batch(self, client):
        resp = client.post("/api/factor_v2/factors/batch", json={})
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_realtime_factor(self, client):
        resp = client.get(f"/api/factor_v2/realtime_factor/{_CODE}")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_realtime_factor_cleanup(self, client):
        resp = client.post("/api/factor_v2/realtime_factor/cleanup")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_portfolio_list(self, client):
        resp = client.get("/api/factor_v2/portfolio")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_portfolio_create(self, client):
        resp = client.post("/api/factor_v2/portfolio", json={"name": "test"})
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_portfolio_get(self, client):
        resp = client.get(f"/api/factor_v2/portfolio/{_PORTFOLIO_ID}")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_portfolio_update(self, client):
        resp = client.put(f"/api/factor_v2/portfolio/{_PORTFOLIO_ID}", json={"name": "updated"})
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_portfolio_delete(self, client):
        resp = client.delete(f"/api/factor_v2/portfolio/{_PORTFOLIO_ID}")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_portfolio_events(self, client):
        resp = client.get(f"/api/factor_v2/portfolio/{_PORTFOLIO_ID}/events")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_portfolio_compute_factors(self, client):
        resp = client.post(f"/api/factor_v2/portfolio/{_PORTFOLIO_ID}/compute_factors")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_factor_value_batch(self, client):
        resp = client.post("/api/factor_v2/factor_value/batch", json={})
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_aggregation_run(self, client):
        resp = client.post("/api/factor_v2/aggregation/run")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_aggregation_last(self, client):
        resp = client.get("/api/factor_v2/aggregation/last")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_aggregation_stats(self, client):
        resp = client.get("/api/factor_v2/aggregation/stats")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_factor_v2_scheduler_tasks(self, client):
        resp = client.get("/api/factor_v2/scheduler/tasks")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_cache_health(self, client):
        resp = client.get("/api/factor_v2/cache/health")
        assert_unified_response(resp)


# ================================================================
# 6. finance 财务（6 端点）
# ================================================================
class TestFinanceSmoke:

    @pytest.mark.smoke
    def test_income(self, client):
        resp = client.get(f"/api/finance/{_CODE}/income")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_balance(self, client):
        resp = client.get(f"/api/finance/{_CODE}/balance")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_cashflow(self, client):
        resp = client.get(f"/api/finance/{_CODE}/cashflow")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_profile(self, client):
        resp = client.get(f"/api/finance/{_CODE}/profile")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_sync_financials(self, client):
        resp = client.post(f"/api/finance/{_CODE}/sync")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_overview(self, client):
        resp = client.get(f"/api/finance/{_CODE}/overview")
        assert_unified_response(resp)


# ================================================================
# 7. indicators 技术指标（1 端点）
# ================================================================
class TestIndicatorsSmoke:

    @pytest.mark.smoke
    def test_get_indicators(self, client):
        resp = client.get(f"/api/indicator/{_CODE}")
        assert_unified_response(resp)


# ================================================================
# 8. risk 风控（5 端点）
# ================================================================
class TestRiskSmoke:

    @pytest.mark.smoke
    def test_get_config(self, client):
        resp = client.get("/api/risk/config")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_update_config(self, client):
        resp = client.post("/api/risk/config", json={"stop_loss_pct": 0.05})
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_reset_config(self, client):
        resp = client.post("/api/risk/reset")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_get_presets(self, client):
        resp = client.get("/api/risk/presets")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_apply_preset(self, client):
        resp = client.post("/api/risk/apply_preset", json={"name": "conservative"})
        assert_unified_response(resp)


# ================================================================
# 9. stats 统计 + annotations（14 端点）
# ================================================================
class TestStatsSmoke:

    @pytest.mark.smoke
    def test_stock_stats(self, client):
        resp = client.get(f"/api/stats/{_CODE}")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_intraday_stats(self, client):
        resp = client.get(f"/api/stats/{_CODE}/intraday")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_custom_stats(self, client):
        resp = client.post(f"/api/stats/{_CODE}/custom", json={})
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_granularity_stats(self, client):
        resp = client.get(f"/api/stats/{_CODE}/granularity")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_get_annotations(self, client):
        resp = client.get(f"/api/annotations/{_CODE}")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_add_annotation(self, client):
        resp = client.post(f"/api/annotations/{_CODE}", json={"type": "test", "text": "pytest"})
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_delete_annotation(self, client):
        resp = client.delete(f"/api/annotations/{_CODE}/{_ANN_ID}")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_data_summary(self, client):
        resp = client.get("/api/data_summary")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_fetch_log(self, client):
        resp = client.get("/api/fetch_log")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_support_resistance(self, client):
        resp = client.get(f"/api/stats/{_CODE}/support_resistance")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_volume_spike_backtest(self, client):
        resp = client.get(f"/api/stats/{_CODE}/volume_spike_backtest")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_intraday_layered(self, client):
        resp = client.get(f"/api/stats/{_CODE}/intraday_layered")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_clear_stats(self, client):
        resp = client.delete(f"/api/stats/{_CODE}/clear")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_recalculate_stats(self, client):
        resp = client.post(f"/api/stats/{_CODE}/recalculate", json={})
        assert_unified_response(resp)


# ================================================================
# 10. trace 追踪（6 端点）
# ================================================================
class TestTraceSmoke:

    @pytest.mark.smoke
    def test_trace_event_evaluation(self, client):
        resp = client.get("/api/trace/event_evaluation/test_eval")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_trace_event_log(self, client):
        resp = client.get("/api/trace/event_log/test_event")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_trace_factor_value(self, client):
        resp = client.get(f"/api/trace/factor_value/{_CODE}/test_factor/2024-01-01")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_trace_kline(self, client):
        resp = client.get(f"/api/trace/kline/{_CODE}/2024-01-01")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_trace_generic(self, client):
        resp = client.get("/api/trace/kline_cache/1")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_cache_health(self, client):
        resp = client.get("/api/trace/cache/health")
        assert_unified_response(resp)


# ================================================================
# 11. trade_records 交易记录（6 端点）
# ================================================================
class TestTradesSmoke:

    @pytest.mark.smoke
    def test_get_trades(self, client):
        resp = client.get("/api/trades")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_trade_summary(self, client):
        resp = client.get("/api/trades/summary")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_stock_trades(self, client):
        resp = client.get(f"/api/trades/stock/{_CODE}")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_holdings(self, client):
        resp = client.get("/api/trades/holdings")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_kline_markers(self, client):
        resp = client.get(f"/api/trades/kline_markers/{_CODE}")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_sync_trades(self, client):
        resp = client.post("/api/trades/sync")
        assert_unified_response(resp)


# ================================================================
# 12. analysis 量化分析（7 端点）
# ================================================================
class TestAnalysisSmoke:

    @pytest.mark.smoke
    def test_risk_dashboard(self, client):
        resp = client.get("/api/risk/dashboard")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_finance_metrics(self, client):
        resp = client.get(f"/api/finance/metrics?code={_CODE}")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_finance_trend(self, client):
        resp = client.get(f"/api/finance/trend?code={_CODE}")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_finance_peer_comparison(self, client):
        resp = client.get(f"/api/finance/peer-comparison?code={_CODE}")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_trades_performance(self, client):
        resp = client.get("/api/trades/performance")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_trades_monthly_pnl(self, client):
        resp = client.get("/api/trades/monthly-pnl")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_strategies_list(self, client):
        resp = client.get("/api/strategies/list")
        assert_unified_response(resp)


# ================================================================
# 13. market K线/回测/行情（16 端点）
# ================================================================
class TestMarketSmoke:

    @pytest.mark.smoke
    def test_stocks_list(self, client):
        resp = client.get("/api/stocks")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_kline(self, client):
        resp = client.get(f"/api/kline/{_CODE}")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_kline_with_ma(self, client):
        resp = client.get(f"/api/kline/{_CODE}/with_ma")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_backtest_get(self, client):
        resp = client.get(f"/api/backtest/{_CODE}")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_backtest_post(self, client):
        resp = client.post(f"/api/backtest/{_CODE}", json={"strategy": "macd"})
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_anomaly(self, client):
        resp = client.get(f"/api/anomaly/{_CODE}")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_anomaly_detail(self, client):
        resp = client.get(f"/api/anomaly_detail/{_CODE}")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_capital_flow(self, client):
        resp = client.get(f"/api/capital_flow/{_CODE}")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_industry(self, client):
        resp = client.get(f"/api/industry/{_CODE}")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_industry_analysis(self, client):
        resp = client.get(f"/api/industry/{_CODE}/analysis")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_industry_volume(self, client):
        resp = client.get(f"/api/industry/{_CODE}/volume")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_multi_period(self, client):
        resp = client.get(f"/api/multi_period/{_CODE}")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_optimize_get(self, client):
        resp = client.get(f"/api/optimize/{_CODE}")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_optimize_post(self, client):
        resp = client.post(f"/api/optimize/{_CODE}", json={})
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_market_snapshot_get(self, client):
        resp = client.get(f"/api/market_snapshot?codes={_CODE}")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_market_snapshot_post(self, client):
        resp = client.post("/api/market_snapshot", json={"codes": [_CODE]})
        assert_unified_response(resp)


# ================================================================
# 14. scheduler 调度器（6 端点）
# ================================================================
class TestSchedulerSmoke:

    @pytest.mark.smoke
    def test_ws_status(self, client):
        resp = client.get("/api/ws/status")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_scheduler_tasks(self, client):
        resp = client.get("/api/scheduler/tasks")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_scheduler_start(self, client):
        resp = client.post("/api/scheduler/start")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_scheduler_stop(self, client):
        resp = client.post("/api/scheduler/stop")
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_scheduler_add_task(self, client):
        resp = client.post("/api/scheduler/task", json={"name": "test"})
        assert_unified_response(resp)

    @pytest.mark.smoke
    def test_scheduler_remove_task(self, client):
        resp = client.delete(f"/api/scheduler/task/{_TASK_ID}")
        assert_unified_response(resp)
