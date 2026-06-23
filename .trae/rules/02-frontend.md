---
alwaysApply: false
globs: frontend/src/**/*.{ts,tsx}
---

# 前端 React/TypeScript 开发规范

## 技术栈版本锁定

| 包 | 版本 | 说明 |
|---|---|---|
| vite | ^6.3.5 | 与 orval 7.x esbuild 对齐 |
| orval | ~7.10.0 | 禁止升级到 8.x(8.x 的 zod 4 schema 兼容性与项目 Pydantic v2 实体未验证) |
| react / react-dom | ^18.3.1 | React 18 稳定线 |
| react-router-dom | ^6.28.0 | v6 稳定线,启用 v7 future flag |
| lightweight-charts | ^5.0.0 | K线渲染核心 |
| react-resizable-panels | ^4.11.2 | 三栏布局 |
| @tanstack/react-query | ^5.59.0 | 服务端状态 |
| zustand | ^5.0.14 | 客户端状态 |
| tailwindcss | ^3.4.15 | 视觉基础 |
| @biomejs/biome | ^2.5.0 | lint + format |

禁止降级 Vite 到 5.x、升级 orval 到 8.x、在 `package.json#pnpm` 加 `overrides`。

## V3 SmartWorkspace 架构

```
┌─────────────────────────────────────────────────────────────────┐
│ TopBar（市场切换 / 全局搜索 / WS 状态）                           │
├──────────┬──────────────────────────────────────────────┬───────┤
│          │ MarketInsight（可折叠）                        │       │
│ Left     ├──────────────────────────────────────────────┤ Right │
│ Sidebar  │ KLineWorkspace（K线 + 自选股，左右可拖拽）     │ Panel │
│ （8 领域 ├──────────────────────────────────────────────┤       │
│  导航）   │ FeatureContent（按 currentDomain 切换）       │       │
├──────────┴──────────────────────────────────────────────┴───────┤
│ StatusBar                                                        │
└─────────────────────────────────────────────────────────────────┘
```

核心数据流：URL → `useLocation` → `useGlobalStore.currentDomain` → 各面板切换。

## 目录布局

```
frontend/src/
├── main.tsx                          # Query + Tooltip + Router Provider
├── app/
│   ├── AppLayout.tsx                 # V3 三栏布局
│   └── components/                   # TopBar / LeftSidebar / CenterPanel / RightPanel / StatusBar
├── domains/                          # 运行 ls frontend/src/domains/ 查看
│   └── {name}/
│       ├── components/               # FeatureContent.tsx + SmartContextPanel.tsx + 业务组件
│       ├── hooks/                    # React Query hooks
│       ├── services/                 # API 客户端（走 apiClient）
│       ├── store/                    # Zustand 业务状态
│       └── types/                    # 领域类型定义
├── shared/
│   ├── services/{apiClient,wsService}.ts
│   ├── config/                       # constants / domainNav / 注册表
│   ├── components/{ui,quantum,kline}/
│   ├── store/                        # useGlobalStore / useAppStore / useKLineLayoutStore
│   ├── hooks/                        # useApi / useDebounce / useWebSocket
│   ├── types/                        # api / errorCodes / common / kline
│   └── utils/                        # cn / format / formatters
├── infrastructure/
│   ├── api/{customInstance.ts, generated/}
│   ├── bff/klineMarkers.ts
│   ├── cache/{queryClient,queryKeys}.ts
│   └── loading/                   # LoadingStateBus + useDataLoading
└── test/setup.ts
```

## BrowserRouter basename

Vite `base: '/react/'` + FastAPI 静态服务联合要求：

```tsx
<BrowserRouter basename="/react/" future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
```

不加 basename 会导致 URL 变成 `/market-data`（不在 Vite base 下）→ 404。

## react-resizable-panels v4 API

v4 与 v2/v3 **完全不同**：

