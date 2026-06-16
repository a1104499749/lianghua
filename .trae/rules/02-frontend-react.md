---
alwaysApply: false
globs: backend/web/frontend/src/**/*.{ts,tsx}
description: 编写或修改前端 React/TypeScript 代码时生效
---

# 前端 React/TypeScript 开发规范

> **适用范围**：`backend/web/frontend/src/**/*.{ts,tsx}`  
> **技术栈**：React 18 + TypeScript + Vite + MUI + Zustand + React Query

## 1. 文件组织与命名

### 1.1 目录结构约定

```
src/
├── api/                  # API 相关（未来 orval 生成代码放这里）
│   ├── generated.ts      # orval 自动生成（不要手动修改）
│   └── customInstance.ts # 自定义 HTTP 实例（对接 apiClient）
├── components/           # UI 组件
│   ├── common/           # 通用组件
│   ├── layout/           # 布局组件
│   └── {module}/         # 模块专属组件
├── hooks/                # 自定义 Hooks
├── services/             # API 服务层（当前手写，未来替换为 orval Hooks）
├── stores/               # Zustand 状态管理
├── types/                # TypeScript 类型定义
│   ├── api.ts            # 基础 API 响应类型 + 错误码
│   └── {module}.ts       # 模块类型定义
└── App.tsx               # 应用入口
```

### 1.2 命名规范

| 类型 | 规范 | 示例 |
|------|------|------|
| 组件文件 | PascalCase.tsx | `AlertPanel.tsx`, `KlineChart.tsx` |
| 工具/Hook 文件 | camelCase.ts | `useApiQuery.ts`, `formatDate.ts` |
| Service 文件 | camelCase + Service.ts | `alertService.ts`, `klineService.ts` |
| 类型文件 | camelCase.ts | `alert.ts`, `factorValue.ts` |
| 组件名 | PascalCase | `<DataTable>`, `<LoadingSpinner>` |
| Hook 名 | use + PascalCase | `useApiQuery()`, `useBacktestData()` |
| Props 接口 | 组件名 + Props | `ChartCardProps`, `ConfirmDialogProps` |
| CSS 类名 | kebab-case（MUI 用 sx prop） | - |

## 2. API 调用规范

### 2.1 使用 apiClient 统一调用

```typescript
import apiClient from '@/services/apiClient';

// ✅ 正确：使用 apiClient，自动解包 {code, data, message}
const data = await apiClient.get<StockInfo[]>('/api/search_stocks?q=' + keyword);

// ❌ 错误：直接使用 axios（跳过了自动解包和错误处理）
const response = await axios.get('/api/search_stocks');
const data = response.data.data;  // 不要这样！
```

### 2.2 Service 层模板

```typescript
/**
 * {模块名} Service
 * 对应后端 /api/{module} 蓝图
 */

import apiClient from './apiClient';
import type { SomeResponse } from '../types/{module}';

export const {moduleName}Service = {
  /** 简短描述 */
  {methodName}: (params: RequestType): Promise<ResponseType> =>
    apiClient.get<{field: ResponseType}>('/api/{endpoint}', { params }),
    
  /** POST 请求示例 */
  createItem: (body: CreateRequest): Promise<CreateResponse> =>
    apiClient.post('/api/{endpoint}', body),
};
```

### 2.3 错误处理

```typescript
// apiClient 已统一将业务错误转为 Error 对象（含 apiCode、isApiError 属性）
try {
  const data = await someService.getData();
} catch (error) {
  // error.isApiError === true → 后端业务错误（code !== 0）
  // error.apiCode → 业务错误码（对应 ApiErrorCode 枚举）
  // error.isNetworkError → 网络连接失败
  // error.isServerError → 服务端 5xx
  
  if ((error as any).isApiError) {
    console.error(`API Error [${(error as any).apiCode}]: ${error.message}`);
    // 显示用户友好错误信息
  }
}
```

## 3. 类型定义规范

### 3.1 模块类型文件结构

```typescript
/**
 * {模块名} system types.
 * 
 * ⚠️ 注意：此类型必须与后端 Pydantic 模型保持一致。
 * 后端模型位置：backend/web/api/{module}.py 或 backend_fastapi/models/{module}.py
 */

/** 字段说明 */
export type SomeType =
  | 'value_a'
  | 'value_b'
  | 'value_c';

/** 实体说明 */
export interface SomeEntity {
  id?: string;
  name: string;
  /** 可选字段说明 */
  items?: SomeSubEntity[];
}

/** 创建请求 */
export interface CreateSomeRequest {
  name: string;
  items: SomeSubEntity[];
}
```

