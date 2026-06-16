# frontend/ — V3 脚手架 + 基础设施

> 按 [docs/V3_ARCHITECTURE_REDESIGN.md](../docs/V3_ARCHITECTURE_REDESIGN.md) §4.3 + §9 创建的脚手架。
> 旧项目参考: `I:\Project\lianghua\backend\web\frontend`。
>
> **当前阶段（V2.5 / 2026-06）**：
> - ✅ V2 业务架构（8 领域）已就位
> - ✅ V3 视觉栈（Quant Terminal Pro）已引入（Tailwind + shadcn/ui + lucide-react + 量子背景）
> - ✅ market-data 领域端到端实现（K线 + 自选股 + 快速下单 + 后端 v2.7 API 对接）
> - ⬜ factor / strategy / backtest / portfolio / monitor / report / risk：仅 stub 占位

## 状态

- ✅ 目录结构（V3 §9.2 + 8 领域 + V3 视觉栈）
- ✅ 基础设施（HTTP / WS / 状态 / 主题 / 测试 / 类型 / React Query）
- ✅ orval / Vite / Vitest / Biome 完整配置
- ✅ V3 视觉栈（Tailwind CSS 3.4 + shadcn/ui 1.x + Radix UI + lucide-react + framer-motion）
- ✅ Web Worker 粒子背景（QuantumBackground + Comlink）
- ✅ 路由层：react-router-dom v6 + 8 领域 React.lazy
- ✅ market-data 端到端：WatchlistPanel + ChartPanel + OrderPanel + 自选股持久化
- ⬜ factor / strategy / backtest / portfolio / monitor / report / risk 端到端
- ⬜ CI frontend:build job（V3 视觉栈启用后由 frontend_probe.py 自动识别）

## 视觉栈版本说明

| 阶段 | 视觉栈 | 适用页面 | 文档 |
|---|---|---|---|
| V2.0 | MUI 5 + Emotion | 旧页面（KLineView 等） | docs/V3_ARCHITECTURE_REDESIGN.md |
| V3.0 | **Tailwind 3.4 + shadcn/ui + Radix UI + lucide-react** | market-data 等新页面 | [docs/ui/06_UI设计方案_Quant_Terminal_Pro.md](../docs/ui/06_UI设计方案_Quant_Terminal_Pro.md) |
| V3.0 渲染架构 | 4 层分层 + Web Worker 粒子 | 全局 | [docs/ui/07_渲染架构设计_Quant_Terminal_Pro.md](../docs/ui/07_渲染架构设计_Quant_Terminal_Pro.md) |

V2 与 V3 视觉栈**可共存**；新页面统一 V3，旧页面不强制迁移。详细规范见 [.trae/rules/02-frontend-react.md §0/§7](../.trae/rules/02-frontend-react.md)。

## 文件清单

### 配置（根目录）

| 文件 | 用途 |
|---|---|
| `package.json` | V2 24 个依赖 + V3 新增 18 个依赖（Tailwind / Radix / lucide / framer-motion / Comlink / Monaco / nuqs / RHF / Zod 等） + 10 个 scripts |
| `tsconfig.json` + `tsconfig.node.json` | 别名 `@app @domains @shared @infrastructure` |
| `vite.config.ts` | `/api /ws` 代理 5023；`base: '/react/'`；chunk 拆分；WS 错误静默 |
| `tailwind.config.ts` | **🆕 V3 Quantum 主题**（颜色 token、渐变、光晕、动画、字体） |
| `postcss.config.js` | **🆕 V3** Tailwind + Autoprefixer 编译链 |
| `orval.config.ts` | OpenAPI → React Query hooks 生成 |
| `vitest.config.ts` | jsdom + 共享 alias + 覆盖率 |
| `biome.json` | Lint + Format 合并（lineWidth 120） |
| `index.html` | Vite 入口（🆕 引入 Inter / JetBrains Mono / Space Grotesk 字体） |

