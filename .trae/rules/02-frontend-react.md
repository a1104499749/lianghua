---
alwaysApply: false
globs: frontend/src/**/*.{ts,tsx}
---

# 前端 React/TypeScript 开发规范（V3 — SmartWorkspace）

依据：
- [docs/API架构升级/前端DDD架构与各领域设计-v2.md](../../docs/API架构升级/前端DDD架构与各领域设计-v2.md)
- [docs/ui/10_UI线框设计_SmartWorkspace_v3.md](../../docs/ui/10_UI线框设计_SmartWorkspace_v3.md)
- [docs/ui/10_渲染架构设计_SmartWorkspace_v3.md](../../docs/ui/10_渲染架构设计_SmartWorkspace_v3.md)

## 0. V3 SmartWorkspace 架构（无向后兼容）

V3 在 V2 业务架构（8 领域）不变前提下，**完全替换** V2 视觉栈（MUI 5）为 SmartWorkspace 视觉栈。**V2 与 V3 不共存**，所有页面统一 V3。

| 层 | V2（已废除） | V3（SmartWorkspace） |
|---|---|---|
| 组件基础 | ~~MUI 5 + Emotion~~ | **shadcn/ui (Radix UI) + Tailwind CSS** |
| 图标 | ~~MUI Icons~~ | **lucide-react** |
| 动效 | framer-motion | **framer-motion**（沿用） |
| 工具函数 | clsx | **clsx + tailwind-merge + cva** |
| 颜色 token | ~~MUI theme.palette~~ | **HSL CSS Variables + Tailwind 主题** |
| 字体 | ~~Roboto~~ | **Inter (sans) + JetBrains Mono (mono) + Space Grotesk (display)** |
| 背景 | 纯色 | **QuantumBackground (Web Worker 粒子) + 玻璃态** |
| K 线渲染 | — | **Lightweight Charts v5** |
| 面板分栏 | — | **react-resizable-panels v4** |
| 视觉特色 | — | **量子渐变 / 光晕 / 玻璃态 / 动态粒子** |

**核心原则**：
- ❌ **禁止 V2 兼容代码**（V2 组件、Page 协调器、`features/` 目录、`set_xxx_deps` 等）
- ✅ 业务架构（DDD 8 领域）严格遵循 v2 文档
- ✅ 共享基础组件落在 `src/shared/components/{ui,quantum}/`
- ✅ URL 作为 `currentDomain` 单一数据源（AppLayout 通过 `useLocation` 解析）

### 0.1 技术栈版本约束（v3 — 不妥协版本基线）

依据 [docs/技术栈升级-2026-06-16.md](../../docs/技术栈升级-2026-06-16.md) + V3 SmartWorkspace 文档，前端**所有版本号必须锁死**：

| 包 | 锁版本 | 约束原因 |
|---|---|---|
| `vite` | `^6.3.5` | 唯一与 orval 7.x esbuild 对齐的稳定 Vite major |
| `orval` | `~7.10.0` | 7.x 系列最后稳定版（esbuild `^0.25.1`） |
| `esbuild` | 0.25.x（自动满足） | Vite 6 + orval 7 **自然对齐**，**禁止 override** |
| `@vitejs/plugin-react` | `^4.3.4` | 兼容 Vite 6 API |
| `react` / `react-dom` | `^18.3.1` | React 18 稳定线 |
| `react-router-dom` | `^6.x` | 启用 v7 future flag：`v7_startTransition` + `v7_relativeSplatPath` |
| `lightweight-charts` | `^5.0.0` | K 线 Canvas 渲染核心（v5 API） |
| `react-resizable-panels` | `^4.11.2` | 三栏布局 + K 线左右分栏（v4 API） |
| `@tanstack/react-query` | `^5.59.0` | 服务端状态 |
| `zustand` | `^5.0.14` | 客户端状态（含 `persist` 中间件） |
| `tailwindcss` | `^3.4.15` | V3 视觉栈基础 |
| `@biomejs/biome` | `^2.5.0` | lint + format |

**严禁**：
- ❌ 降级 Vite 到 5.x（esbuild 0.21 与 orval 不兼容）
- ❌ 升级 orval 到 8.x（esbuild 0.28 与 Vite 6 不兼容）
- ❌ 在 `package.json#pnpm` 加 `overrides`（pnpm 9 已废弃此字段；如需覆盖请用 `pnpm-workspace.yaml`）
- ❌ 降级 lightweight-charts 到 v4.x（v5 API 完全不同）
- ❌ 降级 react-resizable-panels 到 v2.x/v3.x（v4 API 完全重构）

