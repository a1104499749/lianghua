# K线图组件升级 - 系统设计文档

> 版本：v1.0 | 日期：2026-06-11 | 状态：已交付 + 收尾中
>
> 参考：WebV1 KlineView 架构（v4.0）+ 当前 Lianghua 项目架构
>
> **2026-06-11 更新**：已完成 5 个 P0 任务（基础架构 / 面板重构 / 指标交互 / 信号+画线 / 集成测试），合计 22 + 10 + 6 + 14 = 52 个文件交付。当前 tsc 零错误。Flask 后端需在 5023 端口运行。笔记增强：时间排序 + K 线图叠加。
>
> **目标**：在保持现有技术栈的前提下，升级 KLineChart 组件实现完整的指标叠加功能

---

## Part A: 系统设计

### 1. Implementation Approach

#### 1.1 核心技术挑战

| 挑战 | 说明 | 解决策略 |
|------|------|---------|
| **指标叠加渲染** | 需要在 K 线图上叠加 MA/EMA/BOLL/SAR/VWAP 等指标线条 | 利用 LWC v5 的 `addSeries(LineSeries)` API，在主 chart 上动态创建/销毁指标线 series |
| **独立指标子图** | MACD/RSI/KDJ 等需要独立的图表面板 | 每个独立指标创建独立的 `IChartApi` 实例，通过 `CanvasSyncManager` 实现跨面板同步 |
| **跨面板同步** | 主图和子图的十字光标、时间轴需要联动 | 参考 WebV1 的 `CanvasSyncManager`，使用事件订阅 + `_isSyncing` flag 防循环 |
| **性能优化** | 大量数据（1000+ K线）下多个 chart 实例 + 多条指标线的渲染性能 | LWC 内置虚拟化 + useMemo 缓存计算结果 + React.memo 减少重渲染 |
| **渐进式迁移** | 不破坏现有功能，保持 IndicatorConfig 和 useIndicatorStore 兼容 | 新增组件，不修改现有核心接口；通过适配层桥接新旧状态 |

#### 1.2 框架与库选型

| 技术 | 版本 | 用途 | 理由 |
|------|------|------|------|
| TradingView Lightweight Charts | v5.0.0 (已有) | 图表渲染引擎 | 项目已有依赖，API 稳定，内置虚拟化 |
| React | ^18.3.1 (已有) | UI 框架 | 保持现有技术栈 |
| Zustand | ^5.0.14 (已有) | 状态管理 | 已用于 useIndicatorStore，轻量高效 |
| @tanstack/react-query | ^5.59.0 (已有) | 数据获取 | 已用于 K 线数据获取 |
| @mui/material | ^5.16.7 (已有) | UI 组件库 | 保持现有技术栈 |

**不需要新增任何第三方依赖**。所有功能基于现有的 Lightweight Charts API 实现。

#### 1.3 架构模式

采用 **分层组件架构** + **面板系统设计模式**：

```
┌─────────────────────────────────────────────────────────┐
│              L4 — 容器层 (Container)                       │
│  KLineView (升级版)                                       │
│  ├── 面板布局管理                                         │
│  ├── 指标选择/配置协调                                    │
│  └── OHLCV 信息栏                                        │
└────────────────────┬────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────┐
│              L3 — 面板层 (Panels)                         │
│  MainPanel (K线 + 叠加指标)                               │
│  SubPanel[] (独立指标: MACD/RSI/KDJ/...)                 │
│  PanelContainer (垂直布局管理)                            │
│  PanelSeparator (可拖拽分隔条)                            │
└────────────────────┬────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────┐
│              L2 — 核心层 (Core)                           │
│  CanvasSyncManager (跨面板同步)                          │
│  IndicatorRenderer (指标渲染策略)                         │
│  useIndicatorCalculator (指标计算 Hook)                   │
└────────────────────┬────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────┐
│              L1 — 数据层 (Data)                           │
│  indicatorRegistry (17 个指标计算函数)                    │
│  useIndicatorStore (Zustand 状态)                        │
│  K 线数据 (TanStack Query)                               │
└─────────────────────────────────────────────────────────┘
```

