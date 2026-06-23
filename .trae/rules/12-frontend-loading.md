---
alwaysApply: false
globs:
  - "frontend/src/**/*.tsx"
  - "frontend/src/**/*.ts"
---

# 前端数据加载与骨架屏规范

## 定位

统一前端数据加载体验，从"白屏等待"升级为"骨架屏渐进式渲染"。所有异步数据加载场景必须有对应的加载状态反馈，用户永远不会看到空白页面。

核心原则：
1. **首屏可见**：骨架屏必须在 50ms 内渲染，给用户即时反馈
2. **渐进式渲染**：数据按优先级分块加载，先出骨架再填内容
3. **局部加载**：加载只影响对应区域，不阻塞整个页面
4. **优雅降级**：加载失败有重试机制，部分失败有占位提示

## LoadingStateBus

轻量级状态总线，订阅数据资产状态，驱动骨架屏显示。

### 位置

`frontend/src/shared/hooks/useDataLoading.ts`

### 三种状态

| 状态 | 说明 | 视觉表现 |
|---|---|---|
| `loading` | 数据加载中 | 显示骨架屏 |
| `ready` | 数据加载完成且质量合格 | 显示实际内容 |
| `error` | 加载失败或数据质量不达标 | 显示错误状态 + 重试 |

### 状态流转

```
loading ──数据就绪──→ ready
loading ──加载失败──→ error
  error ──用户重试──→ loading
  ready ──数据刷新──→ loading（保留旧数据 + 顶部进度条）
```

## 骨架屏三级体系

### 一级：页面级骨架屏（Page Skeleton）

整个领域页面首次进入时显示，模拟页面整体布局结构。

**使用场景**：首次进入某个领域 Tab、页面完全刷新

```tsx
// ✅ 正确：页面级骨架屏
function FeatureContent() {
  const { status } = useDataLoading(['kline:000001:day', 'factor:momentum_5:000001:day']);

  if (status === 'loading') {
    return <PageSkeleton variant="market-data" />;
  }
  return <MarketDataContent />;
}
```

### 二级：区域级骨架屏（Section Skeleton）

页面内各功能区块独立的骨架屏，K线区域、因子区域、持仓区域等各自独立加载。

**使用场景**：切换股票、切换周期、区域数据刷新

```tsx
// ✅ 正确：区域级骨架屏，各区域独立
function MarketDataContent() {
  return (
    <div className="flex flex-col gap-4">
      <KLineSection />      {/* 独立骨架 */}
      <FactorSection />     {/* 独立骨架 */}
      <WatchlistSection />  {/* 独立骨架 */}
    </div>
  );
}
```

### 三级：元素级骨架屏（Element Skeleton）

单个卡片、列表项、图表的骨架屏，粒度最细。

**使用场景**：列表滚动加载、卡片数据懒加载

```tsx
// ✅ 正确：元素级骨架屏
function StockCard({ code }: { code: string }) {
  const { data, status } = useStockQuote(code);

  if (status === 'loading') {
    return <CardSkeleton variant="stock-quote" />;
  }
  return <StockCardContent data={data} />;
}
```

## 过渡动画规范

### 骨架 → 内容

- 动画：`fade-in 200ms ease-out + 轻微 scale(0.98 → 1)`
- 触发条件：数据加载完成，状态从 `loading` 变为 `ready`
- 禁止直接切换（硬切闪屏）

```tsx
// ✅ 正确：统一的过渡动画组件
<SkeletonContent isLoading={isLoading}>
  <ActualContent data={data} />
</SkeletonContent>
```

### 内容刷新

- 动画：`pulse 1 次`（顶部进度条 + 轻微亮度变化）
- 触发条件：已有数据情况下刷新数据
- 保留旧数据，不显示骨架屏

### 错误状态

- 视觉：`红色边框 + 错误图标 + 重试按钮`
- 动画：`fade-in 150ms`
- 必须包含：错误原因简述 + 重试按钮 + 展开查看详情