### 3.2 API 响应基础类型（已在 api.ts 定义）

```typescript
// 所有 API 响应的通用包装
interface ApiResponse<T> {
  code: number;     // 0=成功
  data: T;          // 业务数据
  message?: string; // 信息
}

// apiClient 自动解包，调用方直接获得 T 类型
```

### 3.3 类型导出

```typescript
// types/index.ts 集中导出
export type { AlertOperator, AlertLogic } from './alert';
export interface { AlertRule, AlertHistoryRecord, CreateAlertRequest } from './alert';
export type { KlineType } from './stock';
// ...
```

## 4. 组件开发规范

### 4.1 函数式组件 + Hooks

```typescript
// ✅ 正确：函数式组件
export const MyComponent: React.FC<MyComponentProps> = ({ title, onData }) => {
  const [loading, setLoading] = useState(false);
  const { data, error } = useApiQuery(someService.getData);

  if (loading) return <LoadingSpinner />;
  if (error) return <ErrorMessage error={error} />;

  return (
    <Box>
      <Typography variant="h6">{title}</Typography>
      {/* ... */}
    </Box>
  );
};

// ❌ 错误：Class 组件（本项目不使用）
class MyComponent extends React.Component { ... }
```

### 4.2 使用 MUI 组件库

```tsx
import { Box, Typography, Button, Card, CardContent, Table, TableBody, TableCell, TableContainer, TableRow, TableHead, Chip, LinearProgress, Skeleton, Tooltip, Dialog, DialogTitle, DialogContent, DialogActions, TextField, Select, MenuItem, Tabs, Tab, IconButton, Menu, MenuItem, Switch, FormControlLabel, Divider, Paper, Grid } from '@mui/material';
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
  <DataRow key={item.id} data={item} />  // 必须有 key
))}
```

### 4.4 国际化

项目主要面向中文用户：
- UI 文本使用中文
- 代码注释使用中文
- API 错误消息使用中文
- 变量名/函数名使用英文

## 5. 状态管理规范

### 5.1 Zustand Store 结构

```typescript
interface AppState {
  // 状态
  selectedStock: StockInfo | null;
  klineType: KlineType;

  // Actions（同步）
  setSelectedStock: (stock: StockInfo | null) => void;
  setKlineType: (ktype: KlineType) => void;

  // Async Actions（异步）
  fetchKlineData: (code: string, ktype: KlineType) => Promise<void>;
}

export const useAppStore = create<AppState>((set, get) => ({
  // 初始状态
  selectedStock: null,
  klineType: 'K_DAY',

  // 同步 actions
  setSelectedStock: (stock) => set({ selectedStock: stock }),
  setKlineType: (ktype) => set({ klineType: ktype }),

  // 异步 actions
  fetchKlineData: async (code, ktype) => {
    try {
      const data = await klineService.getKline(code, ktype);
      set({ klineData: data });
    } catch (error) {
      console.error('Failed to fetch kline:', error);
    }
  },
}));
```

## 6. 性能优化规范

### 6.1 大数据量渲染

```typescript
// ✅ 使用虚拟滚动
import { VirtualScroller } from '@mui/base/VirtualScroller';
// 或 react-window / @tanstack/react-virtual

// ✅ 分页加载
const [page, setPage] = useState(0);
const PAGE_SIZE = 50;
```

### 6.2 防止不必要的重渲染

```typescript
// ✅ 使用 React.memo 包裹纯展示组件
export const DataRow = React.memo(({ data }: DataRowProps) => { ... });

// ✅ 使用 useMemo 缓存计算结果
const sortedData = useMemo(() => [...data].sort((a, b) => b.value - a.value), [data]);

// ✅ 使用 useCallback 缓存回调函数
const handleClick = useCallback((id: string) => { onSelect(id); }, [onSelect]);
```

## 7. 禁止事项

- ❌ 禁止在组件内直接使用 `axios`（必须通过 `apiClient`）
- ❌ 禁止手动解析 `{code, data, message}` 格式（apiClient 已自动解包）
- ❌ 禁止在前端硬编码 API URL 的 base 部分（只写路径如 `/api/alert/rules`）
- ❌ 禁止使用 `any` 类型（必须有明确类型注解）
- ❌ 禁止在 render 函数中创建新的函数/对象引用（导致子组件不必要重渲染）
- ❌ 禁止使用 `dangerouslySetInnerHTML`（XSS 风险）
- ❌ 禁止在 useEffect 中缺少依赖数组