---

### 2. File List

```
web/frontend/src/features/kline/
├── KLineChart.tsx                    # [修改] 升级：添加指标叠加渲染能力
├── KLineView.tsx                     # [修改] 升级：集成面板系统 + 子图
├── KLineToolbar.tsx                  # [修改] 添加指标配置按钮入口
├── PeriodSelector.tsx                # [保持不变]
├── useKLine.ts                       # [保持不变]
│
├── panels/                           # [新建] 面板系统目录
│   ├── PanelContainer.tsx            # [新建] 面板垂直布局容器
│   ├── SubPanel.tsx                  # [新建] 独立指标子图面板
│   ├── PanelSeparator.tsx            # [新建] 可拖拽分隔条
│   └── OHLCVBar.tsx                  # [新建] OHLCV 数据信息栏
│
├── core/                             # [新建] 核心管理目录
│   ├── CanvasSyncManager.ts          # [新建] 跨面板十字光标/时间轴同步
│   └── IndicatorRenderer.ts          # [新建] 指标渲染策略（overlay/sub 分发）
│
├── hooks/                            # [新建] 自定义 Hook 目录
│   └── useIndicatorCalculator.ts     # [新建] 指标计算 Hook（带缓存）
│
└── types/                            # [新建] 类型定义目录
    └── chart.ts                      # [新建] 面板/同步相关类型定义

web/frontend/src/features/indicators/
├── indicatorRegistry.ts              # [保持不变] 17 个指标计算函数
├── IndicatorConfig.tsx               # [保持不变] 指标选择/配置 UI
└── useIndicators.ts                  # [保持不变] 指标管理 Hook

web/frontend/src/stores/
└── useIndicatorStore.ts              # [修改] 扩展：添加子图面板状态管理

web/frontend/src/types/
├── indicator.ts                      # [修改] 扩展：添加 IndicatorRenderConfig 类型
└── kline.ts                          # [保持不变]
```

**总计**：新建 8 个文件，修改 4 个文件，保持不变 6 个文件。

---

### 3. Data Structures and Interfaces

