---
alwaysApply: false
globs: backend/web/frontend/src/**/*.{ts,tsx}
description: 编写或修改前端 React/TypeScript 代码时生效
---

# 前端 React/TypeScript 开发规范（V2 - orval 化）

> **适用范围**：`backend/web/frontend/src/**/*.{ts,tsx}`
> **技术栈**：React 18 + TypeScript 5.5 + Vite 5 + MUI 5 + Zustand 5 + React Query 5
> **API 客户端生成**：orval 8.17（OpenAPI 3.1 → `src/api/generated.ts`）
> **v2.0 修订要点**：项目已完成从手写 Service 到 orval hooks 的一次性迁移，本规则不再包含任何手写 Service 范式

## 0. V2 关键变更（必须先读）

- ❌ **禁止**新增 `services/xxxService.ts`（除 `apiClient.ts` + `wsService.ts` 外）
- ❌ **禁止**使用 `useApiQuery` / `useApiMutation` 薄包装（已删除）
- ❌ **禁止**手写 axios 调用、跳过 `apiClient`
- ✅ **正确做法**：直接 `import { useXxxApiXxx } from '@/api/generated'`
- ✅ **业务转换**：放 `lib/transforms/`，**纯函数**
- ✅ **本地存储**：放 `lib/storage/`，**纯函数 + 静态方法**

---

## 1. 文件组织与命名

### 1.1 目录结构（V2 实际状态）

```
src/
├── api/                          # orval 生成代码（不要手动修改）
│   ├── customInstance.ts         # 自定义 HTTP 实例
│   ├── generated.schemas.ts      # Pydantic 生成的 TypeScript 类型
│   └── generated.ts              # orval 生成的 React Query Hooks
├── components/                   # 通用 UI 组件
│   ├── common/                   # 通用组件
│   ├── layout/                   # 布局组件
│   └── centerPanel/              # 中间面板
├── features/                     # 业务模块（按领域拆分）
│   └── {module}/
│       ├── components/           # 模块专属组件
│       ├── hooks/                # 业务 Hook（包装 orval hook + 业务转换）
│       ├── {Module}Page.tsx      # 页面入口
│       └── ...
├── hooks/                        # 通用 Hook
│   ├── useApi.ts                 # 通用 fetch 工具
│   ├── useDebounce.ts
│   └── ...
├── lib/                          # 基础库
│   ├── storage/                  # 本地存储（纯函数 + 静态方法）
│   │   └── noteStorage.ts
│   ├── strategy/                 # 策略工具
│   │   └── builtinStrategies.ts
│   └── transforms/               # 业务转换（纯函数）
│       ├── event.ts
│       ├── risk.ts
│       ├── stock.ts
│       └── trade.ts
├── services/                     # 基础服务（仅两个文件）
│   ├── apiClient.ts              # axios 封装 + 拦截器 + 自动解包
│   └── wsService.ts              # WebSocket 客户端
├── stores/                       # Zustand 状态
│   └── useXxxStore.ts
├── types/                        # TypeScript 类型
│   ├── api.ts                    # 基础 API 类型 + 错误码
│   ├── errorCodes.ts             # 前端错误码映射
│   └── {module}.ts
├── config/                       # 运行时配置
│   ├── constants.ts
│   └── queryClient.ts            # React Query 全局配置
├── theme/                        # MUI 主题
└── App.tsx                       # 应用入口
```

### 1.2 命名规范

| 类型 | 规范 | 示例 |
|------|------|------|
| 组件文件 | PascalCase.tsx | `AlertPanel.tsx`, `KLineChart.tsx` |
| 工具/Hook 文件 | camelCase.ts | `useApi.ts`, `formatDate.ts` |
| 类型文件 | camelCase.ts | `alert.ts`, `factorValue.ts` |
| 业务 Hook | `features/{module}/hooks/useXxx.ts` | `useFactor.ts`, `useTrades.ts` |
| 业务组件 | `features/{module}/components/Xxx.tsx` | `FactorList.tsx` |
| 业务转换 | `lib/transforms/{module}.ts` | `event.ts`, `stock.ts` |
| 本地存储 | `lib/storage/{name}Storage.ts` | `noteStorage.ts` |
| 组件名 | PascalCase | `<DataTable>`, `<LoadingSpinner>` |
| Hook 名 | use + PascalCase | `useFactor()`, `useTrades()` |
| Props 接口 | 组件名 + Props | `ChartCardProps`, `ConfirmDialogProps` |
| CSS 类名 | kebab-case（MUI 用 sx prop） | - |

