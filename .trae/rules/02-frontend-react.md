---
alwaysApply: false
globs: frontend/src/**/*.{ts,tsx}
---

# 前端 React/TypeScript 开发规范（V2）

依据：[docs/API架构升级/前端DDD架构与各领域设计-v1.md](../../docs/API架构升级/前端DDD架构与各领域设计-v1.md)。

## 1. 目录布局（v1.0 §3 一次定稿）

```
frontend/src/
├── main.tsx                        # Query + Theme + Router Provider
├── app/
│   ├── AppLayout.tsx
│   ├── pages/                      # 路由（react-router-dom，**不用 Next.js**）
│   └── ErrorBoundary.tsx
├── domains/                        # 8 个领域
│   ├── market-data/                # 🆕 v1.0 独立
│   │   ├── engine/                 # KLineChartEngine.tsx（纯渲染内核）
│   │   ├── adapters/               # 7 个 ChartTypeAdapter + Registry
│   │   ├── markets/                # 3 个市场配置 + Registry
│   │   ├── components/             # KLineChartContainer（唯一含 store bridge）
│   │   ├── hooks/
│   │   ├── services/               # klineApi.ts
│   │   ├── types/
│   │   └── utils/
│   ├── factor/                     # components/hooks/services/types
│   ├── strategy/                   # components/hooks/services/types
│   ├── backtest/                   # components/hooks/services/types
│   ├── portfolio/                  # 🆕 v1.0 独立
│   ├── monitor/                    # UX 命名（后端叫 alert）
│   ├── report/                     # UX 拆分（后端在 backtest/report.py）
│   └── risk/                       # 🆕 v1.0 独立（v1 初稿嵌入 strategy）
├── shared/                         # 跨领域共享
│   ├── services/{apiClient,wsService}.ts
│   ├── config/constants.ts
│   ├── theme/{palette,typography,theme}.ts
│   ├── store/{uiStore,useAppStore,useNotificationStore}.ts
│   ├── hooks/{useApi,useDebounce,useLocalStorage,useWebSocket}.ts
│   ├── types/{api,errorCodes,common}.ts
│   └── utils/{format,formatters,index}.ts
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
```

- **Engine 不知道 store**：所有数据走 props，未来 backtest/factor/strategy 复用同一 Engine
- **Container 唯一桥接**：业务 store ↔ 纯 props
- **adapters 自注册**：加新 chart = 写 1 文件 + import（Registry 自动收录）

## 4. orval + customInstance（保留 v1 范式）

- `orval.config.ts` 输出到 `src/infrastructure/api/generated/`
- `src/infrastructure/api/customInstance.ts` 调用 `src/shared/services/apiClient.ts` 自动解包 `{code, data, message}`
- 业务 hook：`import { useGetXxxApiXxx } from '@/infrastructure/api/generated'`
- **禁止**手写 `services/xxxService.ts`（除 `apiClient.ts` + `wsService.ts`）

## 5. 状态分层

| 状态 | 位置 | 工具 |
|---|---|---|
| 服务端状态 | `domains/{x}/hooks/` | React Query（orval 生成） |
| 客户端状态 | `shared/store/uiStore` | Zustand |
| 全局应用状态 | `shared/store/useAppStore` | Zustand |
| 通知 | `shared/store/useNotificationStore` | Zustand |
| 业务状态 | `domains/{x}/store/`（按需） | Zustand |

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

## 7. 命名规范

| 类型 | 规范 | 示例 |
|---|---|---|
| 组件文件 | PascalCase.tsx | `KLineChart.tsx` |
| 工具/Hook | camelCase.ts | `useApi.ts`, `formatDate.ts` |
| 业务 Hook | `domains/{x}/hooks/useXxx.ts` | `useFactor.ts`, `useTrades.ts` |
| 业务组件 | `domains/{x}/components/Xxx.tsx` | `FactorList.tsx` |
| Props 接口 | 组件名 + Props | `ChartCardProps` |

## 8. 严禁事项

- ❌ 新增 `features/{module}/` 目录（v1 风格）
- ❌ 新增 `services/xxxService.ts`（除 `apiClient.ts` + `wsService.ts`）
- ❌ 在 components/ 直接 `import axios`（必须走 customInstance）
- ❌ 在 store 中发请求或存服务器数据（服务器数据走 React Query）
- ❌ `any` 类型 / `dangerouslySetInnerHTML` / useEffect 缺依赖数组
- ❌ 复用 v1 的 `lib/storage/` `lib/transforms/`（已迁移到 `shared/` 与 `domains/{x}/`）
- ❌ 写兼容代码（v2 文档明确禁止"新旧代码并存"）
- ❌ 改 requirements.txt 加新依赖（必须评审）
- ❌ 把 K线 Engine 写含 store（违反 Container/Engine 分层）

## 9. 端到端开发流

1. 需求 → 查 v1.0 §1 找对应领域
2. 单领域调 `domains/{x}/hooks/`，跨领域先查是否要 application service
3. 后端 API 落地前不写 Container 业务逻辑，只写 Engine/adapters/markets/types
4. `pnpm run orval` 自动生成 hook
5. 改 `pnpm exec tsc/vitest/vite build` 三件套全过