```mermaid
classDiagram
    direction TB

    class KLineChart {
        -containerRef: Ref~HTMLDivElement~
        -chartRef: Ref~IChartApi~
        -candleSeriesRef: Ref~ISeriesApi~
        -volumeSeriesRef: Ref~ISeriesApi~
        -overlaySeriesMap: Map~string, ISeriesApi~
        -syncManager: CanvasSyncManager
        +initChart()
        +updateData(data: KLineDataPoint[])
        +renderOverlayIndicators(overlayIds, results)
        +cleanup()
    }

    class MainPanel {
        -containerRef: Ref~HTMLDivElement~
        -chartRef: Ref~IChartApi~
        -mainSeriesRef: Ref~ISeriesApi~
        -volumeSeriesRef: Ref~ISeriesApi~
        -overlaySeriesMap: Map~string, ISeriesApi~
        +data: KLineDataPoint[]
        +overlayIndicators: string[]
        +indicatorResults: Map~string, IndicatorCalcResult~
        +syncManager: CanvasSyncManager
        +renderOverlaySeries()
        +cleanupOverlaySeries(activeIds)
    }

    class SubPanel {
        -containerRef: Ref~HTMLDivElement~
        -chartRef: Ref~IChartApi~
        -seriesMap: Map~string, ISeriesApi~
        +indicatorId: string
        +indicatorResult: IndicatorCalcResult
        +data: KLineDataPoint[]
        +height: number
        +syncManager: CanvasSyncManager
        +createChart()
        +renderIndicatorData()
    }

    class PanelContainer {
        -panelRefs: Map~string, HTMLDivElement~
        +panels: PanelConfig[]
        +mainPanelHeight: number
        +subPanelHeights: Map~string, number~
        +renderMainPanel(): JSX
        +renderSubPanel(panel: PanelConfig): JSX
        +handleSeparatorDrag(panelId, delta)
    }

    class PanelSeparator {
        +panelId: string
        +onDrag: (delta: number) => void
        -isDragging: boolean
        -startY: number
        +handleMouseDown(e)
        +handleMouseMove(e)
        +handleMouseUp()
    }

    class CanvasSyncManager {
        -charts: Map~string, RegisteredChart~
        -isSyncing: boolean
        -syncSource: string|null
        +registerChart(id, chart, mainSeries)
        +unregisterChart(id)
        +destroy()
    }

    class IndicatorRenderer {
        +renderOverlay(chart, indicatorId, result, colors): ISeriesApi[]
        +renderSub(chart, indicatorId, result, colors): ISeriesApi[]
        +cleanupUnused(chart, activeIds, seriesMap)
        +getLineColor(indicatorId, lineIndex): string
    }

    class useIndicatorCalculator {
        +data: KLineDataPoint[]
        +activeIndicators: string[]
        +params: Record~string, number[]~
        +results: Map~string, IndicatorCalcResult~
        +calculateAll(): Map
    }

    class useIndicatorStore {
        +activeOverlay: string[]
        +activeIndependent: string[]
        +subPanelHeights: Map~string, number~
        +params: Record~string, number[]~
        +toggleIndicator(id, type)
        +updateParams(id, params)
        +setSubPanelHeight(id, height)
        +resetIndicators()
    }

    class IndicatorCalcResult {
        <<union>>
        SimpleIndicatorPoint[]
        MultiIndicatorSeries
    }

    class PanelConfig {
        +id: string
        +type: "main"|"sub"
        +indicatorId?: string
        +height: number
        +minHeight: number
    }

    class RegisteredChart {
        +id: string
        +chart: IChartApi
        +mainSeries: ISeriesApi
        +cleanup: () => void
    }

    PanelContainer --> MainPanel : renders
    PanelContainer --> SubPanel : renders
    PanelContainer --> PanelSeparator : between panels
    KLineChart --> CanvasSyncManager : uses
    MainPanel --> CanvasSyncManager : registers
    SubPanel --> CanvasSyncManager : registers
    MainPanel --> IndicatorRenderer : overlay rendering
    SubPanel --> IndicatorRenderer : sub rendering
    KLineView --> PanelContainer : contains
    KLineView --> useIndicatorCalculator : uses
    KLineView --> useIndicatorStore : reads state
    IndicatorRenderer --> indicatorRegistry : reads definitions
    CanvasSyncManager --> RegisteredChart : manages
    useIndicatorCalculator --> indicatorRegistry : calculates
```

---

### 4. Program Call Flow

#### 4.1 初始化流程

```mermaid
sequenceDiagram
    participant KV as KLineView
    participant PC as PanelContainer
    participant MP as MainPanel
    participant SP as SubPanel
    participant CSM as CanvasSyncManager
    participant IR as IndicatorRenderer
    participant Reg as indicatorRegistry
    participant Store as useIndicatorStore

    KV->>Store: 读取 activeOverlay, activeIndependent
    KV->>KV: useKLine() 获取 K 线数据
    KV->>KV: useIndicatorCalculator(data, activeIndicators)
    KV->>CSM: new CanvasSyncManager()
    KV->>PC: <PanelContainer panels={panels} />
    PC->>MP: <MainPanel data overlayIndicators indicatorResults syncManager />
    MP->>CSM: registerChart("main", chart, mainSeries)
    MP->>IR: renderOverlay(chart, "MA", result)
    IR->>Reg: get("MA") → 指标定义
    IR-->>MP: 创建 LineSeries 并设置数据

    PC->>SP: <SubPanel indicatorId="MACD" syncManager />
    SP->>CSM: registerChart("sub_MACD", chart, mainSeries)
    SP->>IR: renderSub(chart, "MACD", result)
    IR-->>SP: 创建 LineSeries/HistogramSeries

    Note over CSM: 现在管理 2 个 chart 实例
    Note over CSM: crosshair/timeScale 自动同步
```