---

## 2. API 调用规范（orval hooks）

### 2.1 数据获取：使用 orval 生成的 React Query Hook

orval 根据 OpenAPI 规范自动生成 React Query Hooks，命名规则：
- `use{Method}{Path}Api{Path}`（驼峰）
- 示例：`GET /api/factor_v2/portfolio` → `useGetPortfolioApiFactorV2PortfolioGet`
- `POST /api/factors/calculate` → `useCalculateApiFactorsCalculatePost`

```typescript
// ✅ 正确：直接使用 orval 生成的 hook
import { useGetKlineApiKlineCodeGet } from '@/api/generated';

export const KLineView: React.FC<{ code: string }> = ({ code }) => {
  const { data, isLoading, error, refetch } = useGetKlineApiKlineCodeGet(
    { code, klineType: 'K_DAY' },
    { query: { enabled: !!code, staleTime: 60_000 } }
  );

  if (isLoading) return <LoadingSpinner />;
  if (error) return <ErrorMessage error={error} />;
  return <Chart data={data} />;
};

// ❌ 错误：手写 axios 调用
import axios from 'axios';
const data = await axios.get(`/api/kline/${code}`);

// ❌ 错误：手写 Service
import { klineService } from '@/services/klineService';
const data = await klineService.getKline(code);
```

### 2.2 数据变更：使用 orval 生成的 Mutation Hook

```typescript
import { useCalculateApiFactorsCalculatePost } from '@/api/generated';

export const FactorPanel: React.FC = () => {
  const { mutate, isLoading } = useCalculateApiFactorsCalculatePost();

  const handleCalculate = (factorName: string) => {
    mutate(
      { data: { factorName, params: { period: 14 } } },
      {
        onSuccess: (data) => message.success(`计算完成: ${data.totalRows} 行`),
        onError: (err) => message.error(`计算失败: ${err.message}`),
      }
    );
  };

  return <Button onClick={() => handleCalculate('rsi')}>计算 RSI</Button>;
};
```

### 2.3 业务转换：使用 `select` 选项

orval 支持 `select` 选项在 hook 内做数据转换，配合 `lib/transforms/` 中的纯函数：

```typescript
import { useGetEventsApiEventsGet } from '@/api/generated';
import { transformEvents } from '@/lib/transforms/event';

export const useEventMarkers = (code: string) => {
  return useGetEventsApiEventsGet(
    { code },
    {
      query: {
        enabled: !!code,
        select: (raw) => transformEvents(raw),
      },
    }
  );
};
```

### 2.4 apiClient 自动解包

`apiClient.ts` 已统一拦截 `axios` 响应，自动解包 `{code, data, message}`：
- 响应 code === 0 → 返回 `data` 字段
- 响应 code !== 0 → 抛 `ApiError(code, message)`
- 网络错误 / 5xx → 抛 `NetworkError` / `ServerError`

orval 的 `customInstance` 已对接 `apiClient`，**orval hook 直接拿到 `data` 字段**。

### 2.5 错误处理

```typescript
import { ApiError, NetworkError } from '@/api/customInstance';

try {
  const result = await someHook.mutateAsync(payload);
} catch (error) {
  if (error instanceof ApiError) {
    // 业务错误（code !== 0）
    console.error(`API Error [${error.code}]: ${error.message}`);
    // 错误码含义见 types/errorCodes.ts
  } else if (error instanceof NetworkError) {
    // 网络错误
  } else {
    // 其他错误
  }
}
```

---

## 3. 类型定义规范

### 3.1 优先使用 orval 生成的类型