| v2/v3 | v4 |
|---|---|
| `PanelGroup` | `Group` |
| `PanelResizeHandle` | `Separator` |
| `direction="vertical"` | `orientation="vertical"` |
| `defaultSize={12}` (number=%) | `defaultSize="12%"` (string) |

```tsx
import { Group, Panel, Separator } from 'react-resizable-panels';
<Group orientation="vertical" className="flex-1">
  <Panel defaultSize="12%" minSize="5%">...</Panel>
  <Separator />
  <Panel minSize="30%">...</Panel>
</Group>
```

## Lightweight Charts v5 API

```tsx
import { createChart, CandlestickSeries, LineSeries } from 'lightweight-charts';
const chart = createChart(container, { /* options */ });
const series = chart.addSeries(CandlestickSeries, { /* options */ });
series.setData(candleData);
series.setMarkers(markers);  // v5: 通过 series.setMarkers
```

## 组件规范

- shadcn/ui 组件放 `shared/components/ui/`，用 `cva` 定义 variants
- 只使用 Tailwind 主题 token，禁止硬编码颜色（`bg-quantum-blue` ✅ / `bg-[#0A0E27]` ❌）
- 玻璃态用 `GlassPanel`，光晕用 `shadow-glow-{blue,purple,red}`

## 状态管理三层拆分

| 状态类型 | 位置 | 工具 |
|---|---|---|
| 服务端状态 | `domains/{x}/hooks/` | React Query（orval 生成） |
| 全局导航+布局 | `shared/store/useGlobalStore` | Zustand |
| K线 UI 状态 | `shared/store/useKLineLayoutStore` | Zustand + persist |
| K线业务状态 | `domains/market-data/store/useKLineDataStore` | Zustand |
| 自选股 | `domains/market-data/store/useWatchlistStore` | Zustand + persist |
| 全局应用状态 | `shared/store/useAppStore` | Zustand |
| 加载状态 | `shared/hooks/useDataLoading.ts` | LoadingStateBus |

禁止把业务状态塞进 `useGlobalStore`。

## 数据加载与骨架屏

### LoadingStateBus

- 单例 Bus 管理全局数据加载状态（各领域/各区域独立追踪）
- 通过事件订阅驱动 UI，不侵入业务组件
- 支持加载中 / 成功 / 失败 / 重试中 四种状态

### 三级骨架屏体系

| 级别 | 场景 | 组件 |
|---|---|---|
| 页面级 | 整页首次加载 / 领域切换 | `PageSkeleton`（全区域占位） |
| 区域级 | 面板 / 卡片 / K线区域 | `AreaSkeleton`（分块骨架 + 进度环） |
| 元素级 | 单条数据 / 按钮 / 文本 | `Skeleton`（shadcn/ui 基础骨架） |

### useDataLoading hook

- 封装 React Query 加载状态，统一驱动骨架屏展示
- 支持进度估算（基于已加载/总量）
- 与 LoadingStateBus 双向同步

### 进度展示

- **状态栏**：全局加载进度（StatusBar 中展示）
- **区域级进度环**：各面板右上角环形进度指示

### 错误状态

- 加载失败显示**重试按钮**（一键重新加载）
- 数据质量警告以**黄色角标**提示（不阻塞展示）
- 错误详情通过 toast 通知，不弹窗打断

## orval + customInstance

- `orval.config.ts` → `src/infrastructure/api/generated/`
- `customInstance.ts` → `apiClient.ts` 自动解包 `{code, data, message}`
- 业务 hook：`import { useGetXxxApiXxx } from '@/infrastructure/api/generated'`
- 禁止手写 `services/xxxService.ts`（除 `apiClient.ts` + `wsService.ts`）

**例外**：后端 schema 未稳定时，领域可临时手写 `services/klineApi.ts`，但必须走 `apiClient`。

## Container / Engine 分层

