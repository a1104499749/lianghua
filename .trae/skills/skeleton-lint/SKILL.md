---
name: skeleton-lint
description: 扫描前端骨架屏规范合规性。验证无白屏加载、LoadingStateBus 使用、确定性伪随机、三级骨架体系、orval hooks 使用。Invoke when 用户说"检查骨架屏"/"skeleton lint"/"白屏检查" 或新增数据加载组件后或前端加载逻辑改动后。
---

# 骨架屏规范校验 (skeleton-lint)

**目的**：验证前端数据加载场景符合骨架屏规范，**确保零白屏、零阻塞、渐进式信息密度**，避免用户体验劣化。

## 何时触发

- 用户说"检查骨架屏" / "skeleton lint" / "白屏检查" / "loading 检查"
- 新增数据加载组件后
- 前端加载逻辑改动后（`useQuery` / `useEffect` / `useState` loading）
- 准备合并到 main 之前
- UI 布局重构后

## 8 项检查项（来源：`docs/架构/前端架构.md` §骨架屏 + `.trae/rules/12-frontend-loading.md`）

| # | 检查项 | 检测方式 | 期望 |
|---|--------|---------|------|
| 1 | **无白屏加载** | `grep "return null\|return <div" domains/ --include="*.tsx" \| grep -i "load"` | 加载场景不返回 null/空 div |
| 2 | **LoadingStateBus 使用** | `grep "useState.*loading\|setLoading" domains/ --include="*.tsx"` | 不手动管理 loading 状态（用 useAssetLoadStatus） |
| 3 | **确定性伪随机** | `grep "Math.random()" *Skeleton*.tsx` | 骨架屏不用 Math.random()（用 seeded random） |
| 4 | **三级骨架体系** | 检查 KLineSkeleton / FactorSkeleton / Skeleton 存在 | 页面级 + 区域级 + 元素级 |
| 5 | **骨架屏模拟真实结构** | 检查 Skeleton 组件有 animate-pulse + 结构化布局 | 不是简单灰色方块 |
| 6 | **orval hooks 使用** | `grep "fetch(" domains/ --include="*.tsx"` | 不手写 fetch（用 orval generated hooks） |
| 7 | **data-health API 不手写** | `grep "data-health" domains/ --include="*.tsx"` | data-health 调用用 orval hooks |
| 8 | **进度浮层实现** | 检查骨架屏组件有 message/progress props | 支持加载消息 + 进度条 |

## 执行方式

### 手工触发

```bash
# 全量扫描（纯 stdlib，零依赖，< 2s）
python .trae/skills/skeleton-lint/scripts/scan.py
```

### 输出格式

```text
[skeleton-lint] 2026-06-24 18:00
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
✅ 1. 无白屏加载               (0 hits)
❌ 2. LoadingStateBus 使用      (2 hits: FeatureContent.tsx, StrategyMonitorPanel.tsx)
       修复: 用 useAssetLoadStatus 替代 useState loading
✅ 3. 确定性伪随机              (KLineSkeleton: seeded random)
✅ 4. 三级骨架体系              (KLineSkeleton + FactorSkeleton + Skeleton)
✅ 5. 骨架屏模拟真实结构        (animate-pulse + 结构化)
❌ 6. orval hooks 使用          (1 hit: FeatureContent.tsx 手写 mock)
       修复: 用 orval hooks 替代 mockQuoteDetail
✅ 7. data-health API 不手写    (0 hits)
✅ 8. 进度浮层实现              (message + progress props)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PASS: 6/8  FAIL: 2/8
```

退出码：**0 = 全 PASS**，**1 = 有 FAIL**（CI 可直接 gate）。

## 三级骨架体系

| 级别 | 适用场景 | 组件 | 特征 |
|------|---------|------|------|
| 页面级 | 首次加载、冷启动 | KLineSkeleton | 完整布局骨架，模拟 K 线柱状图 |
| 区域级 | 区域数据切换 | FactorSkeleton | 区域内骨架，保留布局框架 |
| 元素级 | 单个组件加载 | Skeleton（UI 基础组件） | 单个元素脉冲占位 |

## 骨架屏开发规范

1. **模拟真实结构**：骨架屏形状必须接近最终内容，不能是简单的灰色方块
2. **脉冲动画**：使用 `animate-pulse` + `@shared/components/ui/Skeleton`
3. **确定性伪随机**：柱高用 seeded random（线性同余），避免每次渲染跳动
4. **进度浮层**：有进度数据时叠加进度条 + 消息
5. **消息提示**：显示加载阶段信息（如"加载 K 线数据..."、"计算因子..."）

```tsx
// ✅ 正确：确定性伪随机
function createSeededRandom(seed: number) {
  let s = seed;
  return () => {
    s = (s * 1664525 + 1013904223) & 0xffffffff;
    return (s >>> 0) / 0xffffffff;
  };
}

// ❌ 错误：Math.random 导致每次渲染柱高跳动
const height = Math.random() * 100;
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
```

## 严禁清单

- ❌ 白屏加载（必须显示骨架屏）
- ❌ 手动管理 loading 状态（必须用 LoadingStateBus）
- ❌ 骨架屏用 Math.random()（必须用确定性伪随机）
- ❌ 骨架屏用简单灰色方块（必须模拟真实结构）
- ❌ 在 `useGlobalStore` 塞数据加载状态（必须用 LoadingStateBus）
- ❌ 手写 data-health API 调用（必须用 orval hooks）
- ❌ 溯源弹窗放领域目录（必须放 `shared/components/data-health/`）

## 不做什么

- ❌ 不修改前端代码（只扫描报告）
- ❌ 不检查业务逻辑正确性
- ❌ 不跑 vitest（由 `ci-trigger` 负责）
- ❌ 不检查 TypeScript 类型（由 `ci-trigger` tsc 负责）

## 关联

- 上游依赖：`docs/架构/前端架构.md` §骨架屏 + `.trae/rules/12-frontend-loading.md`
- 配套 skill：`data-quality-check`（质量校验） / `arch-audit`（架构约束） / `ci-trigger`（构建验证）
- 源码：`frontend/src/domains/market-data/components/KLineSkeleton.tsx` + `frontend/src/domains/factor/components/FactorSkeleton.tsx` + `frontend/src/shared/components/ui/Skeleton.tsx`

## 进化

检查项可调整，但**改 8 项必须同步改 `docs/架构/前端架构.md` §骨架屏 + `.trae/rules/12-frontend-loading.md`**。任何对检查项的变更触发"规则进化"meta-rule（见 `.trae/rules/09-rule-evolution.md`）。