```typescript
// ✅ 正确：使用 generated.schemas.ts 中导出的类型
import type { AlertRule, FactorValue } from '@/api/generated.schemas';

const rule: AlertRule = { ... };
```

### 3.2 仅当 orval 未生成时手写类型

业务级枚举、UI 状态等可放在 `types/`：

```typescript
/**
 * {模块名} system types.
 *
 * ⚠️ 业务级枚举/UI 状态类型。
 * ❗ 后端 API 响应/请求类型必须从 @/api/generated.schemas 导入，禁止手写。
 */

// ✅ 允许：纯前端枚举
export type KlineType =
  | 'K_1M'
  | 'K_5M'
  | 'K_15M'
  | 'K_30M'
  | 'K_60M'
  | 'K_DAY'
  | 'K_WEEK'
  | 'K_MON';

// ❌ 禁止：手写后端响应类型
export interface KlineResponse {  // 禁止！应该用 orval 生成的 KlineResponse
  data: KlineDataPoint[];
}
```

### 3.3 API 响应基础类型

```typescript
// types/api.ts（统一封装）
export interface ApiResponse<T> {
  code: number;     // 0=成功
  data: T;          // 业务数据
  message?: string; // 信息
}

export const OK_CODE = 0;
```

---

## 4. 组件开发规范

### 4.1 函数式组件 + Hooks

```typescript
// ✅ 正确：函数式组件 + orval hook
import { useGetIncomeApiFinanceCodeIncomeGet } from '@/api/generated';

export const IncomeStatement: React.FC<{ code: string }> = ({ code }) => {
  const { data, isLoading, error } = useGetIncomeApiFinanceCodeIncomeGet(
    { code },
    { query: { enabled: !!code } }
  );

  if (isLoading) return <LoadingSpinner />;
  if (error) return <ErrorMessage error={error} />;
  if (!data) return <EmptyState message="暂无数据" />;

  return (
    <Box>
      <Typography variant="h6">利润表 - {code}</Typography>
      <DataTable rows={data.rows} />
    </Box>
  );
};

// ❌ 错误：Class 组件（本项目不使用）
class MyComponent extends React.Component { ... }
```

### 4.2 使用 MUI 组件库

```tsx
import {
  Box, Typography, Button, Card, CardContent,
  Table, TableBody, TableCell, TableContainer, TableRow, TableHead,
  Chip, LinearProgress, Skeleton, Tooltip,
  Dialog, DialogTitle, DialogContent, DialogActions,
  TextField, Select, MenuItem, Tabs, Tab, IconButton, Menu,
  Switch, FormControlLabel, Divider, Paper, Grid
} from '@mui/material';
```

- 使用 `sx` prop 进行样式定制（替代 CSS-in-JS 或独立 CSS 文件）
- 优先使用 MUI 内置主题变量（`theme.palette.primary.main`, `theme.spacing(2)` 等）

### 4.3 条件渲染和列表渲染

```tsx
// 条件渲染
{isLoading ? (
  <LoadingSpinner />
) : error ? (
  <ErrorMessage error={error} />
) : data ? (
  <DataView data={data} />
) : (
  <EmptyState message="暂无数据" />
)}

// 列表渲染
{items.map((item) => (
  <DataRow key={item.id} data={item} />
))}
```

### 4.4 国际化

项目主要面向中文用户：
- UI 文本使用中文
- 代码注释使用中文
- API 错误消息使用中文
- 变量名/函数名使用英文

---

## 5. 状态管理规范（Zustand）

### 5.1 Store 结构

```typescript
import { create } from 'zustand';

interface AppState {
  // 状态
  selectedStock: StockInfo | null;
  klineType: KlineType;
  // 派生计算属性
  isStockSelected: () => boolean;
  // 同步 actions
  setSelectedStock: (stock: StockInfo | null) => void;
  setKlineType: (ktype: KlineType) => void;
}

export const useAppStore = create<AppState>((set, get) => ({
  // 初始状态
  selectedStock: null,
  klineType: 'K_DAY',
  // 派生属性
  isStockSelected: () => get().selectedStock !== null,
  // 同步 actions
  setSelectedStock: (stock) => set({ selectedStock: stock }),
  setKlineType: (ktype) => set({ klineType: ktype }),
}));
```