```tsx
// ✅ 正确：错误状态有重试
<ErrorState
  message="K线数据加载失败"
  detail={error.message}
  onRetry={refetch}
/>
```

## 进度展示规范

### 全局进度条（StatusBar）

- 位置：顶部状态栏下方
- 显示条件：P0 / P1 级任务执行中
- 样式：细线条进度条（高度 2px），从左到右填充
- 多任务时合并显示总体进度

### 区域级进度环

- 位置：区域标题右侧
- 显示条件：区域数据加载中
- 样式：环形进度条（直径 16px）
- 加载完成后淡出消失

### 百分比 + 文字描述

- 格式：`{percentage}% · {description}`
- 示例：`67% · 正在加载 K 线数据`
- 只在 P0/P1 任务且预计耗时 > 1s 时显示文字

## 错误状态处理

### 网络错误

- 视觉：红色边框 + 网络错误图标
- 操作：主按钮「重试」+ 次按钮「检查网络设置」
- 自动重试：网络错误自动重试 2 次（间隔 1s / 3s），失败后显示手动重试

### 数据质量低

- 视觉：黄色警告标识（角标或边框）
- 操作：数据仍可查看，但标注「数据质量较低，仅供参考」
- 触发条件：质量评分 < 60 分

### 部分数据缺失

- 视觉：灰色占位 + 「数据不足」提示文字
- 操作：不阻断其他数据展示
- 触发条件：部分字段缺失但整体可用

```tsx
// ✅ 正确：分级错误处理
function DataContent({ assetId }: { assetId: string }) {
  const { status, data, error, quality } = useDataLoading([assetId]);

  if (status === 'error') {
    return <ErrorState message="加载失败" detail={error?.message} onRetry={() => {}} />;
  }

  if (quality && quality.score < 60) {
    return (
      <div className="border border-yellow-500/30 rounded-lg p-4">
        <div className="text-yellow-400 text-sm mb-2">数据质量较低，仅供参考</div>
        <ActualContent data={data} />
      </div>
    );
  }

  return <ActualContent data={data} />;
}
```

## useDataLoading hook 规范

### 位置

`frontend/src/shared/hooks/useDataLoading.ts`

### 接口定义

```typescript
interface UseDataLoadingOptions {
  /** 当所有资产都 ready 时才返回 ready，否则返回 loading */
  mode?: 'all' | 'any';
  /** 自动重试次数，默认 2 */
  retry?: number;
}

interface AssetStatus {
  assetId: string;
  status: 'loading' | 'ready' | 'error';
  progress: number; // 0 ~ 1
  error?: Error;
  qualityScore?: number;
}

interface UseDataLoadingResult {
  /** 整体状态 */
  status: 'loading' | 'ready' | 'error';
  /** 整体进度（加权平均） */
  progress: number;
  /** 各资产状态 */
  assets: Record<string, AssetStatus>;
  /** 重试所有失败的资产 */
  retry: () => void;
  /** 加载是否完成（ready 或 error） */
  isDone: boolean;
}

function useDataLoading(
  assetIds: string[],
  options?: UseDataLoadingOptions
): UseDataLoadingResult;
```

### 自动订阅/取消订阅

- `useEffect` 中订阅 `LoadingStateBus`
- 组件卸载时自动取消订阅
- `assetIds` 变化时重新订阅

```typescript
// ✅ 正确：自动管理订阅生命周期
function useDataLoading(assetIds: string[], options?: UseDataLoadingOptions) {
  const [result, setResult] = useState<UseDataLoadingResult>(...);

  useEffect(() => {
    const unsubscribe = LoadingStateBus.subscribe(assetIds, (status) => {
      setResult(computeOverallStatus(status, options?.mode ?? 'all'));
    });
    return () => unsubscribe();
  }, [assetIds.join(','), options?.mode]);

  return result;
}
```

## 验证方式（机器可执行 · 2026-06-23 新增）