### 基础设施（src/）

```
src/
├── main.tsx                                    # 入口: Query/Tooltip/Router Provider + QuantumBackground
├── app/
│   ├── AppLayout.tsx                           # 🆕 V3 三栏布局（TopBar + Outlet + StatusBar）
│   ├── PageFallback.tsx                        # 🆕 V3 路由级 lazy fallback（量子渐变 + Skeleton）
│   ├── DomainPageShell.tsx                     # 🆕 V3 7 领域占位壳
│   ├── layout/{TopBar,StatusBar}.tsx           # 🆕 V3 导航 + 系统状态条
│   ├── api/                                    # BFF 路由 (V3 §4.3.1)
│   └── pages/                                  # 旧 pages 占位
│
├── shared/                                     # 跨领域共享
│   ├── services/
│   │   ├── apiClient.ts                        # axios + 自动解包 {code,data,message}
│   │   └── wsService.ts                        # WS 单例：自动重连/心跳
│   ├── config/
│   │   ├── constants.ts                        # COLORS / LAYOUT / API_BASE_URL / STALENESS
│   │   └── domainNav.ts                        # 🆕 V3 8 领域导航配置
│   ├── styles/
│   │   └── theme.css                           # 🆕 V3 HSL CSS Variables + 全局样式
│   ├── components/
│   │   ├── ui/                                 # 🆕 V3 shadcn/ui 基础组件
│   │   │   ├── Button.tsx, Card.tsx, Input.tsx, Tabs.tsx, Badge.tsx,
│   │   │   ├── Tooltip.tsx, Dialog.tsx, Select.tsx, Skeleton.tsx,
│   │   │   ├── Label.tsx, Separator.tsx, index.ts
│   │   └── quantum/                            # 🆕 V3 量子特色组件
│   │       ├── QuantumBackground.tsx           # Web Worker 粒子背景
│   │       ├── particleWorker.ts               # Worker 脚本（Comlink 通信）
│   │       ├── GlassPanel.tsx                  # 玻璃态面板
│   │       ├── QuantumText.tsx                 # 量子渐变文字
│   │       └── index.ts
│   ├── store/
│   │   ├── uiStore.ts                          # sidebar / theme
│   │   ├── useAppStore.ts                      # WS status / progress / loading
│   │   └── useNotificationStore.ts             # toast 队列
│   ├── hooks/
│   │   ├── useApi.ts                           # useApiQuery / useApiMutation 包装
│   │   ├── useDebounce.ts
│   │   ├── useLocalStorage.ts
│   │   └── useWebSocket.ts                     # 绑定 wsService + useAppStore
│   ├── types/
│   │   ├── api.ts                              # ApiResponse<T> + ApiError class
│   │   ├── errorCodes.ts                       # 枚举 + i18n 错误消息
│   │   └── common.ts                           # WsStatus / Toast / Market / ...
│   ├── utils/
│   │   ├── format.ts                           # 数字/百分比/成交量(亿/万)/时间
│   │   ├── formatters.ts                       # 股票代码/收益率/Sharpe/MaxDD
│   │   ├── cn.ts                               # 🆕 V3 clsx + tailwind-merge
│   │   └── index.ts
│   │
│   ├── domains/                                # 🆕 V2.5 8 领域
│   │   ├── market-data/                        # ✅ 端到端实现
│   │   │   ├── engine/                         # KLineChartEngine.tsx（纯渲染内核）
│   │   │   ├── adapters/                       # 7 个 ChartTypeAdapter + Registry
│   │   │   ├── markets/                        # 3 个市场配置 + Registry
│   │   │   ├── components/
│   │   │   │   ├── KLineChartContainer.tsx     # 业务装配
│   │   │   │   ├── ChartPanel.tsx              # 🆕 V3 三栏中栏
│   │   │   │   ├── WatchlistPanel.tsx          # 🆕 V3 三栏左栏
│   │   │   │   ├── OrderPanel.tsx              # 🆕 V3 三栏右栏（玻璃态 + 后端 portfolio API）
│   │   │   │   ├── KLineView.tsx               # v2 兼容页（MUI 5）
│   │   │   │   ├── PeriodSelector.tsx
│   │   │   │   ├── ChartTypeSelector.tsx
│   │   │   │   └── ComingSoon.tsx
│   │   │   ├── hooks/
│   │   │   │   ├── useKLineQuery.ts            # React Query 包装 GET /api/v1/market-data/kline
│   │   │   │   ├── useKLineSummary.ts          # React Query 包装 GET /api/v1/market-data/summary
│   │   │   │   └── usePortfolioHooks.ts        # React Query 包装 /api/v1/portfolio/*
│   │   │   ├── services/
│   │   │   │   ├── klineApi.ts                 # 对接后端 v2.7 (rows + kline_type)
│   │   │   │   └── portfolioApi.ts             # 对接后端 v2.7 (submit/execute/cancel/list)
│   │   │   ├── store/
│   │   │   │   └── useWatchlistStore.ts        # 🆕 Zustand + persist（localStorage）
│   │   │   ├── pages/
│   │   │   │   └── MarketDataPage.tsx          # 🆕 V3 领域页面入口
│   │   │   ├── types/                          # KLineDataPoint, KLinePeriod, ChartTypeVariant, IndicatorType
│   │   │   ├── engine/types.ts                 # TradeMarker, OverlayLine, CrosshairUpdate
│   │   │   └── index.ts
│   │   ├── factor/pages/FactorPage.tsx         # 🆕 V3 占位
│   │   ├── strategy/pages/StrategyPage.tsx     # 🆕 V3 占位
│   │   ├── backtest/pages/BacktestPage.tsx     # 🆕 V3 占位
│   │   ├── portfolio/pages/PortfolioPage.tsx   # 🆕 V3 占位
│   │   ├── monitor/pages/MonitorPage.tsx       # 🆕 V3 占位
│   │   ├── report/pages/ReportPage.tsx         # 🆕 V3 占位
│   │   └── risk/pages/RiskPage.tsx             # 🆕 V3 占位
│
├── infrastructure/
│   ├── api/
│   │   ├── customInstance.ts                   # orval mutator（复用 apiClient）
│   │   └── generated/                          # orval 生成（不要手改）
│   ├── cache/
│   │   └── queryClient.ts                      # React Query client
│   └── monitoring/                             # OpenTelemetry（V3 §9.2）
│
└── test/
    └── setup.ts                                # jsdom + jest-dom matchers
```

