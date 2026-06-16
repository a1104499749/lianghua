# frontend/ — V3 脚手架 + 基础设施

> 按 [docs/V3_ARCHITECTURE_REDESIGN.md](../docs/V3_ARCHITECTURE_REDESIGN.md) §4.3 + §9 创建的脚手架。
> 旧项目参考: `I:\Project\lianghua\backend\web\frontend`。
>
> **Phase 5 之前的状态**：所有"基础管道"已就位（HTTP / WS / Theme / State / Test / orval 配置），
> 业务页面（backtest / factor / strategy / portfolio）尚未实现。

## 状态

- ✅ 目录结构（V3 §9.2 全套子目录 + 旧项目有用的额外层）
- ✅ 基础设施（HTTP / WS / 状态 / 主题 / 测试 / 类型）
- ✅ orval / Vite / Vitest / Biome 完整配置
- ⬜ 业务实现（待 Phase 5）
- ⬜ CI 构建步骤（待 pnpm/Node 装到 Runner 后追加 `build:frontend` job）

## 文件清单

### 配置（根目录）

| 文件 | 用途 |
|---|---|
| `package.json` | 24 个依赖（README + 旧项目验证过的栈） + 10 个 scripts |
| `tsconfig.json` + `tsconfig.node.json` | 别名 `@app @domains @shared @infrastructure` |
| `vite.config.ts` | `/api /ws` 代理 5023；`base: '/react/'`；chunk 拆分；WS 错误静默 |
| `orval.config.ts` | OpenAPI → React Query hooks 生成 |
| `vitest.config.ts` | jsdom + 共享 alias + 覆盖率 |
| `biome.json` | Lint + Format 合并（lineWidth 120） |
| `index.html` | Vite 入口 |

### 基础设施（src/）

```
src/
├── main.tsx                                    # 入口: Query/Theme/Router Provider
├── app/
│   ├── AppLayout.tsx                           # 主布局 (Sidebar + Header + Routes)
│   ├── api/                                    # BFF 路由 (V3 §4.3.1)
│   │   ├── backtests/                          # 聚合回测相关
│   │   └── factors/                            # 聚合因子相关
│   └── pages/                                  # 页面（react-router-dom 对应 V3 (main) 路由组）
│       ├── backtest/[id]/                      # 回测详情
│       ├── factor/   strategy/   portfolio/    # 4 个领域页面
│
├── shared/                                     # 跨领域共享
│   ├── components/   hooks/   utils/   store/   # V3 §9.2 全部
│   ├── services/
│   │   ├── apiClient.ts                        # 232 行：axios + 自动解包 {code,data,message}
│   │   └── wsService.ts                        # WS 单例：自动重连/心跳
│   ├── config/
│   │   └── constants.ts                        # COLORS / LAYOUT / API_BASE_URL / STALENESS
│   ├── theme/
│   │   ├── palette.ts                          # MUI 深色主题
│   │   ├── typography.ts
│   │   └── theme.ts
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
│   └── utils/
│       ├── format.ts                           # 数字/百分比/成交量(亿/万)/时间
│       ├── formatters.ts                       # 股票代码/收益率/Sharpe/MaxDD
│       └── index.ts
│
├── domains/                                    # V3 §4.3.1 业务领域（待填充）
│   ├── backtest/{components,hooks,services,types,utils}/
│   ├── factor/   strategy/   portfolio/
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

`scripts/ci/frontend_probe.py` 检测 `frontend/package.json` 后会校验版本号基线：

```bash
python scripts/ci/frontend_probe.py --frontend-dir I:/Project/lianghuaV2/frontend
# Found 24 declared dependencies
# [OK] frontend probe passed: stack matches README baseline
```

待 Node/pnpm 装到 Runner 后，参考 `docs/ci/ARCHITECTURE.md` §4 追加 `build:frontend` job。