### 静态扫描（arch-audit 自动执行）
```bash
# 退出码 0 = 通过，非 0 = 失败
# 1. 禁止加载中显示空白白屏（有数据请求的组件必须有 loading 态）
grep -rn "useQuery\|useGet" frontend/src/domains/ --include="*.tsx" | \
  while read line; do
    file=$(echo "$line" | cut -d: -f1)
    # 检查对应组件是否有 loading 处理
    if ! grep -q "isLoading\|isPending\|status.*loading\|Skeleton" "$file"; then
      echo "MISSING SKELETON: $file"
    fi
  done  # 期望 0 行输出

# 2. 禁止全局 loading 遮罩（影响用户操作其他区域）
grep -rn "position.*fixed.*inset-0\|fullscreen.*loading\|LoadingOverlay\|loading.*overlay" frontend/src/ --include="*.tsx" --include="*.ts" | grep -v "node_modules"  # 期望 0 行

# 3. 骨架屏必须用统一组件（禁止手写骨架样式）
grep -rn "animate-pulse.*bg-" frontend/src/domains/ --include="*.tsx" | grep -v "Skeleton\|skeleton"  # 期望 0 行

# 4. 加载失败必须有重试按钮
grep -rn "isError\|isError\|status === 'error'" frontend/src/domains/ --include="*.tsx" | \
  while read line; do
    file=$(echo "$line" | cut -d: -f1)
    if ! grep -q "retry\|refetch\|Retry" "$file"; then
      echo "MISSING RETRY: $file"
    fi
  done  # 期望 0 行输出

# 5. 禁止在 useEffect 里直接发请求 + setState（必须走 React Query / useDataLoading）
grep -rn "useEffect.*fetch\|useEffect.*axios\|useEffect.*apiClient" frontend/src/ --include="*.tsx" --include="*.ts" | grep -v "node_modules"  # 期望 0 行
```

### 自动化测试
```bash
cd frontend && pnpm exec vitest run --reporter=verbose src/shared/hooks/useDataLoading.test.ts
cd frontend && pnpm exec vitest run --reporter=verbose src/shared/components/ui/skeleton.test.tsx

# 视觉回归测试（骨架屏样式一致性）
cd frontend && pnpm exec vitest run --reporter=verbose src/**/*.visual.test.tsx
```

### KPI 阈值
| 指标 | 阈值 | 监控 |
|---|---|---|
| 首屏骨架屏显示 | < 50ms | 每次 release |
| 骨架屏 → 内容过渡动画 | 200ms ± 20ms | 每周 |
| 有数据请求的页面骨架屏覆盖率 | 100% | 每次 PR |
| 错误状态重试按钮覆盖率 | 100% | 每次 PR |
| useDataLoading 内存泄漏（订阅未取消） | 0 | 每次 release |

### 失败后果
- 退出码 1 → 阻塞 CI
- 触发 `arch-audit` skill 自动扫描
- 骨架屏覆盖率不达标 → 禁止上线

### 对应 skill
- 强制执行：[`arch-audit`](../skills/arch-audit/SKILL.md)
- 视觉检查：[`visual-regression`](../skills/visual-regression/SKILL.md)
- 性能监控：[`frontend-perf`](../skills/frontend-perf/SKILL.md)

## 前端加载严禁清单

引用 00 全局严禁清单，额外约束：
- ❌ 加载中显示空白白屏（有数据请求就必须有骨架屏）
- ❌ 全局 loading 遮罩（覆盖全屏，阻塞用户操作其他区域）
- ❌ 骨架屏样式不统一（必须用 `shared/components/ui/` 下的统一骨架组件）
- ❌ 加载失败无重试按钮（用户必须能主动重试）
- ❌ 在 `useEffect` 里直接发请求 + `setState`（必须走 React Query 或 `useDataLoading`）
- ❌ 骨架屏硬切内容（必须有 fade-in 过渡动画）
- ❌ 一个区域加载失败导致整页不可用（局部错误局部处理）