## 8. 业务模块边界规则（与后端协作）

> 本节定义前端职责边界，避免与后端 / 本地存储职责混乱。后端对应规则见 `01-backend-python.md` §6。

### 8.1 三层职责清晰划分

| 层 | 目录 | 职责 | 典型内容 |
|----|------|------|---------|
| **远程 API 层** | `src/api/generated.ts`（orval 生成） | 自动生成 React Query Hooks + TS 类型 | `useGetIncomeApiFinance...` |
| **本地存储层** | `src/lib/storage/` | 纯前端持久化（localStorage / IndexedDB） | `noteStorage.ts` |
| **业务转换层** | `src/lib/transforms/` | 数据归一化 / 字段映射 / 业务语义 | `event.ts` / `stock.ts` / `trade.ts` / `risk.ts` |

### 8.2 `services/` 目录使用规范（精简原则）

`src/services/` 目录**只能包含**以下两类文件，其他禁止：

1. **HTTP 客户端封装**：`apiClient.ts`（基于 axios，统一拦截、自动解包）
2. **WebSocket 客户端**：`wsService.ts`（基于原生 WS，封装重连 / 消息分发）

❌ **禁止**：
- 在 `services/` 目录新增 `xxxService.ts` 文件（如 `noteService.ts` / `strategyService.ts`）
- 在 `services/` 写业务逻辑（业务逻辑放 transforms/ 或 hook 内）
- 在 `services/` 写本地存储（本地存储放 `lib/storage/`）

✅ **正确做法**：
- 新增远程 API → 由 orval 自动生成 hook，直接 `import { useXxxApi... } from '@/api/generated'`
- 新增本地存储 → 在 `lib/storage/` 创建 `xxxStorage.ts`，暴露纯静态方法
- 新增业务转换 → 在 `lib/transforms/` 创建 `xxx.ts`，暴露纯函数

### 8.3 本地存储层（`lib/storage/`）规范

- ✅ 文件位置：`src/lib/storage/{name}Storage.ts`
- ✅ 导出：默认导出 `xxxStorage` 对象 + 命名导出类型
- ✅ 内部：纯函数 + 静态方法，**不依赖 React**、**不依赖 API 客户端**
- ✅ 数据结构：放 `src/types/{name}.ts` 中定义
- ❌ 禁止：在 storage 内调用 `apiClient`（违反"纯前端"原则）
- ❌ 禁止：把 storage 文件命名为 `*Service.ts`（混淆职责）

```typescript
// ✅ 正确示例：src/lib/storage/noteStorage.ts
import type { Note } from '@/types/note';

export const noteStorage = {
  getNotes(stockCode?: string): Note[] { ... },
  saveNote(note: Omit<Note, 'id' | 'created_at' | 'updated_at'>): Note { ... },
  updateNote(id: string, content: string, title?: string): Note { ... },
  deleteNote(id: string): void { ... },
};
```

### 8.4 业务转换层（`lib/transforms/`）规范

- ✅ 文件位置：`src/lib/transforms/{module}.ts`
- ✅ 内容：纯函数，输入 → 输出，**无副作用**
- ✅ 命名：`unwrap()` / `transformXxx()` / `buildXxx()` / `selectXxx()`（orval `select` 用）
- ✅ 可以引用 types，但**不能引用 React/store/apiClient**
- ❌ 禁止：在 transforms 中发请求 / 改 store / 调用 hook

```typescript
// ✅ 正确示例：src/lib/transforms/event.ts
export interface OrvalEnvelope<T> { data: T; status: number; }

export function unwrap<T>(resp: OrvalEnvelope<T> | T | undefined | null): T | null {
  if (resp == null) return null;
  if (typeof resp === 'object' && 'data' in (resp as object) && 'status' in (resp as object)) {
    return (resp as OrvalEnvelope<T>).data;
  }
  return resp as T;
}
```

### 8.5 Hook 层规范

- ✅ 文件位置：`src/features/{module}/hooks/useXxx.ts`
- ✅ 内容：React Query Hook 包装 + `select` 转换 + 业务 state 聚合
- ✅ 命名：`useXxxQuery` / `useXxxMutation` 或简洁 `useXxx`
- ✅ 返回：标准 React Query 接口（`{ data, isLoading, error, refetch }` 等）
- ❌ 禁止：hook 中包含远程 API 调用代码（已由 orval 生成）