### 0.2 BrowserRouter basename（必读）

Vite `base: '/react/'` + FastAPI 静态服务 `/react/` 联合要求 React Router 同步加 `basename="/react/"`：

```tsx
// frontend/src/main.tsx
<BrowserRouter basename="/react/" future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
  ...
</BrowserRouter>
```

**原因**：`<Link to="/market-data">` 不加 basename 时，浏览器 URL 变成 `/market-data`（不在 Vite base 下）→ 404。**任何新代码必须确认 basename 已生效**（在 [scripts/probe_e2e.py](../../scripts/probe_e2e.py) Phase 5 验证）。

### 0.3 react-resizable-panels v4 API（必读）

v4 与 v2/v3 API **完全不同**，禁止混用：

| v2/v3 API | v4 API | 说明 |
|---|---|---|
| `PanelGroup` | `Group` | 容器组件 |
| `PanelResizeHandle` | `Separator` | 拖拽分隔条 |
| `direction="vertical"` | `orientation="vertical"` | 方向 prop |
| `onLayout={(sizes: number[]) => ...}` | `onLayoutChanged={(layout: Layout) => ...}` | 回调参数从数组变对象 |
| `defaultSize={12}` (number=%) | `defaultSize="12%"` (string) 或 `number` (px) | 支持百分比字符串 |
| `minSize={5}` (number=%) | `minSize="5%"` (string) | 同上 |

```tsx
import { Group, Panel, Separator } from 'react-resizable-panels';

<Group orientation="vertical" className="flex-1">
  <Panel defaultSize="12%" minSize="5%" maxSize="25%">
    <MarketInsight />
  </Panel>
  <Separator className="h-1.5 bg-border hover:bg-quantum-blue/50 cursor-row-resize" />
  <Panel minSize="30%">
    <KLineWorkspace />
  </Panel>
</Group>
```

### 0.4 Lightweight Charts v5 API（必读）

v5 与 v4 API **完全不同**：

```tsx
import { createChart, CandlestickSeries, LineSeries } from 'lightweight-charts';

const chart = createChart(container, { /* options */ });
const series = chart.addSeries(CandlestickSeries, { /* options */ });
series.setData(candleData);
series.setMarkers(markers);  // v5: 通过 series.setMarkers
```

## 1. 目录布局（V3 SmartWorkspace）

