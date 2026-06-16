---
alwaysApply: false
globs: frontend/src/**/*.{ts,tsx}
---

# 前端 React/TypeScript 开发规范（V2.5 — V3 视觉栈）

依据：
- [docs/API架构升级/前端DDD架构与各领域设计-v1.md](../../docs/API架构升级/前端DDD架构与各领域设计-v1.md)
- [docs/ui/06_UI设计方案_Quant_Terminal_Pro.md](../../docs/ui/06_UI设计方案_Quant_Terminal_Pro.md)
- [docs/ui/07_渲染架构设计_Quant_Terminal_Pro.md](../../docs/ui/07_渲染架构设计_Quant_Terminal_Pro.md)

## 0. V3 视觉栈概览（Quant Terminal Pro）

V3 在 V2 业务架构不变的前提下，引入新视觉栈。新页面（market-data 等）从 V2 风格（MUI 5 + Emotion）迁移到 V3：

| 层 | V2 (兼容) | V3 (Quant Terminal Pro) |
|---|---|---|
| 组件基础 | MUI 5 + Emotion | **shadcn/ui (Radix UI primitives)** + Tailwind CSS |
| 图标 | MUI Icons | **lucide-react** |
| 动效 | framer-motion | **framer-motion** (沿用) |
| 工具函数 | clsx | **clsx + tailwind-merge + cva** |
| 颜色 token | MUI theme.palette | **HSL CSS Variables + Tailwind 主题** |
| 字体 | Roboto | **Inter (sans) + JetBrains Mono (mono) + Space Grotesk (display)** |
| 背景 | 纯色 | **QuantumBackground (Web Worker 粒子) + 玻璃态** |
| 视觉特色 | — | **量子渐变 / 光晕 / 玻璃态 / 动态粒子** |

**核心原则**：
- V2 与 V3 视觉风格可以共存（旧页面保留 MUI 5，新页面用 V3）
- 业务架构（DDD 8 领域）严格遵循 v1 文档，视觉栈升级**不引入**新领域
- 共享基础组件落在 `src/shared/components/{ui,quantum}/`

### 0.1 技术栈版本约束（v2.7 — 不妥协版本基线）

依据 [docs/技术栈升级-2026-06-16.md](../../docs/技术栈升级-2026-06-16.md)，前端**所有版本号必须锁死**：

| 包 | 锁版本 | 约束原因 |
|---|---|---|
| `vite` | `^6.3.5` | 唯一与 orval 7.x esbuild 对齐的稳定 Vite major |
| `orval` | `~7.10.0` | 7.x 系列最后稳定版（esbuild `^0.25.1`） |
| `esbuild` | 0.25.x（自动满足） | Vite 6 + orval 7 **自然对齐**，**禁止 override** |
| `@vitejs/plugin-react` | `^4.3.4` | 兼容 Vite 6 API |
| `react` / `react-dom` | `^18.3.1` | React 18 稳定线 |
| `react-router-dom` | `^6.x` | 启用 v7 future flag：`v7_startTransition` + `v7_relativeSplatPath` |

**严禁**：
- ❌ 降级 Vite 到 5.x（esbuild 0.21 与 orval 不兼容）
- ❌ 升级 orval 到 8.x（esbuild 0.28 与 Vite 6 不兼容）
- ❌ 在 `package.json#pnpm` 加 `overrides`（pnpm 9 已废弃此字段；如需覆盖请用 `pnpm-workspace.yaml`）

### 0.2 BrowserRouter basename（必读）

Vite `base: '/react/'` + FastAPI 静态服务 `/react/` 联合要求 React Router 同步加 `basename="/react/"`：

```tsx
// frontend/src/main.tsx
<BrowserRouter basename="/react/" future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
  ...
</BrowserRouter>
```

**原因**：`<Link to="/market-data">` 不加 basename 时，浏览器 URL 变成 `/market-data`（不在 Vite base 下）→ 404。**任何新代码必须确认 basename 已生效**（在 [scripts/probe_e2e.py](../../scripts/probe_e2e.py) Phase 5 验证）。

## 1. 目录布局（v1.0 §3 + V3 扩展）