### 5.2 ❌ 禁止在 Store 中发请求

```typescript
// ❌ 错误：Store 中发请求（违反分层）
export const useAppStore = create<AppState>((set) => ({
  fetchKline: async (code: string) => {
    const data = await axios.get(`/api/kline/${code}`);  // 禁止！
    set({ klineData: data });
  },
}));

// ✅ 正确：在组件/Hook 中通过 orval hook 拿数据
export const useKlineData = (code: string) => {
  return useGetKlineApiKlineCodeGet({ code });
};
```

### 5.3 ❌ 禁止 Store 中存服务器数据

```typescript
// ❌ 错误：服务器数据走 store（重复 React Query 的职责）
const useKlineStore = create((set) => ({
  klineData: [],
  setKline: (data) => set({ klineData: data }),
}));

// ✅ 正确：服务器数据走 React Query（orval hook 自动管理缓存）
const { data } = useGetKlineApiKlineCodeGet({ code });
```

---

## 6. lib/ 目录使用规范（V2 重点）

### 6.1 `lib/storage/` - 本地存储层

- ✅ 文件位置：`src/lib/storage/{name}Storage.ts`
- ✅ 导出：默认导出 `xxxStorage` 对象 + 命名导出类型
- ✅ 内部：纯函数 + 静态方法，**不依赖 React**、**不依赖 API 客户端**
- ✅ 数据结构：放 `src/types/{name}.ts` 中定义
- ❌ 禁止：在 storage 内调用 `apiClient`（违反"纯前端"原则）
- ❌ 禁止：把 storage 文件命名为 `*Service.ts`（混淆职责）

```typescript
// ✅ 正确示例：src/lib/storage/noteStorage.ts
import type { Note } from '@/types/note';

const STORAGE_KEY = 'lianghua.notes';

export const noteStorage = {
  getNotes(stockCode?: string): Note[] {
    const raw = localStorage.getItem(STORAGE_KEY) ?? '[]';
    const notes: Note[] = JSON.parse(raw);
    return stockCode ? notes.filter(n => n.stockCode === stockCode) : notes;
  },
  saveNote(note: Omit<Note, 'id' | 'createdAt' | 'updatedAt'>): Note {
    const notes = noteStorage.getNotes();
    const newNote: Note = {
      ...note,
      id: crypto.randomUUID(),
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
    };
    notes.push(newNote);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(notes));
    return newNote;
  },
  updateNote(id: string, content: string, title?: string): Note {
    const notes = noteStorage.getNotes();
    const idx = notes.findIndex(n => n.id === id);
    if (idx < 0) throw new Error(`Note ${id} not found`);
    notes[idx] = { ...notes[idx], content, title, updatedAt: new Date().toISOString() };
    localStorage.setItem(STORAGE_KEY, JSON.stringify(notes));
    return notes[idx];
  },
  deleteNote(id: string): void {
    const notes = noteStorage.getNotes().filter(n => n.id !== id);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(notes));
  },
};
```

### 6.2 `lib/transforms/` - 业务转换层

- ✅ 文件位置：`src/lib/transforms/{module}.ts`
- ✅ 内容：纯函数，输入 → 输出，**无副作用**
- ✅ 命名：`unwrap()` / `transformXxx()` / `buildXxx()` / `selectXxx()`（orval `select` 用）
- ✅ 可以引用 types，但**不能引用 React/store/apiClient**
- ❌ 禁止：在 transforms 中发请求 / 改 store / 调用 hook

```typescript
// ✅ 正确示例：src/lib/transforms/event.ts
import type { EventDto, EventMarker } from '@/api/generated.schemas';

export function transformEvents(raw: EventDto[]): EventMarker[] {
  return raw.map(e => ({
    time: e.time_key,
    type: e.event_type,
    severity: e.severity,
    description: e.title,
  }));
}

export function unwrap<T>(resp: T | { data: T } | null | undefined): T | null {
  if (resp == null) return null;
  if (typeof resp === 'object' && 'data' in (resp as object)) {
    return (resp as { data: T }).data;
  }
  return resp as T;
}
```

