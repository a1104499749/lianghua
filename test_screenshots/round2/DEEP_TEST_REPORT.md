# 第二轮深度浏览器验收测试报告

测试时间: 2026-06-26 06:28:48
测试地址: http://localhost:3000/react/

## 测试概览
- 总用例: 13
- ✅ 通过: 10
- ⚠️ 警告: 1
- ❌ 失败: 2
- JS错误: 0
- 控制台警告/错误: 14
- 截图: 20

## 详细测试结果

| 测试项 | 结果 | 详情 |
|--------|------|------|
| portfolio白屏检查 | ✅ | 页面正常: 1993字符 |
| 切换Tab[交易记录] | ✅ | 点击成功 |
| 切换Tab[持仓明细] | ✅ | 点击成功 |
| 同步按钮[同步] | ✅ | 点击成功，等待反馈 |
| market-data加载 | ❌ | 6字符 |
| K线Canvas渲染 | ⚠️ | 0个canvas |
| 因子库(factor) | ❌ | 6字符 |
| 策略(strategy) | ✅ | 1540字符 |
| 回测(backtest) | ✅ | 1486字符 |
| 监控(monitor) | ✅ | 1526字符 |
| 报告(report) | ✅ | 1499字符 |
| 风险(risk) | ✅ | 1546字符 |
| 通知按钮[通知] | ✅ | 点击成功 |

## 控制台消息

- [error] Warning: Use the `defaultValue` or `value` props on <select> instead of setting `selected` on <option>.%s 
    at option
    at select
    at div
    at div
    at div
    at div
    at Collap
- [warning] [KLineChartContainer] realtime subscribe failed: ApiError: 实时订阅未启用
    at http://localhost:3000/react/src/shared/services/apiClient.ts:52:19
    at async Axios.request (http://localhost:3000
- [error] Warning: Use the `defaultValue` or `value` props on <select> instead of setting `selected` on <option>.%s 
    at option
    at select
    at div
    at div
    at div
    at div
    at Collap
- [warning] [KLineChartContainer] realtime subscribe failed: ApiError: 实时订阅未启用
    at http://localhost:3000/react/src/shared/services/apiClient.ts:52:19
    at async Axios.request (http://localhost:3000
- [error] Warning: Use the `defaultValue` or `value` props on <select> instead of setting `selected` on <option>.%s 
    at option
    at select
    at div
    at div
    at div
    at div
    at Collap
- [warning] [KLineChartContainer] realtime subscribe failed: ApiError: 实时订阅未启用
    at http://localhost:3000/react/src/shared/services/apiClient.ts:52:19
    at async Axios.request (http://localhost:3000
- [error] Warning: Use the `defaultValue` or `value` props on <select> instead of setting `selected` on <option>.%s 
    at option
    at select
    at div
    at div
    at div
    at div
    at Collap
- [warning] [KLineChartContainer] realtime subscribe failed: ApiError: 实时订阅未启用
    at http://localhost:3000/react/src/shared/services/apiClient.ts:52:19
    at async Axios.request (http://localhost:3000
- [error] Warning: Use the `defaultValue` or `value` props on <select> instead of setting `selected` on <option>.%s 
    at option
    at select
    at div
    at div
    at div
    at div
    at Collap
- [warning] [KLineChartContainer] realtime subscribe failed: ApiError: 实时订阅未启用
    at http://localhost:3000/react/src/shared/services/apiClient.ts:52:19
    at async Axios.request (http://localhost:3000
- [error] Warning: Use the `defaultValue` or `value` props on <select> instead of setting `selected` on <option>.%s 
    at option
    at select
    at div
    at div
    at div
    at div
    at Collap
- [warning] [KLineChartContainer] realtime subscribe failed: ApiError: 实时订阅未启用
    at http://localhost:3000/react/src/shared/services/apiClient.ts:52:19
    at async Axios.request (http://localhost:3000
- [error] Warning: Use the `defaultValue` or `value` props on <select> instead of setting `selected` on <option>.%s 
    at option
    at select
    at div
    at div
    at div
    at div
    at Collap
- [warning] [KLineChartContainer] realtime subscribe failed: ApiError: 实时订阅未启用
    at http://localhost:3000/react/src/shared/services/apiClient.ts:52:19
    at async Axios.request (http://localhost:3000

## 截图清单

- 01_portfolio_initial: `/workspace/test_screenshots/round2/01_portfolio_initial.png`
- 02_portfolio_tab_交易记录: `/workspace/test_screenshots/round2/02_portfolio_tab_交易记录.png`
- 02_portfolio_tab_持仓明细: `/workspace/test_screenshots/round2/02_portfolio_tab_持仓明细.png`
- 03_portfolio_sync: `/workspace/test_screenshots/round2/03_portfolio_sync.png`
- 04_portfolio_final: `/workspace/test_screenshots/round2/04_portfolio_final.png`
- 05_kline_initial: `/workspace/test_screenshots/round2/05_kline_initial.png`
- 09_kline_final: `/workspace/test_screenshots/round2/09_kline_final.png`
- 10_factor: `/workspace/test_screenshots/round2/10_factor.png`
- 10_strategy: `/workspace/test_screenshots/round2/10_strategy.png`
- 11_strategy_after_click: `/workspace/test_screenshots/round2/11_strategy_after_click.png`
- 10_backtest: `/workspace/test_screenshots/round2/10_backtest.png`
- 11_backtest_after_click: `/workspace/test_screenshots/round2/11_backtest_after_click.png`
- 10_monitor: `/workspace/test_screenshots/round2/10_monitor.png`
- 11_monitor_after_click: `/workspace/test_screenshots/round2/11_monitor_after_click.png`
- 10_report: `/workspace/test_screenshots/round2/10_report.png`
- 11_report_after_click: `/workspace/test_screenshots/round2/11_report_after_click.png`
- 10_risk: `/workspace/test_screenshots/round2/10_risk.png`
- 11_risk_after_click: `/workspace/test_screenshots/round2/11_risk_after_click.png`
- 12_notifications: `/workspace/test_screenshots/round2/12_notifications.png`
- 13_final: `/workspace/test_screenshots/round2/13_final.png`

## Portfolio修复验证结论

✅ **Portfolio白屏问题已修复** - 页面正常加载，无白屏
- Portfolio相关测试通过: 4/4