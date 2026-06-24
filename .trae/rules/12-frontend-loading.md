---
alwaysApply: false
globs: frontend/src/**/*.{ts,tsx}
---

# 前端数据加载与骨架屏规范

> 本规则适用于前端所有数据加载场景。
> 配套文档：[数据基础设施层总体设计方案-v4.0](../../docs/重构方案/数据基础设施层总体设计方案-v3.0.md)

## 核心原则

1. **无白屏**：任何数据加载场景必须有骨架屏，禁止白屏
2. **零阻塞**：用户交互不被数据加载阻塞，加载在后台进行
3. **渐进式信息密度**：先骨架 → 概要数据 → 完整数据，逐步填充
4. **状态驱动**：骨架屏由 LoadingStateBus 驱动，不手动管理 loading 状态

## LoadingStateBus 使用规范

所有数据加载状态通过 `useLoadingStateBus`（Zustand store）管理：

```typescript
// ✅ 正确：通过 LoadingStateBus 驱动骨架屏
import { useAssetLoadStatus, useAssetProgress, klineAssetId, factorAssetId } from '@shared/hooks/useDataLoading';

const status = useAssetLoadStatus(klineAssetId(symbol, period));
const progress = useAssetProgress(klineAssetId(symbol, period));

if (status === 'loading') {
  return <KLineSkeleton message="加载 K 线数据..." progress={progress} />;
}

// ❌ 错误：手动管理 loading 状态
const [isLoading, setIsLoading] = useState(false);
if (isLoading) return <div>加载中...</div>;
```

## 骨架屏三级体系

| 级别 | 适用场景 | 组件示例 | 特征 |
|------|---------|---------|------|
| 页面级 | 首次加载、冷启动 | KLineSkeleton | 完整布局骨架，模拟最终内容结构 |
| 区域级 | 区域数据切换 | FactorSkeleton | 区域内骨架，保留布局框架 |
| 元素级 | 单个组件加载 | Skeleton | 单个元素脉冲占位 |

## 骨架屏开发规范

1. **模拟真实结构**：骨架屏形状必须接近最终内容，不能是简单的灰色方块
2. **脉冲动画**：使用 `animate-pulse` + `@shared/components/ui/Skeleton`
3. **进度浮层**：有进度数据时叠加进度条 + 消息
4. **消息提示**：显示加载阶段信息（如"加载 K 线数据..."、"计算因子..."）

```tsx
// ✅ 正确：三级骨架 + 进度浮层
export function FactorSkeleton({ message, progress }: FactorSkeletonProps) {
  return (
    <div className="flex flex-col gap-2">
      <HeaderSkeleton />      {/* 头部骨架 */}
      <FilterSkeleton />      {/* 筛选器骨架 */}
      <FactorListSkeleton />  {/* 因子列表骨架 */}
      {message && <ProgressOverlay message={message} progress={progress} />}
    </div>
  );
}
```

## 骨架屏判断模式

```tsx
// 首次加载（无旧数据）→ 显示骨架屏
const isInitialLoading = query.isLoading && !query.isPlaceholderData && data.length === 0;
if (isInitialLoading) {
  return <KLineSkeleton message="加载 K 线数据..." />;
}

// 切换加载（有旧数据）→ 保留旧内容 + 角标提示
const isSwitching = query.isFetching && !isInitialLoading;
return (
  <div className="relative">
    <Chart data={data} />
    {isSwitching && <SwitchingBadge />}
  </div>
);
```

## 数据溯源 UI 规范

数据溯源弹窗（DataLineageDialog）用于展示数据血缘：

```tsx
// ✅ 正确：使用 orval hooks + Dialog 受控模式
import { DataLineageDialog } from '@shared/components/data-health';
import { useGetLineageApiV1DataHealthLineageAssetIdGet } from '@infrastructure/api/generated/lianghuaQuantAPI';

const [open, setOpen] = useState(false);
const assetId = `kline:${symbol}:${period}`;

<DataLineageDialog open={open} onOpenChange={setOpen} assetId={assetId} />
```

**约束**：
- 溯源弹窗放 `shared/components/data-health/`（跨领域，不属于 8 领域）
- 直接消费 orval 生成的 hooks，不手写 API
- asset_id 格式与后端一致：`{type}:{symbol}:{period}[:{extra}]`

## WebSocket 数据同步规范

WS 消息通过 `useDataLoadingSync` 路由到 LoadingStateBus：

```typescript
// AppLayout 挂载一次
useDataLoadingSync();

// 各组件查询状态
const status = useAssetLoadStatus(assetId);
```

**WS 消息类型**（6 种数据事件）：
- `data.asset_ready` — 数据资产就绪
- `data.asset_stale` — 数据资产过期
- `data.asset_error` — 数据加载错误
- `data.loading_progress` — 加载进度
- `data.quality_issue` — 质量问题

## 严禁清单

- ❌ 白屏加载（必须显示骨架屏）
- ❌ 手动管理 loading 状态（必须用 LoadingStateBus）
- ❌ 骨架屏用简单灰色方块（必须模拟真实结构）
- ❌ 在 `useGlobalStore` 塞数据加载状态（必须用 LoadingStateBus）
- ❌ 手写 data-health API 调用（必须用 orval hooks）
- ❌ 溯源弹窗放领域目录（必须放 `shared/components/data-health/`）

## 速查命令

```bash
# 检查是否有白屏加载
grep -rn "return null\|return <div" frontend/src/domains/ --include="*.tsx" | grep -i "load"

# 检查是否手动管理 loading
grep -rn "useState.*loading\|setLoading" frontend/src/domains/ --include="*.tsx"

# 检查骨架屏使用
grep -rn "Skeleton" frontend/src/domains/ --include="*.tsx"
```