```
KLineChartEngine.tsx    ← 纯渲染：Lightweight Charts v5，不知道 store
         ↑ props
KLineChartContainer.tsx ← 业务装配：useKQuery + store bridge（唯一桥接）
         ↑ props
KLineChartArea.tsx      ← V3 视觉层：不调 API，数据全 props 传入
```

Engine 不知道 store，未来 backtest/factor/strategy 可复用同一 Engine。

## 跨领域调用

```typescript
// ✅ 正确：strategy 调 risk hook
import { useRiskCheck } from '@domains/risk/hooks/useRiskCheck';

// ❌ 反模式
domains/strategy/utils/calculateSharpe.ts     // 风险算法应放 risk 领域
domains/portfolio/components/RiskMetricsPanel.tsx  // 应在 risk 领域
domains/risk import 其他领域                    // risk 是被调用方
```

## 命名规范

| 类型 | 规范 | 示例 |
|---|---|---|
| 组件文件 | PascalCase.tsx | `KLineChart.tsx` |
| 工具/Hook | camelCase.ts | `useApi.ts` |
| FeatureContent | 固定文件名 | `domains/{x}/components/FeatureContent.tsx` |
| SmartContextPanel | 固定文件名 | `domains/{x}/components/SmartContextPanel.tsx` |
| Props 接口 | 组件名 + Props | `ChartCardProps` |

## 验证方式（机器可执行 · 2026-06-21 优化版）

### 静态扫描（arch-audit 自动执行）
```bash
# 退出码 0 = 通过，非 0 = 失败
grep -rn "@mui/material" frontend/src/ --include="*.tsx" --include="*.ts"  # 期望 0 行
grep -rn "react-resizable-panels" frontend/src/ | grep -v "v4"   # 期望 0 行
grep -rn "lightweight-charts.*v4" frontend/src/                # 期望 0 行
grep -rn "dangerouslySetInnerHTML" frontend/src/                # 期望 0 行
grep -rn ":\s*any\b" frontend/src/ --include="*.ts" --include="*.tsx"  # 期望 0 行
grep -rn "isLoading && null" frontend/src/ --include="*.tsx"  # 期望 0 行（禁止加载中显示白屏）
grep -rn "position.*fixed.*inset-0.*bg" frontend/src/ --include="*.tsx" | grep -i "loading\|spinner"  # 期望 0 行（禁止全局 loading 遮罩）
```

### 自动化测试
```bash
cd frontend && pnpm exec biome check .        # lint + format
cd frontend && pnpm exec tsc --noEmit         # type check
cd frontend && pnpm exec vitest run           # unit test
cd frontend && pnpm run orval                 # API 契约重新生成
```

### KPI 阈值
| 指标 | 阈值 | 监控 |
|---|---|---|
| biome error 数 | 0 | 每次 PR |
| TypeScript 严格模式违规 | 0 | 每次 PR |
| 单元测试覆盖率 | > 70% | 每周 |

### 失败后果
- 退出码 1 → 阻塞 CI
- 触发 `arch-audit` skill（11 条硬约束）

### 对应 skill
- 强制执行：[`arch-audit`](../skills/arch-audit/SKILL.md)
- API 同步：[`openapi-sync`](../skills/openapi-sync/SKILL.md)

## 前端严禁清单

引用 00 全局严禁清单，额外约束：
- ❌ 在 components 直接 `import axios`（必须走 customInstance）
- ❌ 在 store 中发请求或存服务器数据（服务器数据走 React Query）
- ❌ `any` 类型 / `dangerouslySetInnerHTML` / useEffect 缺依赖数组
- ❌ 硬编码颜色（必须走 Tailwind 主题 token）
- ❌ 把 K线 Engine 写含 store（违反 Container/Engine 分层）
- ❌ 新增 shadcn/ui 组件时复制代码（直接 Write 单文件）
- ❌ 加载中显示白屏（必须有骨架屏）
- ❌ 全局 loading 遮罩（必须使用区域级骨架屏）