## 基础设施清单（按"可独立运行"组织）

| 类别 | 文件 | 状态 | 备注 |
|---|---|---|---|
| **HTTP** | `shared/services/apiClient.ts` | ✅ 完成 | 232 行；与旧项目等价；自动解包 + 业务错误抛 `ApiError` |
| **HTTP** | `infrastructure/api/customInstance.ts` | ✅ 完成 | orval mutator，桥接 apiClient |
| **WS** | `shared/services/wsService.ts` | ✅ 完成 | 单例 + 重连(指数退避) + 心跳 + 状态广播 |
| **WS** | `shared/hooks/useWebSocket.ts` | ✅ 完成 | React 绑定，状态从 useAppStore 读 |
| **State** | `shared/store/useAppStore.ts` | ✅ 完成 | WS status / progress / loading / current page |
| **State** | `shared/store/useNotificationStore.ts` | ✅ 完成 | Toast 队列 + `notify()` 全局函数 |
| **State** | `shared/store/uiStore.ts` | ✅ 完成 | sidebar / theme |
| **Theme** | `shared/theme/{palette,typography,theme}.ts` | ✅ 完成 | MUI 5 深色主题，V3 与 V2 视觉一致 |
| **Types** | `shared/types/api.ts` | ✅ 完成 | `ApiResponse<T>` + `ApiError` class |
| **Types** | `shared/types/errorCodes.ts` | ✅ 完成 | 枚举与后端 ApiErrorCode 严格一致 |
| **Types** | `shared/types/common.ts` | ✅ 完成 | WsStatus / Toast / Market / ChartTypeVariant |
| **Utils** | `shared/utils/format.ts` | ✅ 完成 | 数字/百分比/亿/万/时间 |
| **Utils** | `shared/utils/formatters.ts` | ✅ 完成 | 股票代码/收益率/Sharpe |
| **Hooks** | `shared/hooks/useApi.ts` | ✅ 完成 | useApiQuery / useApiMutation |
| **Hooks** | `shared/hooks/useDebounce.ts` | ✅ 完成 | 通用 debounce |
| **Hooks** | `shared/hooks/useLocalStorage.ts` | ✅ 完成 | 持久化客户端状态 |
| **Test** | `src/test/setup.ts` | ✅ 完成 | jsdom + jest-dom matchers + IO/Resize mock |
| **Test** | `vitest.config.ts` | ✅ 完成 | jsdom + v8 coverage |
| **Config** | `shared/config/constants.ts` | ✅ 完成 | COLORS / LAYOUT / API / STALENESS |
| **Layout** | `app/AppLayout.tsx` | 占位 | Phase 5 填充 sidebar/header |
| **Entry** | `main.tsx` | 占位 | Phase 5 填充业务路由 |
| **BFF** | `app/api/{backtests,factors}/` | 空 | V3 §4.3.1 BFF 模式，Phase 5 实现 |
| **Pages** | `app/pages/{backtest,factor,strategy,portfolio}/` | 空 | V3 §4.3.1 路由，Phase 5 实现 |
| **Domains** | `domains/{backtest,factor,strategy,portfolio}/` | 空 | V3 §9.2 业务领域，Phase 5 实现 |
| **Monitoring** | `infrastructure/monitoring/` | 空 | V3 §9.2 OpenTelemetry，Phase 5 接入 |