### 6.3 `lib/strategy/` - 策略工具

策略元信息、内置策略定义等放这里（如 `builtinStrategies.ts`）。

---

## 7. Hook 层规范（features/{module}/hooks/）

### 7.1 业务 Hook 的职责

- ✅ 包装 orval hook + `select` 转换 + 业务 state 聚合
- ✅ 文件位置：`src/features/{module}/hooks/useXxx.ts`
- ✅ 命名：`useXxxQuery` / `useXxxMutation` 或简洁 `useXxx`
- ✅ 返回：标准 React Query 接口（`{ data, isLoading, error, refetch }` 等）

```typescript
// ✅ 正确示例：src/features/factor/hooks/useFactor.ts
import { useGetListApiFactorsListGet, useCalculateApiFactorsCalculatePost } from '@/api/generated';
import { transformFactors } from '@/lib/transforms/factor';

export const useFactorList = () => {
  return useGetListApiFactorsListGet(
    undefined,
    { query: { staleTime: 5 * 60_000, select: transformFactors } }
  );
};

export const useFactorCalculate = () => {
  return useCalculateApiFactorsCalculatePost();
};
```

### 7.2 禁止事项

- ❌ 禁止在 hook 中**直接发请求**（必须用 orval hook）
- ❌ 禁止在 hook 中**直接 import axios**
- ❌ 禁止在 hook 中**操作 localStorage**（用 `lib/storage/`）

---

## 8. 性能优化规范

### 8.1 大数据量渲染

```typescript
// ✅ 使用虚拟滚动
import { VirtualScroller } from '@mui/base/VirtualScroller';
// 或 react-window / @tanstack/react-virtual

// ✅ 分页加载
const [page, setPage] = useState(0);
const PAGE_SIZE = 50;
```

### 8.2 防止不必要的重渲染

```typescript
// ✅ 使用 React.memo 包裹纯展示组件
export const DataRow = React.memo(({ data }: DataRowProps) => { ... });

// ✅ 使用 useMemo 缓存计算结果
const sortedData = useMemo(() => [...data].sort((a, b) => b.value - a.value), [data]);

// ✅ 使用 useCallback 缓存回调函数
const handleClick = useCallback((id: string) => { onSelect(id); }, [onSelect]);
```

### 8.3 React Query 优化

```typescript
// ✅ 设置 staleTime 避免重复请求
useGetKlineApiKlineCodeGet(
  { code },
  { query: { staleTime: 60_000 } }  // 1 分钟内不重新请求
);

// ✅ 设置 enabled 条件
useGetKlineApiKlineCodeGet(
  { code },
  { query: { enabled: !!code } }  // code 为空时不请求
);

// ✅ 使用 keepPreviousData 保留上一页数据
useGetTradesApiTradesGet(
  { page },
  { query: { keepPreviousData: true } }
);
```

---

## 9. 禁止事项

### 9.1 API 调用禁止

- ❌ 禁止在组件内直接使用 `axios`（必须通过 `apiClient`）
- ❌ 禁止手写 `xxxService.ts`（数据获取必须走 orval hook）
- ❌ 禁止手写 fetch 包装（`useApiQuery` / `useApiMutation` 已删除）
- ❌ 禁止手动解析 `{code, data, message}` 格式（apiClient 已自动解包）
- ❌ 禁止在前端硬编码 API URL 的 base 部分（只写路径如 `/api/alert/rules`）
- ❌ 禁止调用已删除的兼容层（如 `klineService` / `alertService` / `backtestService` / `noteService` / `strategyService`）

### 9.2 类型与代码规范

- ❌ 禁止使用 `any` 类型（必须有明确类型注解）
- ❌ 禁止在 render 函数中创建新的函数/对象引用（导致子组件不必要重渲染）
- ❌ 禁止使用 `dangerouslySetInnerHTML`（XSS 风险）
- ❌ 禁止在 useEffect 中缺少依赖数组
- ❌ 禁止在 store 中发请求或存服务器数据