```
frontend/src/
├── main.tsx                        # Query + Tooltip + Router Provider（8 领域路由 element={null}）
├── app/
│   ├── AppLayout.tsx               # V3 三栏布局：URL → currentDomain 单一数据源
│   ├── components/
│   │   ├── TopBar.tsx              # 顶部栏（市场切换 / 全局搜索 / 状态指示）
│   │   ├── LeftSidebar.tsx         # 左栏：8 领域导航
│   │   ├── CenterPanel.tsx         # 中栏：MarketInsight + KLineWorkspace + FeatureContent（三段可拖拽）
│   │   ├── RightPanel.tsx          # 右栏：SmartContextPanel（按 currentDomain 切换）
│   │   └── StatusBar.tsx           # 底部状态栏
│   └── layout/                     # （保留兼容，新代码用 components/）
├── domains/                        # 8 个领域
│   ├── market-data/                # ✅ 端到端实现（首屏完整）
│   │   ├── engine/KLineChartEngine.tsx  # 纯渲染内核（Lightweight Charts v5）
│   │   ├── components/
│   │   │   ├── FeatureContent.tsx       # V3 中栏底部：自选股 + 详情
│   │   │   ├── SmartContextPanel.tsx    # V3 右栏：股票详情 + 板块 + 资金
│   │   │   ├── KLineChartContainer.tsx  # 唯一含 store bridge
│   │   │   ├── KLineChartArea.tsx       # K 线区域（Toolbar + Chart + Legend）
│   │   │   ├── KLineToolbar.tsx         # 工具栏（周期 / 指标 / 复权）
│   │   │   ├── MarkerRenderer.tsx       # markers 渲染器
│   │   │   └── WatchlistPanel.tsx       # 自选股列表
│   │   ├── hooks/useKLineQuery.ts       # K 线 React Query
│   │   ├── services/klineApi.ts         # K 线 API（走 apiClient）
│   │   ├── store/
│   │   │   ├── useKLineDataStore.ts     # K 线业务状态
│   │   │   └── useWatchlistStore.ts     # 自选股（持久化）
│   │   ├── types/KLinePeriod.ts         # 周期类型
│   │   └── utils/
│   ├── factor/                     # 骨架（FeatureContent + SmartContextPanel）
│   ├── strategy/                   # 骨架
│   ├── backtest/                   # 骨架
│   ├── portfolio/                  # 骨架
│   ├── monitor/                    # 骨架
│   ├── report/                     # 骨架
│   └── risk/                       # 骨架
├── shared/                         # 跨领域共享
│   ├── services/{apiClient,wsService}.ts
│   ├── config/
│   │   ├── constants.ts
│   │   ├── domainNav.ts            # 8 领域导航配置
│   │   ├── featureContentRegistry.ts  # 8 领域 FeatureContent lazy 注册表
│   │   └── smartContextRegistry.ts    # 8 领域 SmartContext lazy 注册表
│   ├── components/
│   │   ├── ui/                     # shadcn/ui 基础组件
│   │   ├── quantum/                # V3 量子特色组件
│   │   └── kline/                  # K 线共享组件（MarketInsight / MarkerLegend / KLineSection / KLineCollapseBar / KLineWorkspace）
│   ├── styles/theme.css            # V3 HSL CSS Variables + 全局样式
│   ├── store/
│   │   ├── useGlobalStore.ts       # currentDomain + 布局状态
│   │   ├── useAppStore.ts          # wsStatus 等全局应用状态
│   │   ├── useKLineLayoutStore.ts  # K 线 UI 状态（折叠/分栏比例/markers 过滤）
│   │   └── useNotificationStore.ts
│   ├── hooks/
│   │   ├── useApi.ts
│   │   ├── useDebounce.ts
│   │   ├── useLocalStorage.ts
│   │   ├── useWebSocket.ts
│   │   └── useKLineMarkers.ts      # BFF 聚合 markers
│   ├── types/{api,errorCodes,common,kline}.ts
│   └── utils/{cn,format,formatters,index,markerClustering}.ts
├── infrastructure/                 # 最底层
│   ├── api/{customInstance.ts, generated/}
│   ├── bff/klineMarkers.ts         # BFF 聚合客户端
│   ├── cache/{queryClient,queryKeys}.ts
│   └── monitoring/
└── test/setup.ts                   # vitest jsdom
```

**V3 已废除的 V2 路径**（禁止再创建）：
- ❌ `app/PageFallback.tsx` / `app/DomainPageShell.tsx`
- ❌ `domains/{x}/pages/*.tsx`（V3 不用 Page 协调器，URL 直接驱动 currentDomain）
- ❌ `domains/market-data/components/{ChartPanel,ChartTypeSelector,ComingSoon,KLineView,OrderPanel,PeriodSelector}.tsx`
- ❌ `domains/market-data/hooks/{useKLineSummary,usePortfolioHooks}.ts`
- ❌ `domains/market-data/services/portfolioApi.ts`
- ❌ `shared/hooks/{useDomainReady,backendReadiness}.ts`
- ❌ `shared/services/backendReadiness.ts`

## 2. 8 个领域 = 后端 8 个 contexts 1:1 镜像

| 前端 | 后端 | 1:1 |
|---|---|---|
| `domains/market-data/` | `domains/market_data/` | ✅ |
| `domains/factor/` | `domains/factor/` | ✅ |
| `domains/strategy/` | `domains/strategy/` | ✅ |
| `domains/backtest/` | `domains/backtest/` | ✅ |
| `domains/portfolio/` | `domains/portfolio/` | ✅（v1 缺，v2 新增） |
| `domains/monitor/` | `domains/alert/` | ✅（UX 命名差异） |
| `domains/report/` | `domains/report/` | ✅（v2.7 独立域，v1 嵌入 backtest） |
| `domains/risk/` | `domains/risk/` | ✅（v1 嵌入 strategy，v2 独立） |

## 3. V3 SmartWorkspace 三栏布局（URL 驱动）