## 继承自旧项目的设计决策

| 决策 | 旧项目位置 | 新项目位置 | 说明 |
|---|---|---|---|
| axios 响应拦截自动解包 | `src/services/apiClient.ts` | `src/shared/services/apiClient.ts` | 移至 `shared/` 共享层 |
| WS 单例 + 自动重连 | `src/services/wsService.ts` | `src/shared/services/wsService.ts` | 同上 |
| React Query client 单例 | `src/config/queryClient.ts` | `src/infrastructure/cache/queryClient.ts` | 移到 infrastructure（V3 §9.2 规定） |
| 主题三件套 (palette/typography/theme) | `src/theme/*` | `src/shared/theme/*` | 移到 shared（视觉系统是横切关注点） |
| Zustand 多 store | `src/stores/*` (9 个) | `src/shared/store/*` (3 个 + 留扩展位) | V3 §9.3 规定"业务状态拆多个"，先建 3 个核心 |
| 错误码集中定义 | `src/types/errorCodes.ts` | `src/shared/types/errorCodes.ts` | 移到 shared/types |
| Vite base `/react/` | `vite.config.ts` | `vite.config.ts` | **保留**：FastAPI 静态挂在 `/react/`，前端 base 必须匹配 |
| Vite proxy /api + /ws | `vite.config.ts` | `vite.config.ts` | 端口 5023（与 start.py WEB_PORT 一致） |
| 测试 jsdom + jest-dom | `src/test/setup.ts` | `src/test/setup.ts` | 同步（mock IO/Resize/matchMedia 是相同痛点） |
| biome lineWidth 120 | `biome.json` | `biome.json` | 旧项目已验证，保留 |

## 与 V3 文档的偏差

