---
name: skeleton-lint
description: 扫描前端骨架屏和加载状态实现，验证 8 条加载体验硬约束（三级骨架屏体系 / 过渡动画规范 / 错误重试 / LoadingStateBus 统一管理 / 无全局 loading 遮罩 / 进度展示规范）。扫描结果含违规位置、影响范围、修复建议。
---

# 骨架屏 Lint (skeleton-lint)

**目的**：每次前端 UI 代码变更后自动验证 8 条骨架屏与加载状态硬约束。**加载有骨架、失败可重试、进度可视化**，避免白屏和全局阻塞。

## 何时触发

- 用户说"骨架屏检查"/"加载体验"/"skeleton lint"
- 前端 UI 代码变更后（新增页面 / 列表 / 卡片组件）
- Phase 1 / 2 前端部分完成后
- 体验优化阶段

## 8 条骨架屏与加载约束

| # | 约束 | 检测方式 |
|---|---|---|
| 1 | **每个领域有页面级骨架屏** | 每个 domain 的 FeatureContent / SmartContextPanel 需有骨架态（Skeleton 或 loading 分支） |
| 2 | **K线区域有区域级骨架屏** | K线主图 + 副图 + 工具栏区域需有独立骨架屏（不是整页骨架） |
| 3 | **列表/卡片有元素级骨架屏** | 使用 `Skeleton` 组件的列表/卡片，加载时显示元素级占位 |
| 4 | **骨架→内容有过渡动画** | 骨架消失到内容显示需有 fade-in 200ms 过渡，不能突兀切换 |
| 5 | **加载失败有重试按钮** | 错误状态下必须有可点击的重试按钮，不能仅显示文字或空白 |
| 6 | **LoadingStateBus 正确使用** | 加载状态通过 LoadingStateBus 统一管理，不是每个组件各自维护 useState(loading) |
| 7 | **没有全局 loading 遮罩** | 不能有全屏遮罩式 loading，确保用户可操作其他区域 |
| 8 | **进度展示规范** | 状态栏进度条 + 区域进度环，长时任务有明确进度指示 |

## 执行方式

### 手工触发

```bash
# 全量扫描（纯 stdlib，零依赖，< 2s）
python .trae/skills/skeleton-lint/scripts/scan.py
```

### 输出格式

```text
[skeleton-lint] 2026-06-23 10:00
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
✅ 1. 页面级骨架屏覆盖            (6/8 domains 有骨架)
❌ 2. K线区域级骨架屏             (未检测到 KLineSkeleton)
       FIX: 创建 KLineChartArea 的区域级骨架组件
✅ 3. 元素级骨架屏使用            (Skeleton 组件被 12 处使用)
...
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PASS: 5/8  FAIL: 3/8
```

退出码：**0 = 全 PASS**，**1 = 有 FAIL**（CI 可直接 gate）。

### 命令行参数

- `--root <path>`：指定项目根目录（默认当前目录）
- `--json`：输出 JSON 格式（便于 CI 解析）

## 不做什么

- ❌ 不修改任何代码（只读扫描）
- ❌ 不跑浏览器 / 不测实际加载速度
- ❌ 不替代 E2E 测试的加载态验证
- ❌ 不评估视觉美观度（只验证机制是否存在）

## 关联

- 上游依赖：`docs/ui/10_UI线框设计_SmartWorkspace_v3.md` §8（加载体验规范）
- 配套 skill：`arch-audit`（架构硬约束） / `ci-trigger`（跑 vitest+tsc+build）
- 相关规则：`.trae/rules/12-frontend-loading.md`