```
┌─────────────────────────────────────────────────────────────────┐
│ TopBar（市场切换 / 全局搜索 / WS 状态 / 时间）                    │
├──────────┬──────────────────────────────────────────────┬───────┤
│          │ MarketInsight（市场消息面，可折叠）             │       │
│          ├──────────────────────────────────────────────┤       │
│ Left     │ KLineWorkspace（K 线 + 自选股，左右可拖拽）     │ Right │
│ Sidebar  │  ├─ KLineChartArea（Toolbar + Chart + Legend）│ Panel │
│ （8 领域 │  └─ WatchlistPanel / 折叠态                    │       │
│  导航）   ├──────────────────────────────────────────────┤       │
│          │ FeatureContent（按 currentDomain 切换）        │       │
│          │  ├─ market-data: 自选股 + 详情                  │       │
│          │  └─ 其他 7 领域: 骨架（FeatureContent.tsx）    │       │
├──────────┴──────────────────────────────────────────────┴───────┤
│ StatusBar（连接状态 / 当前股票 / 时间 / 版本）                    │
└─────────────────────────────────────────────────────────────────┘
```

**核心数据流**：
```
URL（useLocation）
  ↓ parseDomainFromPath
useGlobalStore.currentDomain
  ↓
LeftSidebar（高亮当前领域）
CenterPanel（FeatureContent 注册表切换）
RightPanel（SmartContext 注册表切换）
```

**关键文件**：
- [app/AppLayout.tsx](../../frontend/src/app/AppLayout.tsx) — URL → currentDomain 单一数据源
- [shared/config/featureContentRegistry.ts](../../frontend/src/shared/config/featureContentRegistry.ts) — 8 领域 FeatureContent lazy 注册
- [shared/config/smartContextRegistry.ts](../../frontend/src/shared/config/smartContextRegistry.ts) — 8 领域 SmartContext lazy 注册
- [shared/config/domainNav.ts](../../frontend/src/shared/config/domainNav.ts) — 8 领域导航配置

## 4. Container / Engine 分层（market-data 范例）

```
┌────────────────────────────────────┐
│ KLineChartEngine.tsx               │  ← 纯渲染：Lightweight Charts v5
│  - 不知道 store                    │    props: data, markers, overlayLines
│  - 不依赖业务数据从哪来              │    → 直接搬
└────────────────────────────────────┘
                ↑ props
┌────────────────────────────────────┐
│ KLineChartContainer.tsx            │  ← 业务装配
│  - useKLineQuery（调后端 API）       │    唯一含 store bridge
│  - MarketRegistry（市场配置）        │
│  - tradeMarkers（从 portfolio）     │
└────────────────────────────────────┘
                ↑ props
┌────────────────────────────────────┐
│ KLineChartArea / WatchlistPanel    │  ← V3 视觉层
│  - 不调 API                        │    props: code, period, chartType
│  - 数据全部 props 传入               │
└────────────────────────────────────┘
```

- **Engine 不知道 store**：所有数据走 props，未来 backtest/factor/strategy 复用同一 Engine
- **Container 唯一桥接**：业务 store ↔ 纯 props
- **V3 视觉层**与**业务层**完全解耦

## 5. orval + customInstance（保留 v2 范式）

- `orval.config.ts` 输出到 `src/infrastructure/api/generated/`
- `src/infrastructure/api/customInstance.ts` 调用 `src/shared/services/apiClient.ts` 自动解包 `{code, data, message}`
- 业务 hook：`import { useGetXxxApiXxx } from '@/infrastructure/api/generated'`
- **禁止**手写 `services/xxxService.ts`（除 `apiClient.ts` + `wsService.ts`）

**例外（market-data 范例）**：
当 orval 尚未生成或后端 schema 未稳定时，领域可临时手写 `services/klineApi.ts`，但**必须**走 `apiClient` 而不是直接 `import axios`。

## 6. 状态分层（V3 三层拆分）

| 状态 | 位置 | 工具 |
|---|---|---|
| 服务端状态 | `domains/{x}/hooks/` | React Query（orval 生成） |
| 全局导航 + 布局 | `shared/store/useGlobalStore` | Zustand（currentDomain + 布局状态） |
| K 线 UI 状态 | `shared/store/useKLineLayoutStore` | Zustand + persist（折叠/分栏/markers 过滤） |
| K 线业务状态 | `domains/market-data/store/useKLineDataStore` | Zustand（周期/指标/复权） |
| 自选股 | `domains/market-data/store/useWatchlistStore` | Zustand + persist |
| 全局应用状态 | `shared/store/useAppStore` | Zustand（wsStatus 等） |
| 通知 | `shared/store/useNotificationStore` | Zustand |