#### 4.2 指标切换流程

```mermaid
sequenceDiagram
    participant User as 用户
    participant IC as IndicatorConfig
    participant Store as useIndicatorStore
    participant KV as KLineView
    participant UIC as useIndicatorCalculator
    participant MP as MainPanel
    participant SP as SubPanel
    participant IR as IndicatorRenderer

    User->>IC: 点击 "BOLL" 叠加指标
    IC->>Store: toggleIndicator("BOLL", "overlay")
    Store-->>KV: activeOverlay 变化触发重渲染
    KV->>UIC: 重新计算所有指标
    UIC->>UIC: indicatorRegistry.calculate("BOLL", data, params)
    UIC-->>KV: results Map 更新
    KV->>MP: overlayIndicators 更新（含 BOLL）
    MP->>IR: renderOverlay(chart, "BOLL", result)
    IR-->>MP: 创建 upper/middle/lower 三条 LineSeries

    User->>IC: 点击 "RSI" 独立指标
    IC->>Store: toggleIndicator("RSI", "independent")
    Store-->>KV: activeIndependent 变化
    KV->>KV: panels 数组新增 SubPanel(RSI)
    KV->>SP: 新增 <SubPanel indicatorId="RSI" />
    SP->>SP: createChart() + renderIndicatorData()
```

#### 4.3 十字光标同步流程

```mermaid
sequenceDiagram
    participant User as 用户鼠标
    participant MP as MainPanel (chart)
    participant CSM as CanvasSyncManager
    participant SP as SubPanel (chart)
    participant KV as KLineView
    participant OB as OHLCVBar

    User->>MP: mousemove → crosshairMove 事件
    MP->>CSM: onCrosshairMove(time, point, seriesData)
    CSM->>CSM: _isSyncing = true
    CSM->>SP: chart.setCrosshairPosition(0, time, series)
    CSM->>CSM: _isSyncing = false
    MP->>KV: onCrosshairMove callback
    KV->>KV: 从 data 中匹配 time 对应的 KLineDataPoint
    KV->>KV: 从 indicatorResults 中提取指标值
    KV->>OB: <OHLCVBar data={crosshairData} />
    OB-->>User: 显示 OHLCV + 指标值
```

---

### 5. Anything UNCLEAR

| 项目 | 不确定性 | 假设/决策 |
|------|---------|----------|
| **WebV1 指标数据格式差异** | WebV1 的 `IndicatorResult` 有 `data[].values` 多字段格式，当前项目是 `SimpleIndicatorPoint[]` 或 `MultiIndicatorSeries` | 需要在 `useIndicatorCalculator` 中做格式适配，将当前项目的返回值统一为 `{time, values: Record<string, number>}` 格式供渲染层使用 |
| **面板高度分配策略** | WebV1 使用内容驱动高度 + 分隔条拖拽，当前项目 KLineView 使用 flex 布局 | 采用固定默认高度（主图 flex:1，子图 120px）+ 分隔条拖拽调整 |
| **SAR 指标渲染方式** | SAR 是散点/折线叠加在 K 线上，需要特殊的视觉样式 | 使用 LineSeries + 特殊颜色渲染，与 MA 等均线区分 |
| **KLineDataPoint.time 格式** | 当前是 `string` (ISO/YYY-MM-DD)，LWC 需要 `Time` 类型 | 在 MainPanel 中统一转换为 LWC 所需的 `Time` 类型（Unix 秒时间戳） |
| **useIndicatorStore 与 useIndicators 的关系** | 项目中同时存在两个指标状态管理：`useIndicatorStore` (Zustand) 和 `useIndicators` (useState) | 统一使用 Zustand 的 `useIndicatorStore` 作为唯一状态源，`useIndicators` 仅保留 `calculateAll` 计算逻辑 |