```
frontend/src/
├── main.tsx                        # Query + Tooltip + Router Provider
├── app/
│   ├── AppLayout.tsx               # 三栏布局：TopBar + Outlet + StatusBar
│   ├── PageFallback.tsx            # 路由级 lazy fallback
│   ├── DomainPageShell.tsx         # 7 领域占位壳（统一占位 UI）
│   ├── pages/                      # 路由
│   └── layout/{TopBar,StatusBar}.tsx
├── domains/                        # 8 个领域
│   ├── market-data/                # ✅ 端到端实现（Phase 1）
│   │   ├── engine/                 # KLineChartEngine.tsx（纯渲染内核）
│   │   ├── adapters/               # 7 个 ChartTypeAdapter + Registry
│   │   ├── markets/                # 3 个市场配置 + Registry
│   │   ├── components/
│   │   │   ├── KLineChartContainer.tsx（唯一含 store bridge）
│   │   │   ├── ChartPanel.tsx      # 🆕 V3 三栏中栏
│   │   │   ├── WatchlistPanel.tsx  # 🆕 V3 三栏左栏
│   │   │   ├── OrderPanel.tsx      # 🆕 V3 三栏右栏（玻璃态）
│   │   │   └── KLineView.tsx       # v2 兼容页
│   │   ├── hooks/{useKLineQuery,useKLineSummary,usePortfolioHooks}.ts
│   │   ├── services/{klineApi,portfolioApi}.ts
│   │   ├── store/useWatchlistStore.ts  # 🆕 持久化自选股
│   │   ├── pages/MarketDataPage.tsx    # 🆕 V3 领域页面入口
│   │   ├── types/
│   │   └── utils/
│   ├── factor/pages/FactorPage.tsx
│   ├── strategy/pages/StrategyPage.tsx
│   ├── backtest/pages/BacktestPage.tsx
│   ├── portfolio/pages/PortfolioPage.tsx
│   ├── monitor/pages/MonitorPage.tsx
│   ├── report/pages/ReportPage.tsx
│   └── risk/pages/RiskPage.tsx
├── shared/                         # 跨领域共享
│   ├── services/{apiClient,wsService}.ts
│   ├── config/{constants,domainNav}.ts
│   ├── components/
│   │   ├── ui/                     # shadcn/ui 基础组件（Button/Card/Input/Tabs/...）
│   │   └── quantum/                # V3 量子特色组件（QuantumBackground/GlassPanel/QuantumText）
│   ├── styles/
│   │   └── theme.css               # 🆕 V3 HSL CSS Variables + 全局样式
│   ├── store/{uiStore,useAppStore,useNotificationStore}.ts
│   ├── hooks/{useApi,useDebounce,useLocalStorage,useWebSocket}.ts
│   ├── types/{api,errorCodes,common}.ts
│   └── utils/{cn,format,formatters,index}.ts
├── infrastructure/                 # 最底层
│   ├── api/{customInstance.ts, generated/}
│   ├── cache/queryClient.ts
│   └── monitoring/
└── test/setup.ts                   # vitest jsdom
```

## 2. 8 个领域 = 后端 7 个 contexts + 1:1 镜像

| 前端 | 后端 | 1:1 |
|---|---|---|
| `domains/market-data/` | `domains/market_data/` | ✅ |
| `domains/factor/` | `domains/factor/` | ✅ |
| `domains/strategy/` | `domains/strategy/` | ✅ |
| `domains/backtest/` | `domains/backtest/` | ✅ |
| `domains/portfolio/` | `domains/portfolio/` | ✅（v1 缺，v2 新增） |
| `domains/monitor/` | `domains/alert/` | ✅（UX 命名差异） |
| `domains/report/` | `domains/backtest/report.py` | ✅（UX 拆分） |
| `domains/risk/` | `domains/risk/` | ✅（v1 嵌入 strategy，v2 独立） |

## 3. Container / Engine 分层（market-data 范例）

```
┌────────────────────────────────────┐
│ KLineChartEngine.tsx               │  ← 纯渲染：LWC + 自家抽象
│  - 不知道 store                    │    props: data, markers, overlayLines
│  - 不依赖业务数据从哪来              │    → 直接搬
└────────────────────────────────────┘
                ↑ props
┌────────────────────────────────────┐
│ KLineChartContainer.tsx            │  ← 业务装配：V2 重写
│  - useKLineQuery（调后端 API）       │    唯一含 store bridge
│  - MarketRegistry（市场配置）        │
│  - tradeMarkers（从 portfolio）     │
└────────────────────────────────────┘
                ↑ props
┌────────────────────────────────────┐
│ ChartPanel / WatchlistPanel /      │  ← V3 视觉层
│ OrderPanel                         │    走 Tailwind + shadcn/ui
│  - 不调 API                        │    props: code, period, chartType
│  - 数据全部 props 传入               │
└────────────────────────────────────┘
                ↑ props
┌────────────────────────────────────┐
│ MarketDataPage.tsx                 │  ← V3 页面：编排 3 栏 + store 桥接
│  - useWatchlistStore (Zustand)     │
│  - 三栏布局（CSS Grid 12 列）         │
└────────────────────────────────────┘
```

- **Engine 不知道 store**：所有数据走 props，未来 backtest/factor/strategy 复用同一 Engine
- **Container 唯一桥接**：业务 store ↔ 纯 props
- **adapters 自注册**：加新 chart = 写 1 文件 + import（Registry 自动收录）
- **V3 视觉层**与**V2 业务层**完全解耦，可独立替换

## 4. orval + customInstance（保留 v1 范式）

- `orval.config.ts` 输出到 `src/infrastructure/api/generated/`
- `src/infrastructure/api/customInstance.ts` 调用 `src/shared/services/apiClient.ts` 自动解包 `{code, data, message}`
- 业务 hook：`import { useGetXxxApiXxx } from '@/infrastructure/api/generated'`
- **禁止**手写 `services/xxxService.ts`（除 `apiClient.ts` + `wsService.ts`）