**V3 状态拆分原则**：
- `useGlobalStore` 只管导航 + 布局（currentDomain / panelCollapsed）
- `useKLineLayoutStore` 只管 K 线 UI（klineCollapsed / klineLeftRightRatio / markerFilters）
- `useKLineDataStore` 只管 K 线业务（period / indicators / adjust / chartType）
- **禁止**把业务状态塞进 `useGlobalStore`

## 7. 跨领域调用

```typescript
// strategy 调 risk（信号 → 风控校验 → 下单）
import { useRiskCheck } from '@domains/risk/hooks/useRiskCheck';
const { mutate } = useStrategySignal();
mutate(signal, {
  onSuccess: () => {
    const riskResult = await riskCheck.checkSignal(signal);
    if (!riskResult.passed) throw new RiskRejectError(riskResult.reason);
  },
});
```

**反模式**：
- ❌ `domains/strategy/utils/calculateSharpe.ts`（风险算法应放 risk 领域）
- ❌ `domains/portfolio/components/RiskMetricsPanel.tsx`（应在 risk 领域，portfolio 调 `useRiskMetrics()`）
- ❌ risk 领域 import 任何其他领域（risk 是被调用方，不是调用方）
- ❌ `domains/market-data/components/OrderPanel.tsx` 调 `domains/portfolio/api` —— 必须通过 `applications/` 后端编排，前端只调 `apiClient`(`/api/v1/portfolio/orders/submit`)

## 8. V3 视觉栈规范（Tailwind + shadcn/ui）

### 8.1 颜色 Token

**只使用 Tailwind 主题 token，禁止硬编码颜色**：

```tsx
// ✅ 推荐
<div className="bg-deep-space text-quantum-blue-light" />
<div className="bg-quantum-loss/20" />  // /<opacity> 透明度

// ❌ 禁止
<div className="bg-[#0A0E27] text-[#00D4FF]" />
<div style={{ color: 'red' }} />
```

**Quantum 主题颜色（已定义在 `tailwind.config.ts`）**：
- `quantum-blue` / `quantum-blue-light`：主色（蓝→青）
- `quantum-purple` / `quantum-purple-light`：辅色（紫→品红）
- `quantum-growth` (绿) / `quantum-loss` (红)：涨跌
- `deep-space` / `deep-space-2` / `deep-space-surface` / `deep-space-border`：背景
- `text-primary` / `text-secondary` / `text-tertiary`：文字
- 字体：`font-display` (Space Grotesk) / `font-mono` (JetBrains Mono) / `font-sans` (Inter)

### 8.2 玻璃态 + 光晕

- 玻璃态：用 `GlassPanel` 组件（`backdrop-blur` + 半透明）
- 光晕：用 Tailwind `shadow-glow-{blue,purple,red}` 系列
- 渐变：用 `bg-gradient-quantum` / `bg-gradient-primary` / `bg-gradient-secondary`

### 8.3 组件规范

| 类型 | 位置 | 范式 |
|---|---|---|
| shadcn/ui 基础组件 | `shared/components/ui/` | 函数组件 + `cva` 定义 variants + 透传 ref |
| Quantum 特色组件 | `shared/components/quantum/` | 函数组件 + Web Worker 通信（如 `QuantumBackground`） |
| K 线共享组件 | `shared/components/kline/` | 跨领域复用的 K 线 UI（MarketInsight / MarkerLegend 等） |
| 业务容器组件 | `domains/{x}/components/` | 函数组件 + React Query + 不写 API 直接调用 |
| FeatureContent | `domains/{x}/components/FeatureContent.tsx` | V3 中栏底部组件（按 currentDomain 切换） |
| SmartContextPanel | `domains/{x}/components/SmartContextPanel.tsx` | V3 右栏组件（按 currentDomain 切换） |

**cva 范例**（`shared/components/ui/Button.tsx`）：