### 9.3 目录结构禁止

- ❌ 禁止在 `services/` 目录新增文件（仅 `apiClient.ts` + `wsService.ts`）
- ❌ 禁止在 `services/` 写业务逻辑（业务逻辑放 transforms/ 或 hook 内）
- ❌ 禁止在 `services/` 写本地存储（本地存储放 `lib/storage/`）
- ❌ 禁止在 `api/generated.ts` 手写代码（orval 重新生成会覆盖）

---

## 10. orval 重新生成流程

### 10.1 何时重新生成

- 后端 Pydantic schema 变更
- 新增/修改 API 端点
- 启动 `start.py --dev` 时自动重新生成

### 10.2 手动重新生成命令

```bash
# 启动后端（开发模式）
python start.py --dev

# 重新生成 OpenAPI spec
python scripts/export_openapi.py

# 前端重新生成
cd backend/web/frontend
npm run orval
```

### 10.3 类型同步验证

```bash
# 检查 orval 生成代码是否有未提交的变更
cd backend/web/frontend
npm run orval --diff
```

---

## 11. 业务模块边界规则（与后端协作）

> 本节定义前端职责边界，避免与后端 / 本地存储职责混乱。

### 11.1 三层职责清晰划分

| 层 | 目录 | 职责 | 典型内容 |
|----|------|------|---------|
| **远程 API 层** | `src/api/generated.ts`（orval 生成） | 自动生成 React Query Hooks + TS 类型 | `useGetKlineApiKlineCodeGet` |
| **本地存储层** | `src/lib/storage/` | 纯前端持久化（localStorage / IndexedDB） | `noteStorage.ts` |
| **业务转换层** | `src/lib/transforms/` | 数据归一化 / 字段映射 / 业务语义 | `event.ts` / `stock.ts` |

### 11.2 数据流典型示例

```
后端 FastAPI API
  ↓ HTTP (axios + apiClient 自动解包 {code, data, message})
orval 生成的 React Query Hook (src/api/generated.ts)
  ↓ select 转换（可选）
业务 Hook (src/features/{module}/hooks/useXxx.ts)
  ↓ 返回 { data, isLoading, error, refetch }
UI 组件 (src/features/{module}/components/Xxx.tsx)
```

### 11.3 本地存储 vs 远程 API

| 场景 | 存放位置 | 示例 |
|------|---------|------|
| 服务端业务数据 | 远程 API（orval hook） | K线、因子、交易记录 |
| 用户偏好 | localStorage（Zustand persist） | 主题、面板布局 |
| 业务笔记 | `lib/storage/noteStorage.ts` | 用户笔记（**非**后端 API） |
| 草稿/缓存 | IndexedDB（可扩展） | 大量本地数据 |

---

## 12. v2.3 增强：V2 因子高级命名空间前端集成（F-004 解决方案）

> **本节为 v2.3 文档核验后追加**。`factor_v2.py` 后端 17 端点已实现，但 portfolio/aggregation/scheduler/cache_health 等命名空间前端尚未集成。本节提供完整集成模板。

### 12.1 命名空间清单（factor_v2.py 已实现）