**例外（market-data 范例）**：
当 orval 尚未生成或后端 schema 未稳定时，领域可临时手写 `services/{klineApi,portfolioApi}.ts`，但**必须**走 `apiClient` 而不是直接 `import axios`。

## 5. 状态分层

| 状态 | 位置 | 工具 |
|---|---|---|
| 服务端状态 | `domains/{x}/hooks/` | React Query（orval 生成） |
| 客户端状态 | `shared/store/uiStore` | Zustand |
| 全局应用状态 | `shared/store/useAppStore` | Zustand |
| 通知 | `shared/store/useNotificationStore` | Zustand |
| 业务状态 | `domains/{x}/store/`（按需） | Zustand（持久化用 `zustand/middleware` 的 `persist`） |

## 6. 跨领域调用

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

## 7. V3 视觉栈规范（Tailwind + shadcn/ui）

### 7.1 颜色 Token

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

### 7.2 玻璃态 + 光晕

- 玻璃态：用 `GlassPanel` 组件（`backdrop-blur` + 半透明）
- 光晕：用 Tailwind `shadow-glow-{blue,purple,red}` 系列
- 渐变：用 `bg-gradient-quantum` / `bg-gradient-primary` / `bg-gradient-secondary`

### 7.3 组件规范

| 类型 | 位置 | 范式 |
|---|---|---|
| shadcn/ui 基础组件 | `shared/components/ui/` | 函数组件 + `cva` 定义 variants + 透传 ref |
| Quantum 特色组件 | `shared/components/quantum/` | 函数组件 + Web Worker 通信（如 `QuantumBackground`） |
| 业务容器组件 | `domains/{x}/components/` | 函数组件 + React Query + 不写 API 直接调用 |
| 业务页面 | `domains/{x}/pages/` | 编排容器组件 + store 桥接 + 路由级 layout |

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

### 7.4 性能规范

- **Web Worker 隔离**：粒子计算、实时计算放 `*.worker.ts`，主线程只渲染
- **代码分割**：8 领域页面必须 `React.lazy` 懒加载
- **渲染优化**：列表用 `React.memo` + `useMemo` 稳定引用
- **可见性暂停**：`document.hidden` 时停 `requestAnimationFrame` / 停 WS 订阅

## 8. 命名规范

| 类型 | 规范 | 示例 |
|---|---|---|
| 组件文件 | PascalCase.tsx | `KLineChart.tsx` |
| 工具/Hook | camelCase.ts | `useApi.ts`, `formatDate.ts` |
| 业务 Hook | `domains/{x}/hooks/useXxx.ts` | `useFactor.ts`, `useTrades.ts` |
| 业务组件 | `domains/{x}/components/Xxx.tsx` | `FactorList.tsx` |
| 领域页面 | `domains/{x}/pages/XxxPage.tsx` | `MarketDataPage.tsx` |
| Props 接口 | 组件名 + Props | `ChartCardProps` |
| 桶出口 | 目录内 `index.ts` | `components/index.ts` |

## 9. 严禁事项

- ❌ 新增 `features/{module}/` 目录（v1 风格）
- ❌ 新增 `services/xxxService.ts`（除 `apiClient.ts` + `wsService.ts`）
- ❌ 在 components/ 直接 `import axios`（必须走 customInstance）
- ❌ 在 store 中发请求或存服务器数据（服务器数据走 React Query）
- ❌ `any` 类型 / `dangerouslySetInnerHTML` / useEffect 缺依赖数组
- ❌ 复用 v1 的 `lib/storage/` `lib/transforms/`（已迁移到 `shared/` 与 `domains/{x}/`）
- ❌ 写兼容代码（v2 文档明确禁止"新旧代码并存"）
- ❌ 改 requirements.txt 加新依赖（必须评审）
- ❌ 把 K线 Engine 写含 store（违反 Container/Engine 分层）
- ❌ 硬编码颜色（必须走 Tailwind 主题 token）
- ❌ 在 V3 页面混用 MUI 5 组件（保持视觉栈一致）
- ❌ 新增 shadcn/ui 组件时复制代码（直接 `Write` 单文件，参考 `shared/components/ui/Button.tsx` 模式）

## 10. 端到端开发流

1. 需求 → 查 v1.0 §1 找对应领域
2. 单领域调 `domains/{x}/hooks/`，跨领域先查是否要 application service
3. 后端 API 落地前不写 Container 业务逻辑，只写 Engine/adapters/markets/types
4. `pnpm run orval` 自动生成 hook（或手写 `services/*Api.ts` 作为过渡）
5. 改 `pnpm exec tsc/vitest/vite build` 三件套全过
6. V3 页面完成后跑 `python scripts/ci/frontend_probe.py` 确认 8 领域目录 + V3 视觉栈指纹

## 11. V3 视觉栈引入/退场原则

- **引入**：当页面需要 Quantum 渐变 / 玻璃态 / 动态粒子等 V3 特色时，**整个页面统一用 V3**（不要一页面里混 V2/V3）
- **退场**：旧 V2 页面（KLineView 等）保留 MUI 5，**不强制迁移**，等业务需求时再迁
- **共处**：8 领域路由层在 `main.tsx` 统一注册；V2/V3 视觉差异由页面层负责