---

## Part B: Task Decomposition

### 6. Required Packages

**无需新增依赖**。所有功能基于已有技术栈实现：

```
- lightweight-charts@^5.0.0: 图表渲染引擎（已有）
- react@^18.3.1: UI 框架（已有）
- zustand@^5.0.14: 状态管理（已有）
- @tanstack/react-query@^5.59.0: 数据获取（已有）
- @mui/material@^5.16.7: UI 组件库（已有）
```

### 7. Task List (Ordered by Dependency)

---

#### T01: 核心基础设施 — 类型定义 + 同步管理器 + 计算 Hook

**Task ID**: T01
**Task Name**: 核心基础设施 — 类型定义 + 同步管理器 + 指标计算 Hook
**Source Files**:
- `web/frontend/src/features/kline/types/chart.ts` [新建]
- `web/frontend/src/features/kline/core/CanvasSyncManager.ts` [新建]
- `web/frontend/src/features/kline/hooks/useIndicatorCalculator.ts` [新建]
- `web/frontend/src/types/indicator.ts` [修改]
- `web/frontend/src/stores/useIndicatorStore.ts` [修改]

**Dependencies**: 无
**Priority**: P0

**详细说明**：

1. **`types/chart.ts`** — 定义面板系统所需的所有类型：
   - `PanelConfig`: 面板配置（id, type, indicatorId, height, minHeight）
   - `RegisteredChart`: CanvasSyncManager 管理的已注册图表
   - `IChartSyncManager`: 同步管理器接口
   - `IndicatorRenderConfig`: 指标渲染配置（颜色、线型、线宽）
   - `SubPanelData`: 子图面板数据格式

2. **`CanvasSyncManager.ts`** — 参考 WebV1 实现：
   - `registerChart(id, chart, mainSeries)`: 注册图表并订阅事件
   - `unregisterChart(id)`: 注销图表并清理事件
   - `destroy()`: 销毁所有注册
   - 内部使用 `_isSyncing` flag 防止事件循环
   - crosshair 同步：`chart.setCrosshairPosition(0, time, series)`
   - timeScale 同步：`chart.timeScale().setVisibleRange(range)`

3. **`useIndicatorCalculator.ts`** — 指标计算 Hook：
   - 输入：`data: KLineDataPoint[]`, `activeOverlay: string[]`, `activeIndependent: string[]`, `params`
   - 输出：`Map<string, IndicatorCalcResult>`
   - 使用 `useMemo` 缓存计算结果
   - 调用 `indicatorRegistry.calculate()` 计算各指标
   - 格式适配：将 `SimpleIndicatorPoint[]` 和 `MultiIndicatorSeries` 统一转换为 `{time, values: Record<string, number>}[]` 格式

4. **`indicator.ts` [修改]** — 添加渲染辅助类型：
   - `NormalizedIndicatorData`: 统一的指标数据格式 `{time: Time, values: Record<string, number>}`
   - `IndicatorRenderConfig`: 渲染配置

5. **`useIndicatorStore.ts` [修改]** — 扩展状态：
   - 添加 `subPanelHeights: Record<string, number>` 状态
   - 添加 `setSubPanelHeight(id, height)` action

---

#### T02: 面板系统 — 布局容器 + 子图面板 + 分隔条

**Task ID**: T02
**Task Name**: 面板系统 — PanelContainer + SubPanel + PanelSeparator + OHLCVBar
**Source Files**:
- `web/frontend/src/features/kline/panels/PanelContainer.tsx` [新建]
- `web/frontend/src/features/kline/panels/SubPanel.tsx` [新建]
- `web/frontend/src/features/kline/panels/PanelSeparator.tsx` [新建]
- `web/frontend/src/features/kline/panels/OHLCVBar.tsx` [新建]