| 端点 | Method | Path | 命名空间 | 前端 hook 命名（orval 生成） |
|------|--------|------|---------|----------------------------|
| 1 | GET | `/api/kline/batch` | L1 批量 K 线 | `useGetBatchApiKlineBatchGet` |
| 2 | POST | `/api/factors/batch` | L2 批量因子 | `useGetBatchApiFactorsBatchPost` |
| 3 | GET | `/api/realtime_factor/{code}` | 盘中实时因子 | `useGetRealtimeFactorApiRealtimeFactorCodeGet` |
| 4 | POST | `/api/realtime_factor/cleanup` | 清理盘中因子 | `useGetCleanupApiRealtimeFactorCleanupPost` |
| 5 | GET | `/api/portfolio` | 列出组合 | `useGetPortfolioApiPortfolioGet` |
| 6 | POST | `/api/portfolio` | 创建组合 | `useGetPortfolioApiPortfolioPost` |
| 7 | GET | `/api/portfolio/{id}` | 组合详情 | `useGetPortfolioApiPortfolioPortfolioIdGet` |
| 8 | PUT | `/api/portfolio/{id}` | 更新组合 | `useGetPortfolioApiPortfolioPortfolioIdPut` |
| 9 | DELETE | `/api/portfolio/{id}` | 删除组合 | `useGetPortfolioApiPortfolioPortfolioIdDelete` |
| 10 | GET | `/api/portfolio/{id}/events` | 组合事件 | `useGetEventsApiPortfolioPortfolioIdEventsGet` |
| 11 | POST | `/api/portfolio/{id}/compute_factors` | 触发因子计算 | `useGetComputeFactorsApiPortfolioPortfolioIdComputeFactorsPost` |
| 12 | POST | `/api/factor_value/batch` | 批量因子值 | `useGetBatchApiFactorValueBatchPost` |
| 13 | POST | `/api/aggregation/run` | 触发聚合 | `useGetRunApiAggregationRunPost` |
| 14 | GET | `/api/aggregation/last` | 最近聚合 | `useGetLastApiAggregationLastGet` |
| 15 | GET | `/api/aggregation/stats` | 聚合统计 | `useGetStatsApiAggregationStatsGet` |
| 16 | GET | `/api/factor_v2/scheduler/tasks` | 调度任务 | `useGetTasksApiFactorV2SchedulerTasksGet` |
| 17 | GET | `/api/cache/health` | 缓存健康 | `useGetHealthApiCacheHealthGet` |

> **注意**：orval 实际生成的 hook 名称以 `frontend/src/api/generated.ts` 为准（带前缀 `use` + `Api` + 路径 + Method）。

### 12.2 集成模板

**第 1 步**：在 `src/features/factor/hooks/` 下创建 `useFactorV2Advanced.ts`：

```typescript
// backend/web/frontend/src/features/factor/hooks/useFactorV2Advanced.ts
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import customInstance from '@/api/customInstance';
import type {
  GetPortfolioApiPortfolioGetResponse,
  PostPortfolioApiPortfolioPostRequest,
  // ... 其他类型从 '@/api/generated.schemas' 导入
} from '@/api/generated.schemas';

// ===== Portfolio 组合管理 =====
export const useListPortfolios = () => useQuery({
  queryKey: ['factor-v2-portfolios'],
  queryFn: () => customInstance<GetPortfolioApiPortfolioGetResponse>({
    url: '/api/portfolio',
    method: 'GET',
  }),
  staleTime: 30_000,
});

export const useCreatePortfolio = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: PostPortfolioApiPortfolioPostRequest) =>
      customInstance({ url: '/api/portfolio', method: 'POST', data }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['factor-v2-portfolios'] }),
  });
};

export const useDeletePortfolio = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (portfolioId: number) =>
      customInstance({ url: `/api/portfolio/${portfolioId}`, method: 'DELETE' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['factor-v2-portfolios'] }),
  });
};

// ===== Aggregation 聚合任务 =====
export const useRunAggregation = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => customInstance({ url: '/api/aggregation/run', method: 'POST' }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['aggregation-last'] });
      qc.invalidateQueries({ queryKey: ['aggregation-stats'] });
    },
  });
};

export const useAggregationStats = () => useQuery({
  queryKey: ['aggregation-stats'],
  queryFn: () => customInstance({ url: '/api/aggregation/stats', method: 'GET' }),
  staleTime: 60_000,
});

// ===== Cache Health 监控 =====
export const useCacheHealth = () => useQuery({
  queryKey: ['cache-health'],
  queryFn: () => customInstance({ url: '/api/cache/health', method: 'GET' }),
  refetchInterval: 30_000,  // 30s 刷新
  staleTime: 0,
});

// ===== V2 Scheduler 任务列表（与 web/api/scheduler.py 区分）=====
export const useFactorV2SchedulerTasks = () => useQuery({
  queryKey: ['factor-v2-scheduler-tasks'],
  queryFn: () => customInstance({ url: '/api/factor_v2/scheduler/tasks', method: 'GET' }),
  staleTime: 10_000,
});
```

