# 量化分析平台 - 前端 API 文档

> 前端基于 React + TypeScript + Axios 构建，通过 `apiClient.ts` 统一调用后端 API。
> `apiClient` 自动解包后端 `{code, data, message}` 格式，前端服务层直接获得纯净数据对象。
> **重要**: 成功和错误都用 `message` 字段传递信息，前端统一读取 `response.message`。

---

## 1. 前端 API 架构

### 1.1 调用链路

```
React 组件
  → Service 层 (services/*.ts)
    → apiClient.ts (Axios 拦截器自动解包)
      → Flask 后端 (统一 {code, data, message} 格式)
```

### 1.2 核心文件

| 文件 | 职责 |
|------|------|
| `services/apiClient.ts` | 统一 API 客户端（Axios 实例 + 拦截器） |
| `types/api.ts` | `ApiResponse` 类型定义（`{code, data, message}`） |
| `types/errorCodes.ts` | 前端错误码常量（与后端 `ApiErrorCode` 保持一致） |
| `services/*.ts` | 各业务模块 Service（调用 `apiClient` 获取数据） |

---

## 2. apiClient.ts 使用指南

### 2.1 自动解包机制

后端返回 `{code: 0, data: {...}, message: "success"}` → `apiClient` 拦截器自动提取 `data` 字段 → Service 拿到的是 `{...}` 本身（无需 `.data`）。

```typescript
// ✅ 正确：apiClient 自动解包，直接拿到 data
const stocks = await apiClient.get<Record<string, StockInfo>>('/api/stocks');

// ❌ 错误：不要手动 .data（apiClient 已经解包了）
const raw = await apiClient.get<any>('/api/stocks');
const data = raw.data; // 运行时 raw 已经是 {data: {...}}，raw.data 是 undefined
```

### 2.2 标准调用模式

```typescript
import apiClient from '@/services/apiClient';
import type { StockInfo } from '@/types/stock';

// GET 请求（带类型参数 T）
const data = await apiClient.get<StockInfo[]>('/api/stocks');

// POST 请求（带请求体）
await apiClient.post<void>('/api/backtest_all', {
  strategy: 'ma_cross',
  kline_type: 'K_DAY',
});

// 错误处理
try {
  const data = await apiClient.get<DataType>('/api/example');
  console.log(data);
} catch (error) {
  if ((error as any).isApiError) {
    const apiCode = (error as any).apiCode;
    // apiCode 对应后端 ApiErrorCode 常量
    console.error('业务错误:', apiCode, (error as Error).message);
  }
}
```

### 2.3 apiClient 导出方法

| 方法 | 签名 | 说明 |
|------|------|------|
| `get<T>` | `(url, config?) => Promise<T>` | GET 请求，返回 `data` 字段（类型 `T`） |
| `post<T>` | `(url, data?, config?) => Promise<T>` | POST 请求 |
| `put<T>` | `(url, data?, config?) => Promise<T>` | PUT 请求 |
| `delete<T>` | `(url, config?) => Promise<T>` | DELETE 请求 |
| `patch<T>` | `(url, data?, config?) => Promise<T>` | PATCH 请求 |

---

## 3. 错误码体系

### 3.1 前端错误对象结构

当后端返回业务错误（`code !== 0`）或网络错误时，`apiClient` 抛出的 Error 对象包含：

```typescript
interface ApiError extends Error {
  isApiError: true;        // 标记为 API 错误（区别于普通 Error）
  isBusinessError: boolean;  // 是否为业务错误（HTTP 2xx 但 code !== 0）
  apiCode: number;        // 后端错误码（对应 ApiErrorCode）
  statusCode?: number;    // HTTP 状态码（网络错误时为 0 或 undefined）
  message: string;        // 错误信息（来自后端 response.message 字段）
}
```

### 3.2 错误码常量（与后端对齐）

前端 `types/errorCodes.ts` 导出与后端 `api_utils.ApiErrorCode` 完全一致的常量：

```typescript
import { ApiErrorCode, ErrorMessages, getErrorMessage } from '@/types/errorCodes';

// 示例：判断是否为"股票不存在"错误
if (isApiError(error) && error.apiCode === ApiErrorCode.STOCK_NOT_FOUND) {
  showToast('股票不存在，请检查代码');
}
```