**Dependencies**: T01
**Priority**: P0

**详细说明**：

1. **`PanelContainer.tsx`** — 面板垂直布局容器：
   - 接收 `panels: PanelConfig[]` 配置数组
   - 渲染 MainPanel + N 个 SubPanel
   - SubPanel 之间插入 PanelSeparator
   - 支持分隔条拖拽调整高度
   - 使用 flex 布局，MainPanel 占据剩余空间

2. **`SubPanel.tsx`** — 独立指标子图面板：
   - 创建独立的 `IChartApi` 实例
   - 注册到 CanvasSyncManager 实现同步
   - 根据指标类型渲染不同 series：
     - MACD: LineSeries (DIF/DEA) + HistogramSeries (柱状图，红涨绿跌)
     - RSI/KDJ/CCI/WR/BIAS: LineSeries
     - DMI: LineSeries (+DI/-DI/ADX)
     - ATR/OBV: LineSeries
   - Header 显示指标名称 + 当前十字光标处的指标值
   - 支持高度 prop（默认 120px）

3. **`PanelSeparator.tsx`** — 可拖拽分隔条：
   - 鼠标拖拽调整相邻面板高度
   - 限制最小/最大高度
   - 拖拽时改变鼠标样式
   - 双击恢复默认高度

4. **`OHLCVBar.tsx`** — OHLCV 数据信息栏：
   - 显示当前光标位置或最新一根 K 线的 OHLCV 数据
   - 显示已激活的叠加指标值（MA5/MA10 等）
   - 红涨绿跌颜色标记

---

#### T03: 指标叠加渲染 — IndicatorRenderer + MainPanel 升级

**Task ID**: T03
**Task Name**: 指标叠加渲染 — IndicatorRenderer + MainPanel/KLineChart 升级
**Source Files**:
- `web/frontend/src/features/kline/core/IndicatorRenderer.ts` [新建]
- `web/frontend/src/features/kline/KLineChart.tsx` [修改]

**Dependencies**: T01
**Priority**: P0

**详细说明**：

1. **`IndicatorRenderer.ts`** — 指标渲染策略类：
   - `renderOverlay(chart, indicatorId, result, existingSeriesMap)`:
     - 根据指标定义创建/更新 LineSeries
     - MA: 动态创建 N 条线（MA5/MA10/MA20/MA60），每条不同颜色
     - EMA: 同 MA，支持多周期
     - BOLL: 三条线（upper/middle/lower），middle 实线，upper/lower 虚线
     - SAR: 单条折线，特殊颜色
     - VWAP: 单条线
     - 返回更新后的 series Map
   - `cleanupUnused(chart, activeSeriesIds, seriesMap)`: 清理不再需要的 series
   - 颜色方案：
     - MA: `['#F59E0B', '#3B82F6', '#8B5CF6', '#EC4899', '#10B981']`
     - BOLL: upper `'#3B82F6'`, middle `'#F59E0B'`, lower `'#3B82F6'`
     - SAR: `'#F97316'`

2. **`KLineChart.tsx` [修改]** — 升级 K 线图组件：
   - 新增 props: `overlayIndicators: string[]`, `indicatorResults: Map`, `syncManager`
   - 使用 `useRef<Map<string, ISeriesApi>>` 管理叠加指标 series
   - 新增 `useEffect` 监听 overlay 变化，调用 IndicatorRenderer 渲染
   - 将 chart 实例通过 ref 暴露给父组件
   - 注册到 CanvasSyncManager
   - 保持现有的 K 线 + Volume 渲染逻辑不变

---

#### T04: 容器层集成 — KLineView 升级 + 指标配置集成

**Task ID**: T04
**Task Name**: 容器层集成 — KLineView 升级 + IndicatorConfig 集成
**Source Files**:
- `web/frontend/src/features/kline/KLineView.tsx` [修改]
- `web/frontend/src/features/kline/KLineToolbar.tsx` [修改]