| V3 文档说 | 实际做 | 原因 |
|---|---|---|
| `src/app/(main)/` Next.js 路由组 | `src/app/pages/` + `AppLayout.tsx` | 本项目用 Vite + react-router-dom，**不是 Next.js**。App Router 在 Vite 下没有意义 |
| `src/app/api/` Next.js Route Handlers | 空目录占位 | 同样原因；BFF 模式可由 FastAPI 端聚合实现，不一定需要前端 route handler |
| Vite build → `dist/` | Vite build → `backend/web/static/react/` | 旧项目 + V2 start.py 都期望 React 构建产物在后端 `static/react/`，**保留**这条以兼容启动链路 |

## 旧项目 `lianghua\backend\web\frontend` 可借鉴但**不直接照搬**的部分

| 旧项目内容 | 处置 |
|---|---|
| `src/api/generated.ts` (orval 产物) | **不复制**；新项目跑 `pnpm run orval` 自动生成 |
| `src/components/{centerPanel,common,layout}/` | 不复制；V3 §4.3.1 按 `domains/{x}/components/` 重组 |
| `src/features/{alert,event,factor-hub,finance,holdings,indicators,kline,note,stats,stockList,trades}/` | **不复制**；V3 §9.2 边界上下文与 V2 features 不一致，按 V3 的 backtest/factor/strategy/portfolio 重新组织 |
| `src/types/*.ts` (29 个业务类型) | 暂不复制；Phase 5 业务实现时按 `domains/{x}/types/` 重新建 |
| `src/lib/transforms/` | 暂不复制；Phase 5 转 `domains/{x}/utils/` |
| `src/lib/storage/` | 暂不复制；Phase 5 转 `shared/lib/storage/` 或 `shared/store/` |
| `src/stores/` (9 个业务 store) | 暂不复制；V3 §9.3 重新规划 |

## 本地开发

```bash
# 装依赖
pnpm install

# 类型检查
pnpm run typecheck

# Lint + Format
pnpm run check
pnpm run check:fix

# 跑 orval 生成 API 客户端
# (需先 python start.py 导出 backend/web/frontend/openapi-spec.json)
pnpm run orval

# 跑测试
pnpm run test
pnpm run test:coverage

# Dev server
pnpm run dev
# → http://localhost:3000
# Vite proxy /api → 127.0.0.1:5023
# Vite proxy /ws  → ws://127.0.0.1:5023

# 生产构建（产物落到 backend/web/static/react/，FastAPI 可直接 serve）
pnpm run build
```

## CI 同步性

`scripts/ci/frontend_probe.py` 检测 `frontend/package.json` 后会校验版本号基线 + V3 视觉栈指纹：

```bash
python scripts/ci/frontend_probe.py --frontend-dir I:/Project/lianghuaV2/frontend
# Found N declared dependencies
# [OK] V3 视觉栈指纹识别成功 (tailwind.config.ts + postcss + theme.css)
# [OK] 8 领域目录全部就位 (market-data/factor/strategy/backtest/portfolio/monitor/report/risk)
# [OK] frontend probe passed: stack matches README baseline
```

**V3 视觉栈依赖白名单**（optional 但已声明时被校验）：
- `tailwindcss ^3.4.0`
- `@radix-ui/react-slot ^1.0.0` 等 shadcn/ui 基础
- `lucide-react ^0.460.0`
- `class-variance-authority ^0.7.0`
- `clsx ^2.0.0` / `tailwind-merge ^2.0.0`
- `framer-motion ^11.0.0`
- `@monaco-editor/react ^4.0.0`
- `comlink ^4.0.0`（QuantumBackground WebWorker）
- `nuqs ^2.0.0`（URL 状态）
- `react-hook-form ^7.0.0` + `zod ^3.0.0`（表单 + 校验）

**.gitlab-ci.yml / .gitea-ci/workflow.yaml** 已新增 `frontend:build` job：
- 缺 pnpm 时静默跳过（`allow_failure: true`）
- 装好 pnpm 后自动跑 `pnpm install --frozen-lockfile && pnpm typecheck && pnpm build`