完整错误码表见 `docs/API_UNIFICATION_SPEC.md` 第二章。

---

## 4. Service 层文件清单

> 所有 Service 文件位于 `web/frontend/src/services/`，统一使用 `apiClient` 调用后端 API。

| 文件 | 职责 | 主要方法 |
|------|------|---------|
| `apiClient.ts` | 统一 API 客户端（基础设施） | `get`, `post`, `put`, `delete`, `patch` |
| `klineService.ts` | K 线数据、市场快照、搜索 | `getKLine`, `getMarketSnapshot`, `searchStocks` |
| `backtestService.ts` | 回测结果、批量回测 | `getBacktestResults`, `runBacktest` |
| `factorService.ts` | 因子列表、因子计算、IC 分析 | `getFactorList`, `calculateFactor`, `runIcAnalysis` |
| `statsService.ts` | 统计摘要、标注 | `getStatsSummary`, `getAnnotations` |
| `riskService.ts` | 风控配置读写 | `getRiskConfig`, `updateRiskConfig`, `applyPreset` |
| `tradeService.ts` | 交易记录、持仓 | `getTrades`, `getHoldings`, `getKLineMarkers` |
| `alertService.ts` | 预警规则 CRUD | `getRules`, `createRule`, `deleteRule`, `toggleRule` |
| `indicatorService.ts` | 技术指标计算 | `getIndicators` |
| `strategyService.ts` | 策略列表（前端硬编码） | `getStrategies` |
| `announcementService.ts` | 公告（**死代码**，后端 API 未实现） | `getAnnouncements` |

---

## 5. 常见错误模式

### 5.1 双重复包（已修复的历史 bug）

```typescript
// ❌ 错误：apiClient 已解包，再手动 .data 会导致 undefined
const raw = await apiClient.get<any>('/api/backtest_results');
const data = raw.data; // 运行时错误：raw 是数组，data 是 undefined

// ✅ 正确
const data = await apiClient.get<BacktestSummary[]>('/api/backtest_results');
```

### 5.2 transform 函数中检查 `resp.code`（已修复）

```typescript
// ❌ 错误（历史 bug）：apiClient 已解包，resp 是数组，没有 code 属性
// 导致 resp.code !== 0 永远为 true，搜索永远返回空结果
function transformSearchResults(resp: any) {
  if (resp.code !== 0) return []; // BUG!
  return resp.data || [];
}

// ✅ 正确：直接处理数据
function transformSearchResults(data: SearchResult[]) {
  return data || [];
}
```

### 5.3 旧格式兼容（过渡期注意事项）

部分后端 API 在统一化前可能返回旧格式（`{success: true, data: ...}`）。`apiClient` 拦截器会检测格式：
- 有 `code` 字段 → 按统一格式处理
- 无 `code` 字段 → 直接返回 body（兼容静态文件等旧接口）

前端 Service **不应**手动处理 `code` 字段判断，这是 `apiClient` 的职责。

---

## 6. 开发规范

### 6.1 新增 API 调用步骤

1. 在对应 `services/xxxService.ts` 中新增方法
2. 使用 `apiClient.get<T>()` / `apiClient.post<T>()` 调用
3. **不要**手动解包（`.data`）——`apiClient` 已处理
4. 类型 `T` 使用 `types/` 下已定义的接口，或内联定义

### 6.2 示例：新增一个 API 调用

```typescript
// services/exampleService.ts
import apiClient from './apiClient';
import type { ApiResponse } from '@/types/api';

export interface NewDataType {
  id: number;
  name: string;
}

export async function fetchNewData(code: string): Promise<NewDataType[]> {
  // apiClient.get<T> 的 T 是后端 data 字段的类型
  // 所以这里 T = NewDataType[]，而非 ApiResponse<NewDataType[]>
  const data = await apiClient.get<NewDataType[]>(`/api/example/${code}`);
  return data; // 直接返回 NewDataType[]，无需 .data
}
```

---

**文档维护**：当新增/修改后端 API 时，需同步更新 `docs/后端API文档.md` 和本文件。