**Dependencies**: T01, T02, T03
**Priority**: P0

**详细说明**：

1. **`KLineView.tsx` [修改]** — 主容器升级：
   - 集成 PanelContainer 替代原有的简单 Box 布局
   - 使用 `useIndicatorStore` 读取 activeOverlay/activeIndependent
   - 使用 `useIndicatorCalculator` 计算指标数据
   - 根据 activeIndependent 动态生成 SubPanel 配置
   - 创建和管理 CanvasSyncManager 实例
   - 移除原有的 "MACD / RSI / KDJ 子图表" 占位符
   - 添加 OHLCVBar 组件
   - 集成 IndicatorConfig（侧边栏或弹出面板形式）
   - 指标配置变更回调：更新 store → 触发重算 → 重渲染

2. **`KLineToolbar.tsx` [修改]** — 添加指标配置入口：
   - 添加指标配置按钮（点击展开 IndicatorConfig）
   - 显示当前活跃指标的标签

---

#### T05: 样式优化 + 集成测试 + 性能验证

**Task ID**: T05
**Task Name**: 样式优化 + 集成测试 + 性能验证
**Source Files**:
- `web/frontend/src/features/kline/panels/SubPanel.tsx` [修改]
- `web/frontend/src/features/kline/panels/PanelContainer.tsx` [修改]
- `web/frontend/src/features/kline/panels/OHLCVBar.tsx` [修改]
- `web/frontend/src/features/kline/KLineView.tsx` [修改]

**Dependencies**: T04
**Priority**: P1

**详细说明**：

1. **样式优化**：
   - SubPanel header 样式：毛玻璃效果、指标值显示
   - PanelSeparator 拖拽时的视觉反馈
   - OHLCVBar 布局优化：指标值颜色与线条颜色对应
   - 响应式：窄屏下自适应布局
   - 深色主题一致性

2. **集成测试**：
   - 叠加指标切换：MA/EMA/BOLL/SAR/VWAP 各自独立测试
   - 独立指标切换：MACD/RSI/KDJ 各自创建/销毁子图
   - 多指标同时显示：MA + BOLL + MACD + RSI
   - 参数调整：修改 MA 周期后指标线更新
   - 时间周期切换：日K/周K 切换后指标重新计算
   - 面板高度拖拽：调整子图高度后 chart 自动 resize

3. **性能验证**：
   - 500 条 K 线 + 5 个指标：渲染 < 100ms
   - 指标切换响应：< 50ms
   - 十字光标同步：无明显延迟
   - 内存占用：chart 实例正确销毁，无泄漏

---

### 8. Shared Knowledge

```
- 项目使用 Vite + React 18 + TypeScript + MUI + Zustand + TanStack Query
- TradingView Lightweight Charts v5 API: createChart() + chart.addSeries(SeriesType, options)
- LWC v5 Series 类型: CandlestickSeries, LineSeries, HistogramSeries, AreaSeries
- LWC v5 同步 API: chart.subscribeCrosshairMove(), chart.setCrosshairPosition()
- 指标分类: overlay (叠加在K线上: MA/EMA/BOLL/SAR/VWAP) vs independent (独立子图: MACD/RSI/KDJ/ATR/OBV/WR/CCI/DMI/BIAS/TRIX/DMA/ROC)
- Zustand store: useIndicatorStore 管理指标选择状态和参数
- indicatorRegistry: 全局单例，17 个指标的计算函数，auto-init on module load
- KLineDataPoint.time 格式: string (ISO date / YYYY-MM-DD)，渲染时需转换为 LWC Time (Unix seconds)
- 颜色约定: 涨 (close > open) = 红色 #f85149, 跌 = 绿色 #3fb950（A 股习惯）
- 所有日期存储为 ISO 8601 字符串
- CanvasSyncManager 使用 _isSyncing flag 防止事件循环
```