```tsx
const buttonVariants = cva(
  'inline-flex items-center justify-center rounded-md transition-all',
  {
    variants: {
      variant: {
        default: 'bg-primary text-primary-foreground hover:bg-primary/90',
        quantum: 'bg-gradient-quantum text-white shadow-glow-purple',
      },
      size: { default: 'h-10 px-4', sm: 'h-8 px-3' },
    },
    defaultVariants: { variant: 'default', size: 'default' },
  }
);
```

### 8.4 性能规范

- **Web Worker 隔离**：粒子计算、实时计算放 `*.worker.ts`，主线程只渲染
- **代码分割**：8 领域 FeatureContent + SmartContextPanel 必须 `React.lazy` 懒加载（通过注册表）
- **渲染优化**：列表用 `React.memo` + `useMemo` 稳定引用
- **可见性暂停**：`document.hidden` 时停 `requestAnimationFrame` / 停 WS 订阅

## 9. 命名规范

| 类型 | 规范 | 示例 |
|---|---|---|
| 组件文件 | PascalCase.tsx | `KLineChart.tsx` |
| 工具/Hook | camelCase.ts | `useApi.ts`, `formatDate.ts` |
| 业务 Hook | `domains/{x}/hooks/useXxx.ts` | `useFactor.ts`, `useTrades.ts` |
| 业务组件 | `domains/{x}/components/Xxx.tsx` | `FactorList.tsx` |
| FeatureContent | `domains/{x}/components/FeatureContent.tsx` | 固定文件名（注册表约定） |
| SmartContextPanel | `domains/{x}/components/SmartContextPanel.tsx` | 固定文件名（注册表约定） |
| Props 接口 | 组件名 + Props | `ChartCardProps` |
| 桶出口 | 目录内 `index.ts` | `components/index.ts` |

## 10. 严禁事项

- ❌ 新增 `features/{module}/` 目录（v1 风格）
- ❌ 新增 `services/xxxService.ts`（除 `apiClient.ts` + `wsService.ts`）
- ❌ 在 components/ 直接 `import axios`（必须走 customInstance）
- ❌ 在 store 中发请求或存服务器数据（服务器数据走 React Query）
- ❌ `any` 类型 / `dangerouslySetInnerHTML` / useEffect 缺依赖数组
- ❌ 复用 v1 的 `lib/storage/` `lib/transforms/`（已迁移到 `shared/` 与 `domains/{x}/`）
- ❌ 写 V2 兼容代码（V3 已完全替换 V2，禁止"新旧代码并存"）
- ❌ 改 requirements.txt 加新依赖（必须评审）
- ❌ 把 K线 Engine 写含 store（违反 Container/Engine 分层）
- ❌ 硬编码颜色（必须走 Tailwind 主题 token）
- ❌ 在 V3 页面混用 MUI 5 组件（V3 视觉栈统一 Tailwind + shadcn/ui）
- ❌ 新增 shadcn/ui 组件时复制代码（直接 `Write` 单文件，参考 `shared/components/ui/Button.tsx` 模式）
- ❌ 创建 `domains/{x}/pages/*.tsx`（V3 不用 Page 协调器）
- ❌ 使用 react-resizable-panels v2/v3 API（必须用 v4：`Group`/`Separator`/`orientation`）
- ❌ 使用 lightweight-charts v4 API（必须用 v5）
- ❌ 在 `useGlobalStore` 塞业务状态（业务状态落 `domains/{x}/store/`）

## 11. 端到端开发流

1. 需求 → 查 v2 文档找对应领域
2. 单领域调 `domains/{x}/hooks/`，跨领域先查是否要 application service
3. 后端 API 落地前不写 Container 业务逻辑，只写 Engine/types
4. `pnpm run orval` 自动生成 hook（或手写 `services/*Api.ts` 作为过渡）
5. 改 `pnpm exec tsc/biome/vite build` 三件套全过
6. V3 页面完成后跑 `python scripts/ci/frontend_probe.py` 确认 8 领域目录 + V3 视觉栈指纹

## 12. V3 视觉栈统一原则

- **统一 V3**：所有页面（8 领域）必须用 V3 视觉栈（Tailwind + shadcn/ui）
- **无共存**：V2 (MUI 5) 已完全废除，禁止再引入
- **注册表驱动**：8 领域 FeatureContent + SmartContextPanel 通过 `featureContentRegistry.ts` + `smartContextRegistry.ts` lazy 加载
