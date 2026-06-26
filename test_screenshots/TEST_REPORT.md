# 前端全面验收测试报告

**测试时间**: 2026-06-26 06:11:01
**测试地址**: http://localhost:3000/react/
**浏览器**: Chrome headless (1920x1080)

## 一、各领域加载状态

| # | 领域 | Key | 状态 |
|---|------|-----|------|
| 1 | 行情 | market-data | ✅ 正常加载 |
| 2 | 因子 | factor | ✅ 正常加载 |
| 3 | 策略 | strategy | ✅ 正常加载 |
| 4 | 回测 | backtest | ✅ 正常加载 |
| 5 | 组合 | portfolio | ❌ 白屏 |
| 6 | 监控 | monitor | ✅ 正常加载 |
| 7 | 报告 | report | ✅ 正常加载 |
| 8 | 风险 | risk | ✅ 正常加载 |

## 二、发现的Bug列表

### Bug #1: JS错误: Cannot access 'fmtMoney' before initialization
- **严重程度**: 🔴 严重
- **所属领域**: `global`
- **复现步骤**:
  1. 页面加载

### Bug #2: JS错误: Cannot access 'fmtMoney' before initialization
- **严重程度**: 🔴 严重
- **所属领域**: `global`
- **复现步骤**:
  1. 页面加载

### Bug #3: 组合页面白屏
- **严重程度**: 🔴 严重
- **所属领域**: `portfolio`
- **复现步骤**:
  1. 访问 /react/portfolio
- **截图**: `06_portfolio.png`

### Bug #4: JS错误: Cannot access 'fmtMoney' before initialization
- **严重程度**: 🔴 严重
- **所属领域**: `global`
- **复现步骤**:
  1. 页面加载

### Bug #5: JS错误: Cannot access 'fmtMoney' before initialization
- **严重程度**: 🔴 严重
- **所属领域**: `global`
- **复现步骤**:
  1. 页面加载

### Bug #6: JS错误: Cannot access 'fmtMoney' before initialization
- **严重程度**: 🔴 严重
- **所属领域**: `global`
- **复现步骤**:
  1. 页面加载

### Bug #7: JS错误: Cannot access 'fmtMoney' before initialization
- **严重程度**: 🔴 严重
- **所属领域**: `global`
- **复现步骤**:
  1. 页面加载

## 三、控制台错误/警告

- `[warning] [KLineChartContainer] realtime subscribe failed: ApiError: 实时订阅未启用     at http://localhost:3000/react/src/shared/services/apiClient.ts:52:19     at async Axios.request (http://localhost:3000/react/node_modules/.vite/deps/axios.js?v=be03a140`
- `[warning] [KLinePrefetchQueue] SZ.000725 K_TIMESHARING failed: kline_type 不支持: 'K_TIMESHARING'（支持：['K_1M', 'K_3M', 'K_5M', 'K_10M', 'K_15M', 'K_30M', 'K_60M', 'K_120M', 'K_DAY', 'K_WEEK', 'K_MON', 'K_QUARTER', 'K_YEAR']）`
- `[error] Warning: Use the `defaultValue` or `value` props on <select> instead of setting `selected` on <option>.%s      at option     at select     at div     at div     at div     at div     at CollapsibleSection (http://localhost:3000/react/src/app/`
- `[error] The above error occurred in the <SmartContextPanel> component:      at SmartContextPanel (http://localhost:3000/react/src/domains/portfolio/components/SmartContextPanel.tsx:44:37)     at Suspense     at div     at section     at DomainPanel (`
- `[error] [ErrorBoundary] unhandled error: ReferenceError: Cannot access 'fmtMoney' before initialization     at http://localhost:3000/react/src/domains/portfolio/components/SmartContextPanel.tsx:93:19     at mountMemo (http://localhost:3000/react/node`

## 四、截图清单

- 首屏: `01_first_screen.png`
- 行情: `02_market-data.png`
- 因子: `03_factor.png`
- 策略: `04_strategy.png`
- 回测: `05_backtest.png`
- 组合: `06_portfolio.png`
- 监控: `07_monitor.png`
- 报告: `08_report.png`
- 风险: `09_risk.png`

## 五、测试总结

- 测试页面总数: **8**
- 正常加载: **7**
- 加载失败: **1**
- 严重Bug: **7**
- 高优先级Bug: **0**
- 控制台消息: **40**