### 9. Task Dependency Graph

```mermaid
graph TD
    T01[T01: 核心基础设施<br/>类型定义 + CanvasSyncManager + useIndicatorCalculator]
    T02[T02: 面板系统<br/>PanelContainer + SubPanel + PanelSeparator + OHLCVBar]
    T03[T03: 指标叠加渲染<br/>IndicatorRenderer + KLineChart 升级]
    T04[T04: 容器层集成<br/>KLineView 升级 + 指标配置集成]
    T05[T05: 样式优化 + 集成测试 + 性能验证]

    T01 --> T02
    T01 --> T03
    T02 --> T04
    T03 --> T04
    T04 --> T05
```

**并行策略**：T02 和 T03 可以并行开发（都仅依赖 T01）。

---

## 附录 A: v1.1 增量变更日志（2026-06-11）

### A.1 Bug 修复

| Bug | 文件 | 修复 |
|-----|------|------|
| 1 | `useIndicatorCalculation.ts` (旧的) | 移除，重写为 `useIndicatorCalculator.ts` |
| 2 | `ChartTypeRegistry` 为空导致运行时错误 | 创建 `adapters/index.ts` barrel 触发 7 个 Adapter 自注册，KLineChart 引入 |
| 3 | `HeikinAshiAdapter` 与 `useHeikinAshi` 重复 | 删除 `useHeikinAshi.ts`，逻辑迁入 `HeikinAshiAdapter.transform()` |
| 4 | K 线数据 0 条时 ErrorBoundary 触发 | KLineService 已 unwrap error 返回 `[]`，前端用 `Array.isArray()` 守卫 |
| 5 | API 端口 5000 → 5023 | vite.config.ts proxy 已修复 |

### A.2 新增功能

- **K 线图折叠**：`<KLineToolbar>` 新增 fullscreen/collapse 切换
- **笔记时间排序 + K 线叠加**：`noteService.getNotes()` 按 `updated_at desc` 排序；`KLineView` 拉取 `show_on_chart=true` 笔记 → 紫色 marker 叠加
- **7 种图表类型 Adapter 模式**：`ChartTypeAdapter<T>` 泛型 + `ChartTypeRegistry` 单例
- **3 套内置指标预设**（经典/短线/中长线）：`INDICATOR_PARAM_PRESETS.ts`
- **IndicatorPopover**：动态参数编辑（200ms 防抖即时预览）
- **3 个市场配置**（A股/港股/美股）：`MarketRegistry.resolve(code)` 前缀匹配
- **回测信号叠加**：`StrategyLegend` 浮动图例
- **画线工具 Phase 1**：水平线 + 趋势线（SVG overlay）

### A.3 架构变更

- 旧 `KLineChart` 硬编码 `chartType` if-else 分支 → `ChartTypeRegistry.get()` 驱动
- 旧 `useHeikinAshi` hook → `HeikinAshiAdapter` 策略类
- 旧成交量独立 `SubChart` → 成交量 `HistogramSeries` 内嵌主图 `priceScale('volume')`
- 旧单图无联动 → `CanvasSyncManager` 跨主图+副图全局十字光标联动
- 旧无拖拽 → `PanelContainer` + `PanelSeparator` 可拖拽面板布局

### A.4 关键文件清单（v1.1 新增 28 文件 + 修改 13 文件 + 删除 1 文件）

```
adapters/  ChartTypeAdapter + Registry + 7 Adapters + CompatibilityMatrix
markets/   MarketConfig + Registry + AShare/HKStock/USStock
timeshare/ TimeShareDataProvider (5min K线 + 午休处理)
panels/    PanelContainer + PanelSeparator
core/      CanvasSyncManager + IndicatorRenderer
indicators/  INDICATOR_PARAM_PRESETS + IndicatorPresetManager + IndicatorPopover
types/     drawing.ts + IndicatorRenderConfig + 7 ChartTypeVariant
```