**第 2 步**：创建业务转换纯函数（`src/lib/transforms/portfolio.ts`）：

```typescript
// backend/web/frontend/src/lib/transforms/portfolio.ts
import type { PortfolioDto } from '@/api/generated.schemas';

export interface PortfolioView {
  id: number;
  name: string;
  stockCount: number;
  klineType: string;
  updatedAt: string;
}

export function transformPortfolio(p: PortfolioDto): PortfolioView {
  return {
    id: p.portfolio_id,
    name: p.name,
    stockCount: p.codes?.length ?? 0,
    klineType: p.kline_type,
    updatedAt: p.updated_at,
  };
}

export function transformPortfolios(items: PortfolioDto[]): PortfolioView[] {
  return items.map(transformPortfolio);
}
```

**第 3 步**：创建 UI 组件（`src/features/factor/components/PortfolioManager.tsx`）：

```typescript
// backend/web/frontend/src/features/factor/components/PortfolioManager.tsx
import { useListPortfolios, useCreatePortfolio, useDeletePortfolio } from '../hooks/useFactorV2Advanced';
import { transformPortfolios } from '@/lib/transforms/portfolio';

export function PortfolioManager() {
  const { data, isLoading } = useListPortfolios();
  const create = useCreatePortfolio();
  const del = useDeletePortfolio();

  if (isLoading) return <CircularProgress />;
  const portfolios = transformPortfolios(data?.items ?? []);

  return (
    <Box>
      <Button onClick={() => create.mutate({ name: '新组合', codes: [], kline_type: 'K_DAY' })}>
        新建组合
      </Button>
      <List>
        {portfolios.map(p => (
          <ListItem key={p.id} secondaryAction={
            <IconButton onClick={() => del.mutate(p.id)}>删除</IconButton>
          }>
            <ListItemText primary={p.name} secondary={`${p.stockCount} 只股票`} />
          </ListItem>
        ))}
      </List>
    </Box>
  );
}
```

### 12.3 业务转换统一规范

**所有 V2 因子数据**必须经过 `lib/transforms/` 转换后再传递给组件：

| 命名空间 | transforms 文件 | 核心函数 |
|---------|----------------|---------|
| portfolio | `lib/transforms/portfolio.ts` | `transformPortfolio` / `transformPortfolios` |
| aggregation | `lib/transforms/aggregation.ts` | `transformAggregationRun` / `transformAggregationStats` |
| realtime_factor | `lib/transforms/realtimeFactor.ts` | `transformRealtimeFactor` |
| scheduler | `lib/transforms/scheduler.ts` | `transformSchedulerTask` / `transformSchedulerTasks` |
| cache | `lib/transforms/cache.ts` | `transformCacheHealth` |

**禁止**在组件中直接处理 `generated.ts` 的原始 DTO（违反分层原则）。

### 12.4 orval 重新生成流程

每次后端 Pydantic schema 变更后必须执行：

```bash
# 1. 启动后端（开发模式）
python start.py --dev

# 2. 重新生成 OpenAPI spec
python scripts/export_openapi.py

# 3. 前端重新生成 hook + schema
cd backend/web/frontend
npm run orval

# 4. 类型检查（验证无破坏性变更）
npm run typecheck

# 5. 提交时附 openapi-spec.json + generated.ts 的 diff
git add src/api/generated.ts src/api/generated.schemas.ts docs/openapi-spec.json
```

### 12.5 V2 因子集成验收清单

- [ ] 17 个端点全部有对应 hook
- [ ] 每个 hook 有对应 `lib/transforms/{module}.ts` 转换
- [ ] 至少 portfolio、aggregation、cache_health 有 UI 组件
- [ ] 或val 类型与后端 Pydantic schema 100% 对齐
- [ ] `npm run typecheck` 通过
- [ ] `npm run build` 通过
- [ ] `python scripts/smoke_test.py` 17 端点全 200

---

> **本节关联**：[V2版本功能规划-v2.md F-004 描述](file:///i:/Project/lianghua/docs/API架构升级/V2版本功能规划-v2.md)
