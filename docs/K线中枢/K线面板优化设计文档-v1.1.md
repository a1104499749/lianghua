# lianghua K 线面板优化设计文档

> **基于 Lightweight Charts v5 的"K 线中枢定位"专业化 K 线面板设计**
>
> - **版本**：v1.1
> - **日期**：2026-06-17
> - **范围**：前端 K 线面板重构 + 后端缠论中枢引擎（新建）
> - **依赖**：Lightweight Charts v5.2+（需 `hitTest` API）、React 18、FastAPI、Prisma
> - **核心特色**：K 线中枢定位（缠论走势级别递归体系）
> - **修订说明**：修复 v1.0 中的架构规范性问题（遵循 v2 DDD + v3 前端规范）

---

## 目录

- [0. 文档约定](#0-文档约定)
- [1. 背景与目标](#1-背景与目标)
- [2. 调研结论与业界对标](#2-调研结论与业界对标)
- [3. 整体架构设计](#3-整体架构设计)
- [4. 模块 A：十字光标与基础视觉](#4-模块-a十字光标与基础视觉)
- [5. 模块 B：K 线中枢定位（核心）](#5-模块-bk-线中枢定位核心)
- [6. 模块 C：领域叠加交互](#6-模块-c领域叠加交互)
- [7. 模块 D：周期与导航](#7-模块-d周期与导航)
- [8. 模块 E：架构重构](#8-模块-e架构重构)
- [9. P0 Bug 修复清单（10 项）](#9-p0-bug-修复清单10-项)
- [10. 实施路线图](#10-实施路线图)
- [11. 风险与注意事项](#11-风险与注意事项)
- [12. 附录](#12-附录)

---

## 0. 文档约定

### 0.1 关键决策（已与用户确认）

| 编号 | 决策项 | 选择 | 说明 |
|---|---|---|---|
| Q1 | 中枢数据来源 | **后端新建缠论引擎** | 参考 chan.py 的 CZS 类，本文档含完整后端 API 设计 |
| Q2 | 中枢级别体系 | **走势级别（严格递归）** | 成交→笔→线段→走势→中枢 递归，精确但复杂 |
| Q3 | 中枢绘制方式 | **双层矩形** | (ZD,ZG) 实色 + (DD,GG) 半透明外框 |
| Q4 | 多级别显示策略 | **本级别 + 次级别嵌套** | 主层显示当前级别，次级别作为子中枢嵌套 |
| Q5 | 十字光标磁吸 | **默认 Magnet** | 吸附 K 线 OHLC，画线时可切 Normal |
| Q6 | OHLC 显示位置 | **固定栏 + 浮动 tooltip 双模式** | 固定栏为主，按住 Shift 显示浮动详情 |
| Q7 | 主题与涨跌色 | **暗色 + A 股红涨绿跌（可切换）** | 提供明/暗/中性三档 + 涨跌色切换 |
| Q8 | 新闻面板 | **K 线标记 + 点击弹出详情浮窗** | 本期不建独立新闻面板 |
| Q9 | 多股票叠加最大数 | **5 只** | 业界共识颜色区分上限 |
| Q10 | 多股票叠加模式 | **百分比归一化（默认）** | 基准日 = 可见范围第一根 K 线 |
| Q11 | 叠加股 chip 交互 | **点击切换为 主图** | 当前主图股自动加入叠加 |
| Q12 | 日 K → 分时跳转 | **双击 K 线 → 分时面板** | 分时数据未接入，**用 1 分钟数据填充分时面板** |
| Q13 | 多周期同列 | **本期不做，预留接口** | 架构层预留 MultiChartContainer 抽象 |
| Q14 | 文档范围 | **前端 + 后端中枢 API 设计** | 含缠论引擎接口 |
| Q15 | 文档输出位置 | `docs\K线中枢` + 沙盒外可下载 |
| Q16 | P0 Bug 修复 | **全部修复（列方案，不实操）** | 见第 9 章 |

### 0.2 术语表

| 术语 | 说明 |
|---|---|
| **LWC** | Lightweight Charts（TradingView 开源图表库） |
| **Primitive** | LWC v5 的自定义图元插件接口（`ISeriesPrimitive`） |
| **Pane** | LWC v5 的图表面板（单 chart 多 pane 架构） |
| **CZS** | chan.py 框架的中枢类（Central Zone of Zhongshu） |
| **ZD/ZG** | 中枢区间低点/高点（zone low/high） |
| **DD/GG** | 波动区间低点/高点（3 段走势的最低/最高价） |
| **Bi（笔）** | 缠论最小单位，由顶底分型连接形成 |
| **Duan（线段）** | 至少 3 笔组成 |
| **ZouShi（走势）** | 至少 2 个同级别中枢 |
| **走势级别** | 严格递归：1F → 5F → 30F → 日线 → 周线 → 月线 |
| **Marker** | LWC v5 的 K 线标记（箭头/圆点/方块），v5 用 `createSeriesMarkers` |
| **信息地雷** | 同花顺概念：K 线下方新闻/事件图标，悬停显示标题，点击展开 |

### 0.3 架构规范依据

本设计严格遵循以下规范文档：

| 规范文档 | 适用范围 | 关键约束 |
|---|---|---|
| `.trae/rules/00-project-overview.md` | 整体架构 | 5 条硬约束、DDD 分层、禁止事项 |
| `.trae/rules/01-backend-python.md` | 后端设计 | FastAPI Depends + Protocol、Pydantic v2、异步路由 |
| `.trae/rules/02-frontend-react.md` | 前端设计 | V3 SmartWorkspace、Container/Engine 分层、Tailwind token |
| `.trae/rules/03-api-design.md` | API 设计 | `/api/v1/` 前缀、统一响应格式、错误码同步 |

---

## 1. 背景与目标

### 1.1 现状痛点

基于对 `lianghua/frontend/src/domains/market-data/` 的彻底分析，当前 K 线面板存在以下问题：

#### 1.1.1 功能性 Bug（P0，共 10 项）

> **注意**：以下 Bug 基于 v1.0 代码分析，实际 v3 代码中可能已修复或表现不同。

| # | Bug | 影响 | 状态 |
|---|---|---|---|
| B1 | `useStockStore` 已迁移到 `domains/market-data/store/useKLineDataStore.ts`，需验证 `currentKlineType` 状态管理 | 事件系统、FactorSummaryPanel 可能按日线查询 | 待验证 |
| B2 | 笔记创建时 `time_key` 绑定逻辑需在 `domains/market-data/components/` 中检查 | K 线笔记叠加功能可能不可用 | 待验证 |
| B3 | `onLocateKLine` 回调需在 `KLineChartContainer.tsx` 中实现 | 事件追溯"定位 K 线"按钮可能无效 | 待验证 |
| B4 | `OverlayStockState.mode` 需在 `useKLineDataStore` 中检查 | 归一化/涨跌幅模式可能死代码 | 待验证 |
| B5 | WebSocket 推送的实时信号需追加到 markers | 实时信号不在 K 线显示 | 待修复 |
| B6 | LWC v5 `series.setMarkers()` 已废弃，应改用 `createSeriesMarkers` | 未来 v6 升级会 break | 待修复 |
| B7 | `key={independentResults...}` 强刷 chart | 增删指标时 chart 完全重建，丢失缩放/平移状态 | 待修复 |
| B8 | IndicatorPopover 颜色/线型选择器"informational only" | 用户改色后无变化，体验差 | 待修复 |
| B9 | HK/US 看到的也是 A 股红涨绿跌 | 与当地习惯相反 | 待修复 |
| B10 | 5 处死代码需清理 | 维护负担 | 待清理 |

#### 1.1.2 体验缺陷（P1，共 12 项）

| # | 问题 | 影响 |
|---|---|---|
| U1 | Crosshair 非磁吸，hover 在 K 线间隙时浮窗闪烁/消失 | 体验不流畅 |
| U2 | 无 `chart.subscribeClick`，所有 markers 不可点击 | 交易/事件/笔记 marker 无法查看详情 |
| U3 | 叠加股 chip 点击仅删除，无"切换为 主图"选项 | 多股对比时操作繁琐 |
| U4 | 周期切换无"日 K → 分时"快捷入口 | 至少两步操作 |
| U5 | OHLCVBar 与 CrosshairTooltip 信息冗余 | 视觉重复 |
| U6 | 叠加股无最大数量限制 + 无 loading 态 | 性能风险 |
| U7 | HK/US 颜色未按市场反色 | 国际化体验差 |
| U8 | `tradingHours` 仅 A 股硬编码 | HK/US 分时图午休过滤不准 |
| U9 | `pricePrecision` 未传入 `priceFormat` | HK 股价 0.001 元显示不出 |
| U10 | `priceLimitPercent` 未用于绘制涨停板线 | A 股涨停视觉提示缺失 |
| U11 | CrosshairLabels 多 indicator 简单垂直堆叠 | 5+ 条线时遮挡 K 线 |
| U12 | 切换图表类型时主 series 重建 | crosshair 状态丢失 |

#### 1.1.3 架构问题

- `KLineChartEngine.tsx` 作为纯渲染引擎设计良好，但缺少中枢 Primitive 集成接口
- 各领域 markers 需统一通过 `shared/hooks/useKLineMarkers.ts` 管理
- 颜色应使用 Tailwind CSS Variables（已在 `theme.css` 定义）
- `useKLineDataStore` 状态分层清晰，但需新增 `chanlun` 状态分支

### 1.2 设计目标

> **画面优美 · 可交互 · 灵活叠加 · 用户可回测**

| 目标 | 具体含义 | 验收标准 |
|---|---|---|
| **画面优美** | 专业终端级视觉，暗色主题 + 柔和涨跌色 + 智能避让的十字光标浮签 | 对标 TradingView Pro / 富途牛牛视觉水准 |
| **可交互** | 双击/右键/hover/键盘快捷键全覆盖，所有 marker 可点击下钻 | 交易/事件/笔记/新闻/中枢 5 类 marker 全部可点击 |
| **灵活叠加** | 6 大领域（交易/事件/新闻/笔记/策略/多股）统一叠加层，可独立开关 | 叠加层互不干扰，单层刷新不影响其他 |
| **用户可回测** | 策略回测结果（信号 + 净值 + 持仓）可视化叠加，支持点击查看交易详情 | 回测净值独立 pane，不压缩价格可视范围 |
| **核心特色：K 线中枢定位** | 缠论走势级别递归中枢，双层矩形 + 本/次级别嵌套 + 实时增量更新 | 中枢可点击查看详情（级别/区间/段数/进出笔/子中枢） |

### 1.3 范围与排除

**包含**：
- 前端 K 线面板增强（模块 A–E，基于现有 V3 架构）
- 后端缠论中枢引擎新建（作为第 8 个领域 `domains/chanlun/`）
- 10 个 P0 Bug 修复方案

**排除**（本期不做，但预留接口）：
- 多周期同列（Q13=B，预留 MultiChartContainer 抽象）
- 独立新闻面板（Q8=B，用详情浮窗替代）
- 实盘交易下单（保持现有范围）
- 移动端适配（保持桌面优先）

---

## 2. 调研结论与业界对标

### 2.1 主流产品功能对比表

| 维度 | TradingView (Web Pro) | 富途牛牛 / moomoo | 同花顺 / 通达信 | 雪球 | Bloomberg | **本系统目标** |
|---|---|---|---|---|---|---|
| 十字光标 | Magnet + Normal 双模式（Strong/Weak 磁吸） | 十字线摘要（顶部固定栏） | ←/→ 启动 + 可拖动对话框 | 基础 + 画线 | 多面板联动 | **Magnet 默认 + 顶部固定栏 + 浮动 tooltip 双模式** |
| OHLC 显示 | 左上状态行 + 按住左键浮动 tooltip | 顶部固定栏 | 左上标题区 + 可拖动对话框 | 浮动浮窗 | 终端固定栏 | **顶部固定栏（主）+ 按 Shift 浮动 tooltip（辅）** |
| 指标数值跟随 | 状态行同步 | 副图跟随 | 主/副图全指标同步 | 跟随 | 全面板联动 | **固定栏多指标同步 + CrosshairLabels 智能避让** |
| 多股票叠加 | 多品种 + 颜色区分 + 百分比归一化 | 品种叠加 + 多股同列 | 叠加后默认百分比坐标 | 支持对比 | 多品种同列 | **5 只上限 + 百分比归一化 + chip 切换主图** |
| 周期切换 | 数字键 + Enter / 字母键 / Alt+数字 | 顶部周期栏 / 右键 | F8 顺向 / Shift+F8 逆向 | 顶部按钮 | 多周期同列 | **按钮 + 双击日 K 跳分时 + 右键降级** |
| 交易记录叠加 | Pine Script 三角箭头 + 背景色块 | 买卖打点 | 五彩 K 线 + 交易系统提示 | 无 | 订单流 | **箭头 + 持仓色块 + 点击下钻** |
| 新闻/事件标记 | 事件标记 | 新闻/公告关联 | **信息地雷**（图标 + 悬停 + 双击展开） | 笔记/讨论关联 | 强新闻流 | **信息地雷模式 + 聚类 + 详情浮窗** |
| 筹码分布 | 第三方指标 | 内置 | F7 调出 | 无 | 无 | **后续迭代** |
| 复权 | 设置切换 | 前/后/不 | Ctrl+Q 前 / Ctrl+B 后 | - | - | **后续迭代** |
| 缠论/中枢 | Pine 社区指标 | 第三方 | 大量公式 | 社区文章 | 无 | **★ 后端递归引擎 + 双层矩形 Primitive** |

### 2.2 缠论中枢可视化方案选型

#### 2.2.1 走势级别递归体系（Q2=B 选定）

缠论存在两套并行的级别体系：
1. **走势级别（严格递归）** ← **本系统选定**
   - 递归链：成交 → 笔（Bi）→ 线段（Duan）→ 1F 走势 → 5F 走势 → 30F 走势 → 日线走势 → 周线走势 → 月线走势
   - 中枢级别 = 形成该中枢的走势级别
   - 精确，适合区间套分析，但计算复杂
2. K 线图级别（简略）
   - 直接按 K 线周期（1F/5F/30F/日线/周线）标注
   - 直观但不严格

**递归关系**：
```
日线走势 → 次级别 30F 走势 → 次次级别 5F 走势 → 1F 走势
（日线次级别也可取 60F，则次次级别为 15F）
```

**中枢定义**：至少 3 段次级别走势类型的重叠区域。
- 中枢区间 (ZD, ZG) = 3 段重叠区上下沿
- 波动区间 (DD, GG) = 3 段走势的全部价格范围

#### 2.2.2 双层矩形绘制（Q3=B 选定）

```
        ┌───────── GG (波动高点)
        │ ┌───────┐
        │ │       │
        │ │  ZG   │ ← 中枢区间高点（实色填充）
        │ │ ═════ │
        │ │       │
        │ │  ZD   │ ← 中枢区间低点（实色填充）
        │ │ ───── │
        │ │       │
        │ └───────┘
        └───────── DD (波动低点)
            ↑           ↑
          begin        end
```

- **外层（DD,GG）**：半透明矩形 `rgba(33,150,243,0.08)`，仅边框 `rgba(33,150,243,0.3)` 虚线
- **内层（ZD,ZG）**：实色矩形 `rgba(33,150,243,0.15)` + 实线边框 `#2196f3`
- **级别标签**：Anchored Text 显示在矩形左上角（如 "5F中枢"）

#### 2.2.3 级别颜色区分

| 级别 | 内层填充 | 边框 | 说明 |
|---|---|---|---|
| 1F | `rgba(100,181,246,0.10)` | `rgba(100,181,246,0.4)` | 最浅，低饱和 |
| 5F | `rgba(33,150,243,0.15)` | `#2196f3` | 中等蓝 |
| 30F | `rgba(156,39,176,0.18)` | `#9c27b0` | 深紫 |
| 日线 | `rgba(255,152,0,0.20)` | `#ff9800` | 橙（本级别突出） |
| 周线 | `rgba(255,193,7,0.25)` | `#ffc107` + 粗框 2px | 金色加粗 |
| 月线 | `rgba(244,67,54,0.30)` | `#f44336` + 粗框 3px | 红色最强 |

#### 2.2.4 本级别 + 次级别嵌套（Q4=B 选定）

- **本级别中枢**：实色矩形 + 完整边框 + 级别标签
- **次级别中枢**（通过 `sub_zs_lst`）：半透明小矩形，嵌套在本级别矩形内部
- 用户可在 UI 切换"显示次级别"开关
- 嵌套层级过深（>2 层）时折叠显示，点击展开

#### 2.2.5 中枢生命周期可视化

| 状态 | 可视化 | 说明 |
|---|---|---|
| **normal（形成）** | 标准双层矩形 | 3 段重叠形成 |
| **extended（延伸）** | 矩形沿时间轴延长，颜色不变 | 3 段后继续有段进入未突破 ZG/ZD |
| **expanded（扩展）** | 更粗边框 + 颜色加深一级 | 中枢级别升高，新中枢包含旧中枢 |
| **upgraded（升级）** | 颜色切换到上一级配色 + 边框加粗 | 9 段延伸即升级 |

### 2.3 LWC v5 技术路径映射

| 需求 | LWC v5 技术方案 | 备注 |
|---|---|---|
| 主图 K 线 | `addSeries(CandlestickSeries)` | 现有（`KLineChartEngine.tsx`） |
| 成交量副图 | `addSeries(HistogramSeries, {}, paneIndex=1)` | 现有 |
| 十字光标磁吸 | `crosshair.mode: Magnet` | 修改（`KLineChartEngine.tsx`） |
| 顶部 OHLC 固定栏 | 自建 React 组件 + `subscribeCrosshairMove` | 新增（`KLineChartArea.tsx`） |
| 浮动 tooltip | 自建 HTML div 跟随 `param.point` | 按 Shift 触发 |
| 多 chart/pane 同步 | `setCrosshairPosition` + `subscribeVisibleLogicalRangeChange` | 多周期同列预留 |
| **中枢矩形** | **Series Primitive**（参考 plugin-examples 的 Rectangle Drawing Tool） | 用 Zhongshu.begin/end/low/high 驱动 |
| 中枢色带/波动区间 | Series Primitive（Bands / Shaded Background）画 (DD,GG) | 双层矩形外层 |
| 中枢级别标签 | Anchored Text Primitive | 左上角 |
| 买卖点箭头 | `createSeriesMarkers(series, [...])` | **必须迁移**（B6） |
| 持仓色块 | Series Primitive（Session Highlighting）画 begin→end 背景色 | 交易/策略叠加 |
| 新闻/笔记标记 | `createSeriesMarkers`（小图标）+ Primitive 自定义图标 + hitTest 点击 | 需 v5.2 |
| 净值曲线 | 独立 pane `addSeries(LineSeries, {}, paneIndex=N)` | 策略回测 |
| 多股票叠加归一化 | 百分比数据 `addSeries(LineSeries)` | 修复 B4 |
| 涨跌停线 | `mainSeries.createPriceLine()` | A 股本土化 |
| 点击图元详情 | v5.2 `hitTest` API | 中枢/marker 点击 |

---

## 3. 整体架构设计

### 3.1 模块分层（遵循 v2 DDD + v3 前端）

```
┌─────────────────────────────────────────────────────────────┐
│  前端 V3 SmartWorkspace 架构                                │
├─────────────────────────────────────────────────────────────┤
│  Presentation Layer (domains/market-data/components/)         │
│  ├── KLineChartContainer.tsx  (唯一 store bridge)         │
│  ├── KLineChartArea.tsx     (Toolbar + Chart + Legend)    │
│  └── ChanlunControlPanel.tsx (中枢显示控制)               │
├─────────────────────────────────────────────────────────────┤
│  Engine Layer (domains/market-data/engine/)                  │
│  └── KLineChartEngine.tsx    (纯渲染，不知道 store)       │
│       └── 支持 attachPrimitive/detachPrimitive              │
├─────────────────────────────────────────────────────────────┤
│  State Layer (domains/market-data/store/)                    │
│  ├── useKLineDataStore.ts    (新增 chanlun 状态)          │
│  └── useKLineLayoutStore.ts  (K 线 UI 状态)              │
├─────────────────────────────────────────────────────────────┤
│  API Layer (infrastructure/api/generated/)                   │
│  └── orval 自动生成 hooks                                   │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│  后端 v2 DDD 架构                                           │
├─────────────────────────────────────────────────────────────┤
│  Presentation Layer (presentation/api/v1/)                    │
│  └── chanlun.py             (FastAPI router，第 8 个领域) │
├─────────────────────────────────────────────────────────────┤
│  Application Layer (applications/chanlun/)                   │
│  └── services.py             (跨领域编排，如需)             │
├─────────────────────────────────────────────────────────────┤
│  Domain Layer (domains/chanlun/)                              │
│  ├── entities.py              (Zhongshu, Bi, Duan, ZouShi)│
│  ├── services.py              (ZhongshuEngine, BiEngine)    │
│  └── repositories.py          (Protocol 定义)                │
├─────────────────────────────────────────────────────────────┤
│  Infrastructure Layer (infrastructure/chanlun/)               │
│  └── repositories.py          (SqliteChanlunRepository)     │
└─────────────────────────────────────────────────────────────┘
```

### 3.2 后端架构设计（遵循 v2 DDD，修复 v1.0 问题 1/2/3）

#### 3.2.1 领域模型（第 8 个领域）

```
backend/domains/
├── chanlun/                    # 新建：缠论领域（第 8 个）
│   ├── entities.py               # 纯数据结构（无依赖）
│   │   ├── Bi
│   │   ├── Duan
│   │   ├── ZouShi
│   │   └── Zhongshu
│   ├── services.py              # 领域服务（纯计算）
│   │   ├── BiEngine
│   │   ├── DuanEngine
│   │   ├── ZouShiEngine
│   │   └── ZhongshuEngine
│   ├── repositories.py          # Protocol 定义（依赖反转）
│   │   └── ChanlunRepository(Protocol)
│   └── models.py               # Pydantic v2 数据模型
│       ├── BiModel
│       ├── ZhongshuModel
│       └── ChanlunResultModel
├── market_data/                # 现有：K 线数据领域
├── factor/                     # 现有：因子领域
└── ... (其他 6 个领域)

backend/infrastructure/chanlun/
└── repositories.py             # Protocol 具体实现
    └── SqliteChanlunRepository

backend/applications/chanlun/
└── services.py                 # 应用服务（如需跨领域编排）

backend/presentation/api/v1/
└── chanlun.py                 # FastAPI router（第 8 个）
```

#### 3.2.2 依赖注入（FastAPI Depends + Protocol，修复 v1.0 问题 2）

**Protocol 定义**（领域层，依赖反转）：
```python
# backend/domains/chanlun/repositories.py
from typing import Protocol
from datetime import datetime
from .models import ChanlunResultModel, TrendLevel

class ChanlunRepository(Protocol):
    """缠论结果缓存仓库 Protocol"""
    
    async def get_result(
        self, 
        code: str, 
        level: TrendLevel, 
        kline_type: str
    ) -> ChanlunResultModel | None:
        ...
    
    async def save_result(
        self, 
        code: str, 
        level: TrendLevel, 
        kline_type: str, 
        result: ChanlunResultModel
    ) -> None:
        ...
    
    async def delete_result(
        self, 
        code: str, 
        level: TrendLevel, 
        kline_type: str
    ) -> None:
        ...
```

**具体实现**（基础设施层）：
```python
# backend/infrastructure/chanlun/repositories.py
import sqlite3
import json
from datetime import datetime
from .models import ChanlunResultModel, TrendLevel

class SqliteChanlunRepository:
    """缠论结果缓存仓库 - Sqlite 实现"""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._init_db()
    
    def _init_db(self):
        """初始化数据库表"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS chanlun_result (
                    code TEXT NOT NULL,
                    level TEXT NOT NULL,
                    kline_type TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    computed_at TIMESTAMP NOT NULL,
                    version TEXT NOT NULL,
                    kline_count INTEGER,
                    PRIMARY KEY (code, level, kline_type)
                )
            """)
            conn.commit()
    
    async def get_result(
        self, 
        code: str, 
        level: TrendLevel, 
        kline_type: str
    ) -> ChanlunResultModel | None:
        """获取缓存结果"""
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT result_json FROM chanlun_result WHERE code=? AND level=? AND kline_type=?",
                (code, level, kline_type)
            ).fetchone()
            
            if row:
                return ChanlunResultModel.model_validate(json.loads(row[0]))
        return None
    
    async def save_result(
        self, 
        code: str, 
        level: TrendLevel, 
        kline_type: str, 
        result: ChanlunResultModel
    ) -> None:
        """保存结果到缓存"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT INTO chanlun_result 
                   (code, level, kline_type, result_json, computed_at, version, kline_count)
                   VALUES (?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(code, level, kline_type) 
                   DO UPDATE SET 
                     result_json=excluded.result_json,
                     computed_at=excluded.computed_at,
                     version=excluded.version,
                     kline_count=excluded.kline_count""",
                (
                    code, level, kline_type, 
                    result.model_dump_json(),
                    datetime.now(),
                    result.version,
                    result.meta.kline_count
                )
            )
            conn.commit()
```

**依赖注入工厂**（presentation 层）：
```python
# backend/presentation/api/v1/deps.py
from fastapi import Depends
from backend.infrastructure.chanlun.repositories import SqliteChanlunRepository

def get_chanlun_repo() -> ChanlunRepository:
    """依赖注入工厂：返回 ChanlunRepository 实例"""
    db_path = "data/quant_cache.db"  # 从配置读取
    return SqliteChanlunRepository(db_path)

# 注意：如需跨领域调用（如获取 K 线数据），也通过 Protocol
from backend.domains.market_data.repositories import MarketDataRepository

def get_market_data_repo() -> MarketDataRepository:
    return DuckdbMarketDataRepository()  # 具体实现
```

#### 3.2.3 FastAPI Router（修复 v1.0 问题 3）

```python
# backend/presentation/api/v1/chanlun.py
from fastapi import APIRouter, Depends, Query, Body
from typing import Literal
from backend.domains.chanlun.repositories import ChanlunRepository
from backend.domains.chanlun.models import (
    AnalyzeRequest, 
    ChanlunResultModel, 
    TrendLevel
)
from backend.presentation.api_utils import api_success, api_error, ApiErrorCode
from backend.shared.domain.exceptions import NotFoundError

router = APIRouter(prefix="/chanlun", tags=["chanlun"])

@router.post("/analyze")
async def analyze(
    req: AnalyzeRequest = Body(...),
    chanlun_repo: ChanlunRepository = Depends(get_chanlun_repo),
    market_data_repo: MarketDataRepository = Depends(get_market_data_repo)
):
    """
    触发缠论分析（异步任务）
    
    - 检查缓存，如已计算且 force_refresh=False，直接返回缓存
    - 否则获取 K 线数据，调用 ZhongshuEngine 计算
    - 保存结果到缓存
    """
    # 1. 检查缓存
    cached = await chanlun_repo.get_result(req.code, req.level, req.kline_type)
    if cached and not req.force_refresh:
        return api_success({"status": "cached", "data": cached.model_dump()})
    
    # 2. 获取 K 线数据（通过 Protocol，不依赖具体实现）
    klines = await market_data_repo.get_kline(req.code, req.kline_type)
    if not klines:
        return api_error(ApiErrorCode.NOT_FOUND, f"股票 {req.code} 的 K 线数据不存在")
    
    # 3. 调用领域服务计算（在后台线程，避免阻塞）
    import asyncio
    from backend.domains.chanlun.services import ZhongshuEngine
    
    engine = ZhongshuEngine()
    result = await asyncio.to_thread(engine.calculate, klines, req.level)
    
    # 4. 保存结果
    await chanlun_repo.save_result(req.code, req.level, req.kline_type, result)
    
    return api_success({"status": "completed", "data": result.model_dump()})

@router.get("/result/{code}")
async def get_result(
    code: str,
    level: TrendLevel = Query(TrendLevel.DAY),
    kline_type: str = Query("K_DAY"),
    chanlun_repo: ChanlunRepository = Depends(get_chanlun_repo)
):
    """获取完整缠论分析结果"""
    result = await chanlun_repo.get_result(code, level, kline_type)
    if not result:
        return api_error(
            ApiErrorCode.NOT_FOUND, 
            f"分析结果不存在，请先触发 /api/v1/chanlun/analyze"
        )
    return api_success(result.model_dump())

# 注册到 main.py
# backend/presentation/main.py
from backend.presentation.api.v1.chanlun import router as chanlun_router
app.include_router(chanlun_router, prefix="/api/v1")
```

### 3.3 前端架构设计（遵循 v3 SmartWorkspace，修复 v1.0 问题 4/5）

#### 3.3.1 Container/Engine 分层（基于现有 V3 代码）

**Engine 层**（纯渲染，不知道 store）：
```typescript
// frontend/src/domains/market-data/engine/KLineChartEngine.tsx
export class KLineChartEngine {
    private chart: IChartApi | null = null;
    private mainSeries: ISeriesApi<CandlestickSeriesOptions> | null = null;
    private zhongshuPrimitive: ZhongshuPrimitive | null = null;
    
    /**
     * 设置中枢数据（通过 Primitive 绘制）
     */
    public setZhongshuData(zhongshuList: Zhongshu[], theme: KLineTheme, showSubLevel: boolean): void {
        if (!this.mainSeries) return;
        
        // 移除旧的 Primitive
        if (this.zhongshuPrimitive) {
            this.mainSeries.detachPrimitive(this.zhongshuPrimitive);
        }
        
        // 创建新的 Primitive
        this.zhongshuPrimitive = new ZhongshuPrimitive(
            this.mainSeries,
            zhongshuList,
            theme,
            showSubLevel
        );
        
        // 附加到主 series
        this.mainSeries.attachPrimitive(this.zhongshuPrimitive);
    }
    
    /**
     * 清除中枢显示
     */
    public clearZhongshu(): void {
        if (this.zhongshuPrimitive && this.mainSeries) {
            this.mainSeries.detachPrimitive(this.zhongshuPrimitive);
            this.zhongshuPrimitive = null;
        }
    }
}
```

**Container 层**（唯一桥接 store ↔ Engine）：
```typescript
// frontend/src/domains/market-data/components/KLineChartContainer.tsx
import { KLineChartEngine } from '../engine/KLineChartEngine';
import { useKLineDataStore } from '../store/useKLineDataStore';
import { useQuery } from '@tanstack/react-query';
import { getApiV1ChanlunResultCodeGet } from '@/infrastructure/api/generated';

export function KLineChartContainer() {
    const engineRef = useRef<KLineChartEngine | null>(null);
    const { chanlun, currentStock, period } = useKLineDataStore();
    
    // 获取中枢数据（React Query）
    const { data, isLoading } = useQuery({
        queryKey: ['chanlun', currentStock, chanlun.level],
        queryFn: () => getApiV1ChanlunResultCodeGet(
            currentStock,
            { level: chanlun.level, kline_type: period }
        ),
        enabled: chanlun.enabled && !!currentStock,
    });
    
    // 数据到达后，传递给 Engine
    useEffect(() => {
        if (data && engineRef.current) {
            engineRef.current.setZhongshuData(
                data.zs_list,
                theme,
                chanlun.showSubLevel
            );
        }
    }, [data, chanlun.showSubLevel]);
    
    // 初始化 Engine
    useEffect(() => {
        engineRef.current = new KLineChartEngine();
        return () => {
            engineRef.current?.destroy();
            engineRef.current = null;
        };
    }, []);
    
    return <div ref={containerRef} />;
}
```

#### 3.3.2 状态管理（遵循 v3 三层拆分，修复 v1.0 问题 5）

```typescript
// frontend/src/domains/market-data/store/useKLineDataStore.ts
import { create } from 'zustand';

interface ChanlunState {
    enabled: boolean;
    level: TrendLevel;
    showSubLevel: boolean;
    showBi: boolean;
    showDuan: boolean;
    data: Zhongshu[] | null;
    loading: boolean;
    error: string | null;
}

interface KLineDataState {
    // ... 现有状态
    
    // 新增：中枢状态
    chanlun: ChanlunState;
    
    // 中枢操作
    setChanlunEnabled: (enabled: boolean) => void;
    setChanlunLevel: (level: TrendLevel) => void;
    setChanlunShowSubLevel: (show: boolean) => void;
    setChanlunData: (data: Zhongshu[] | null) => void;
    setChanlunLoading: (loading: boolean) => void;
    setChanlunError: (error: string | null) => void;
}

export const useKLineDataStore = create<KLineDataState>((set) => ({
    // ... 现有状态
    
    chanlun: {
        enabled: false,
        level: 'DAY',
        showSubLevel: true,
        showBi: false,
        showDuan: false,
        data: null,
        loading: false,
        error: null,
    },
    
    setChanlunEnabled: (enabled) => set((state) => ({
        chanlun: { ...state.chanlun, enabled }
    })),
    
    setChanlunLevel: (level) => set((state) => ({
        chanlun: { ...state.chanlun, level }
    })),
    
    // ... 其他操作
}));
```

#### 3.3.3 中枢控制面板（新增 V3 组件）

```typescript
// frontend/src/domains/market-data/components/ChanlunControlPanel.tsx
import { Switch } from '@/shared/components/ui/switch';
import { Select } from '@/shared/components/ui/select';
import { useKLineDataStore } from '../store/useKLineDataStore';

export function ChanlunControlPanel() {
    const { chanlun, setChanlunEnabled, setChanlunLevel, setChanlunShowSubLevel } = useKLineDataStore();
    
    return (
        <div className="flex items-center gap-4 p-4 bg-deep-space-surface rounded-lg">
            <Switch
                checked={chanlun.enabled}
                onCheckedChange={setChanlunEnabled}
                label="显示中枢"
            />
            
            <Select
                value={chanlun.level}
                onValueChange={setChanlunLevel}
                options={[
                    { value: '1F', label: '1F' },
                    { value: '5F', label: '5F' },
                    { value: '30F', label: '30F' },
                    { value: 'DAY', label: '日线' },
                    { value: 'WEEK', label: '周线' },
                    { value: 'MONTH', label: '月线' },
                ]}
            />
            
            <Switch
                checked={chanlun.showSubLevel}
                onCheckedChange={setChanlunShowSubLevel}
                label="显示次级别"
            />
        </div>
    );
}
```

---

## 4. 模块 A：十字光标与基础视觉

### 4.1 磁吸模式 + 全屏十字线（Q5=A）

**配置变更**（在 `KLineChartEngine.tsx` 中）：
```typescript
// domains/market-data/engine/KLineChartEngine.tsx
export class KLineChartEngine {
    private createChart(container: HTMLElement): IChartApi {
        return createChart(container, {
            crosshair: {
                mode: CrosshairMode.Magnet,  // ← 改为 Magnet（原 Normal）
                vertLine: {
                    width: 1,
                    color: 'rgba(155,125,255,0.4)',  // 紫色系，不与涨跌色冲突
                    style: LineStyle.Dashed,
                    labelBackgroundColor: '#9b7dff',
                    visible: true,
                    labelVisible: true,
                },
                horzLine: {
                    width: 1,
                    color: 'rgba(155,125,255,0.4)',
                    style: LineStyle.Dashed,
                    labelBackgroundColor: '#9b7dff',
                    visible: true,
                    labelVisible: true,
                },
            },
            // ... 其他不变
        });
    }
}
```

**全屏十字线行为**：
- 竖线（vertLine）贯穿主图 + 所有副图（LWC v5 默认行为）
- 横线（horzLine）仅在当前 hover 的 pane 显示（避免视觉干扰）
- OHLC 数值在每个 pane 的价格轴以标签显示

**画线工具切换**：
- 当用户进入"画线模式"时，临时切回 `CrosshairMode.Normal`，便于精确画线
- 画线结束后自动切回 Magnet

### 4.2 顶部 OHLC 状态栏（Q6=C 主模式）

**布局**：固定在图表上方，不随光标移动，多指标同步跟随。

```
┌──────────────────────────────────────────────────────────────────────┐
│ SH.600519 贵州茅台  日K  2026-06-17  开:1685.00 高:1698.00 低:1680.00 │
│ 收:1692.50 涨:+7.50(+0.44%)  量:2.3万手  MA5:1688 MA10:1685 MA20:1670│
│                              MACD:12.5/11.8/0.7  RSI:58.3  KDJ:75/68 │
└──────────────────────────────────────────────────────────────────────┘
```

**实现**（新增 V3 组件）：
```typescript
// domains/market-data/components/KLineChartArea.tsx
import { useKLineDataStore } from '../store/useKLineDataStore';
import { formatNumber } from '@/shared/utils/format';

function OHLCStatusBar() {
    const { currentStock, period, klineData } = useKLineDataStore();
    const crosshairData = useCrosshairData();  // 从 KLineChartEngine 订阅
    
    const data = crosshairData ?? klineData[klineData.length - 1];  // 优先十字光标，无则最新
    const isHovering = crosshairData !== null;
    
    if (!data || !currentStock) return null;
    
    const change = data.close - data.open;
    const changePercent = (change / data.open) * 100;
    
    return (
        <div className="ohlc-status-bar flex items-center gap-6 px-4 py-2 bg-deep-space-surface border-b border-deep-space-border">
            {/* 股票信息 */}
            <span className="stock-name text-text-primary font-semibold">
                {currentStock.name} ({currentStock.code})
            </span>
            <span className="period-badge text-text-secondary">
                {period}
            </span>
            
            {/* 日期 */}
            {isHovering && (
                <span className="date text-text-tertiary">
                    {formatDate(data.time)}
                </span>
            )}
            
            {/* OHLC */}
            <span className="ohlc text-text-primary">
                开:{formatNumber(data.open)} 高:{formatNumber(data.high)} 低:{formatNumber(data.low)} 收:{formatNumber(data.close)}
            </span>
            
            {/* 涨跌幅 */}
            <span className={`change ${change >= 0 ? 'text-quantum-growth' : 'text-quantum-loss'}`}>
                {change >= 0 ? '+' : ''}{formatNumber(change)}({changePercent.toFixed(2)}%)
            </span>
            
            {/* 成交量 */}
            <span className="volume text-text-secondary">
                量:{formatVolume(data.volume)}
            </span>
            
            <Divider orientation="vertical" flexItem />
            
            {/* 指标数值跟随 */}
            <Box className="indicators flex gap-4">
                <span className="indicator-value text-quantum-blue-light">
                    MA5:{formatNumber(data.ma5)}
                </span>
                <span className="indicator-value text-quantum-blue-light">
                    MA10:{formatNumber(data.ma10)}
                </span>
                {/* ... 其他指标 */}
            </Box>
        </div>
    );
}
```

**关键点**：
- 使用 React state（非 imperative DOM），因为状态栏内容多、更新频率可接受（十字光标移动时节流到 60fps）
- 指标数值通过 `KLineChartEngine` 的 `subscribeCrosshairMove` 收集，写入 `useKLineDataStore.crosshairIndicators`
- 无 hover 时显示 `snapshot`（最新 K 线）+ 涨跌幅

### 4.3 浮动 tooltip（Q6=C 辅模式，按 Shift 触发）

**触发**：按住 `Shift` 键时显示浮动详情浮窗，松开消失。

**与固定栏的区别**：
- 固定栏：信息精简（OHLCV + 指标值），始终可见
- 浮动 tooltip：信息详细（含分型/笔/线段/中枢归属），跟随光标，仅 Shift 时显示

**实现**：
```typescript
// domains/market-data/components/KLineTooltip.tsx
import { useState, useEffect } from 'react';

function KLineTooltip({ engine }: { engine: KLineChartEngine }) {
    const [visible, setVisible] = useState(false);
    const [position, setPosition] = useState({ x: 0, y: 0 });
    const [data, setData] = useState<CrosshairData | null>(null);
    
    useEffect(() => {
        // 监听 Shift 键
        const handleKeyDown = (e: KeyboardEvent) => {
            if (e.key === 'Shift') setVisible(true);
        };
        const handleKeyUp = (e: KeyboardEvent) => {
            if (e.key === 'Shift') setVisible(false);
        };
        
        window.addEventListener('keydown', handleKeyDown);
        window.addEventListener('keyup', handleKeyUp);
        
        return () => {
            window.removeEventListener('keydown', handleKeyDown);
            window.removeEventListener('keyup', handleKeyUp);
        };
    }, []);
    
    // 监听 crosshair 移动
    useEffect(() => {
        if (!engine) return;
        
        const unsubscribe = engine.subscribeCrosshairMove((param) => {
            if (!param.point) return;
            
            setPosition({ x: param.point.x, y: param.point.y });
            setData(param);
        });
        
        return unsubscribe;
    }, [engine]);
    
    if (!visible || !data) return null;
    
    return (
        <div 
            className="kline-tooltip absolute z-50 bg-deep-space-surface border border-deep-space-border rounded-lg p-4 shadow-glow-blue"
            style={{
                left: position.x + 10,
                top: position.y + 10,
            }}
        >
            <div className="text-text-primary">
                开:{data.open} 高:{data.high} 低:{data.low} 收:{data.close}
            </div>
            {/* 缠论元素归属 */}
            <div className="text-text-secondary text-sm">
                所属笔: #{data.biIndex} ({data.biDirection})
                所属中枢: {data.zhongshuId} ({data.zhongshuLevel})
            </div>
        </div>
    );
}
```

### 4.4 CrosshairLabels 智能避让算法（修复 U11）

**现状问题**：5+ 条 indicator 线 Y 接近时，标签简单垂直堆叠成一条长列，遮挡 K 线。

**新算法**（在 `KLineChartEngine.tsx` 中实现）：
```typescript
// domains/market-data/engine/KLineChartEngine.tsx
interface LabelItem {
    label: string;
    value: number;
    color: string;
    x: number;
    y: number;
    paneIndex: number;
}

function layoutLabels(items: LabelItem[], chartWidth: number): LabelItem[] {
    const LABEL_HEIGHT = 20;
    const LABEL_WIDTH = 100;
    
    // 1. 按 paneIndex 分组
    const byPane = groupBy(items, 'paneIndex');
    
    for (const paneItems of Object.values(byPane)) {
        // 2. pane 内按 Y 排序
        paneItems.sort((a, b) => a.y - b.y);
        
        // 3. 分两列：左列（光标在右半屏）/ 右列（光标在左半屏）
        const cursorX = paneItems[0].x;
        const useLeftColumn = cursorX > chartWidth / 2;
        
        // 4. 检测重叠，重叠的标签水平偏移到第二列
        const placed: LabelItem[] = [];
        for (const item of paneItems) {
            const lastPlaced = placed[placed.length - 1];
            if (lastPlaced && Math.abs(item.y - lastPlaced.y) < LABEL_HEIGHT) {
                // 重叠：移到另一列
                item.x = useLeftColumn ? item.x - LABEL_WIDTH : item.x + LABEL_WIDTH;
                item.y = lastPlaced.y;  // 同高
            } else {
                item.x = useLeftColumn ? item.x - LABEL_WIDTH : item.x;
            }
            placed.push(item);
        }
        
        // 5. 超过 6 条标签，折叠显示 "+N more"
        if (placed.length > 6) {
            const folded = placed.slice(0, 5);
            folded.push({ 
                label: `+${placed.length - 5} more`, 
                value: 0, 
                color: '#999',
                x: placed[0].x,
                y: placed[4].y + LABEL_HEIGHT,
                paneIndex: placed[0].paneIndex
            });
            return folded;
        }
    }
    
    return items;
}
```

**效果**：
- 光标在右半屏 → 标签显示在左侧（避免遮挡右侧行情）
- 光标在左半屏 → 标签显示在右侧
- 重叠标签自动分两列
- 超过 6 条折叠为 "+N more"，点击展开

### 4.5 主题与涨跌色（Q7=A）

**默认**：暗色主题 + A 股红涨绿跌（柔和色调降低情绪压力）

**暗色主题配色**（对标 TradingView，使用 Tailwind CSS Variables）：
| 元素 | Tailwind Token | 说明 |
|---|---|---|
| 背景 | `bg-deep-space` | 深蓝灰，非纯黑 |
| 网格线 | `border-deep-space-border` | 极淡虚线 |
| 坐标轴文字 | `text-text-tertiary` | 中灰 |
| 涨蜡烛 | `text-quantum-growth` (`#ef5350`) | A 股默认红涨 |
| 跌蜡烛 | `text-quantum-loss` (`#26a69a`) | |
| 涨成交量 | `bg-quantum-growth/50` | |
| 跌成交量 | `bg-quantum-loss/50` | |
| 十字光标线 | `text-quantum-purple-light` | 紫色系，不冲突 |
| 中枢本级别（日线） | `text-quantum-orange` + `border-quantum-orange` | 橙色突出 |

**切换**：
- 主题切换：明 / 暗 / 中性灰 三档
- 涨跌色切换：红涨绿跌 / 绿涨红跌
- 设置持久化到 `useThemeStore`（zustand persist）

### 4.6 涨跌停板标识（修复 U10）

**A 股涨跌停**：
- 主板 ±10%
- 创业板/科创板 ±20%
- 北交所 ±30%
- ST 股 ±5%

**实现**（通过 Primitive 绘制）：
```typescript
// primitives/LimitMovePrimitive.ts
export class LimitMovePrimitive implements ISeriesPrimitive {
    private mainSeries: ISeriesApi<CandlestickSeriesOptions>;
    private klineData: KLineDataPoint[];
    
    constructor(
        mainSeries: ISeriesApi<CandlestickSeriesOptions>,
        klineData: KLineDataPoint[]
    ) {
        this.mainSeries = mainSeries;
        this.klineData = klineData;
    }
    
    paneViews(): IPrimitivePaneView[] {
        return [new LimitMovePaneView(this.klineData)];
    }
    
    zOrder(): 'top' | 'bottom' | 'normal' {
        return 'bottom';  // 画在 K 线之下
    }
}

class LimitMovePaneView implements IPrimitivePaneView {
    constructor(private klineData: KLineDataPoint[]) {}
    
    renderer(): IPrimitivePaneRenderer {
        return {
            draw: (target: CanvasRenderingTarget2D) => {
                target.useBitmapCoordinateSpace((scope) => {
                    const ctx = scope.context;
                    
                    for (const kline of this.klineData) {
                        const limitUp = kline.pre_close * 1.1;  // 简化：假设主板
                        const limitDown = kline.pre_close * 0.9;
                        
                        // 涨停：边框加粗 + 底色高亮
                        if (Math.abs(kline.close - limitUp) < 0.001) {
                            const x = scope.horizontalPixelRatio * getXCoordinate(kline.time);
                            const y = scope.verticalPixelRatio * getYCoordinate(kline.close);
                            
                            ctx.fillStyle = 'rgba(239, 83, 80, 0.15)';
                            ctx.fillRect(x - 5, y - 10, 10, 20);
                        }
                        
                        // 跌停同理
                    }
                });
            }
        };
    }
}
```

**涨停板价格线**：
```typescript
// 在主图上方画虚线标示当日涨停价
const limitUpPrice = prevClose * 1.1;
mainSeries.createPriceLine({
    price: limitUpPrice,
    color: 'rgba(239, 83, 80, 0.3)',
    lineStyle: LineStyle.Dashed,
    title: '涨停',
    axisLabelVisible: true,
});
```

---

## 5. 模块 B：K 线中枢定位（核心）

### 5.1 走势级别递归体系（Q2=B）

#### 5.1.1 缠论核心元素

```
成交（Tick）
   ↓ 顶底分型识别
笔（Bi）—— 由相邻顶底分型连接，至少 5 根 K 线
   ↓ 至少 3 笔组成
线段（Duan）—— 至少 3 笔，方向一致
   ↓ 至少 3 段组成
走势（ZouShi）—— 含至少 2 个同级别中枢
   ↓ 3 段次级别走势重叠
中枢（ZhongShu/ZS）—— 价格重叠区域
```

**走势级别递归**：
```
1F 走势（含 1F 中枢）
   ↓ 3 段 1F 走势重叠
5F 中枢 → 5F 走势
   ↓ 3 段 5F 走势重叠
30F 中枢 → 30F 走势
   ↓ 3 段 30F 走势重叠
日线中枢 → 日线走势
   ↓ 3 段日线走势重叠
周线中枢 → 周线走势
   ↓ ...
月线中枢 → 月线走势
```

#### 5.1.2 级别定义

```typescript
// frontend/src/domains/market-data/types/ChanlunTypes.ts
export type TrendLevel = '1F' | '5F' | '30F' | 'DAY' | 'WEEK' | 'MONTH';

// 级别递推关系（次级别 → 本级别）
export const LEVEL_HIERARCHY: TrendLevel[] = ['1F', '5F', '30F', 'DAY', 'WEEK', 'MONTH'];

export function getNextLevel(level: TrendLevel): TrendLevel | null {
    const idx = LEVEL_HIERARCHY.indexOf(level);
    return idx < LEVEL_HIERARCHY.length - 1 ? LEVEL_HIERARCHY[idx + 1] : null;
}

export function getPrevLevel(level: TrendLevel): TrendLevel | null {
    const idx = LEVEL_HIERARCHY.indexOf(level);
    return idx > 0 ? LEVEL_HIERARCHY[idx - 1] : null;
}

// K 线周期 → 默认分析级别映射
export const PERIOD_TO_LEVEL: Record<string, TrendLevel> = {
    '1m': '1F', '3m': '1F', '5m': '5F', '15m': '5F',
    '30m': '30F', '60m': '30F',
    'day': 'DAY', 'week': 'WEEK', 'month': 'MONTH',
};
```

### 5.2 中枢数据模型（CZS，参考 chan.py，使用 Pydantic v2）

> **修复 v1.0 问题 6**：使用 Pydantic v2 语法

```python
# backend/domains/chanlun/models.py
from pydantic import BaseModel, Field, field_validator, ConfigDict
from typing import Literal, Optional
from datetime import datetime
from enum import Enum

class TrendLevel(str, Enum):
    F1 = '1F'
    F5 = '5F'
    F30 = '30F'
    DAY = 'DAY'
    WEEK = 'WEEK'
    MONTH = 'MONTH'

class ZSType(str, Enum):
    NORMAL = 'normal'
    EXTENDED = 'extended'
    EXPANDED = 'expanded'
    UPGRADED = 'upgraded'

class BiModel(BaseModel):
    model_config = ConfigDict(strict=True)
    
    id: str
    index: int = Field(ge=0)
    direction: Literal['up', 'down']
    start_time: str
    end_time: str
    start_price: float = Field(gt=0)
    end_price: float = Field(gt=0)
    kline_count: int = Field(ge=5, description="笔至少包含 5 根 K 线")
    level: TrendLevel
    is_sure: bool = True
    
    @field_validator('end_price')
    def validate_end_price(cls, v, info):
        if info.data.get('direction') == 'up' and v < info.data.get('start_price', 0):
            raise ValueError('向上笔的结束价必须 >= 起始价')
        if info.data.get('direction') == 'down' and v > info.data.get('start_price', float('inf')):
            raise ValueError('向下笔的结束价必须 <= 起始价')
        return v

class ZhongshuModel(BaseModel):
    model_config = ConfigDict(strict=True)
    
    id: str
    level: TrendLevel
    begin: str
    end: str
    begin_logical: int = Field(ge=0)
    end_logical: int = Field(ge=0)
    zg: float = Field(description="中枢区间高点")
    zd: float = Field(description="中枢区间低点")
    gg: float = Field(description="波动区间高点")
    dd: float = Field(description="波动区间低点")
    bi_in: str
    bi_out: Optional[str] = None
    segment_count: int = Field(ge=3, description="中枢内段数（至少 3 段）")
    type: ZSType = ZSType.NORMAL
    sub_zs: list[str] = Field(default_factory=list)  # 子中枢 ID 列表（避免嵌套序列化）
    parent_zs_id: Optional[str] = None
    is_sure: bool = True
    meta: dict = Field(default_factory=dict)
    
    @field_validator('zg', 'zd')
    def validate_zg_zd(cls, v, info):
        if 'zd' in info.data and v <= info.data['zd']:
            raise ValueError('ZG 必须 > ZD')
        return v
    
    @field_validator('gg', 'dd')
    def validate_gg_dd(cls, v, info):
        if 'dd' in info.data and v <= info.data['dd']:
            raise ValueError('GG 必须 > DD')
        return v

class ChanlunResultModel(BaseModel):
    model_config = ConfigDict(strict=True)
    
    code: str
    level: TrendLevel
    kline_type: str
    computed_at: datetime
    version: str = Field(default="1.0")
    bi_list: list[BiModel] = Field(default_factory=list)
    duan_list: list[BiModel] = Field(default_factory=list)  # 简化复用
    zs_list: list[ZhongshuModel] = Field(default_factory=list)
    zou_shi_list: list[dict] = Field(default_factory=list)
    meta: dict = Field(default_factory=dict)

class AnalyzeRequest(BaseModel):
    model_config = ConfigDict(strict=True)
    
    code: str = Field(min_length=2, max_length=10)
    level: TrendLevel = TrendLevel.DAY
    kline_type: str = 'K_DAY'
    force_refresh: bool = False
```

### 5.3 后端缠论引擎 API 设计（Q1=B, Q14=B）

#### 5.3.1 引擎核心算法（参考 chan.py）

**`backend/domains/chanlun/services.py`**：
```python
# backend/domains/chanlun/services.py
from typing import list
from .models import BiModel, ZhongshuModel, TrendLevel, ChanlunResultModel
import pandas as pd

class BiEngine:
    """笔计算引擎"""
    
    def calculate(self, klines: pd.DataFrame) -> list[BiModel]:
        """
        1. K 线包含关系处理（前后两 K 线方向 + 高低点包含）
        2. 顶底分型识别（3 根 K 线模式）
        3. 笔构造（相邻顶底分型连接，至少 5 根 K 线）
        4. 笔级别标注
        """
        # 1. 合并包含 K 线
        merged_klines = self._merge_inclusion(klines)
        
        # 2. 识别分型
        fx_list = self._find_fx(merged_klines)
        
        # 3. 构造笔
        bi_list = self._build_bi(fx_list, merged_klines)
        
        return bi_list
    
    def _merge_inclusion(self, klines: pd.DataFrame) -> pd.DataFrame:
        """处理 K 线包含关系"""
        # 实现逻辑...
        pass
    
    def _find_fx(self, klines: pd.DataFrame) -> list[dict]:
        """识别顶底分型"""
        # 实现逻辑...
        pass
    
    def _build_bi(self, fx_list: list[dict], klines: pd.DataFrame) -> list[BiModel]:
        """构造笔"""
        # 实现逻辑...
        pass

class ZhongshuEngine:
    """中枢计算引擎（走势级别递归）"""
    
    def calculate(
        self, 
        klines: pd.DataFrame,
        target_level: TrendLevel
    ) -> ChanlunResultModel:
        """
        走势级别递归计算中枢：
        1. 计算笔（Bi）
        2. 计算线段（Duan）
        3. 从最小级别（1F）开始，3 段重叠形成 1F 中枢
        4. 1F 中枢 + 走势 → 1F 走势
        5. 3 段 1F 走势重叠 → 5F 中枢
        6. 递归直到 target_level
        7. 标注中枢类型（normal/extended/expanded/upgraded）
        8. 构建 sub_zs 嵌套关系
        """
        # 1. 计算笔
        bi_engine = BiEngine()
        bi_list = bi_engine.calculate(klines)
        
        # 2. 计算线段
        duan_engine = DuanEngine()
        duan_list = duan_engine.calculate(bi_list)
        
        # 3. 递归计算中枢
        all_zs = []
        current_level = TrendLevel.F1
        
        while get_next_level(current_level) != target_level:
            zs_list = self._build_zs_at_level(bi_list, duan_list, current_level)
            
            # 标注类型
            for zs in zs_list:
                zs.type = self._classify_zs_type(zs)
            
            all_zs.extend(zs_list)
            current_level = get_next_level(current_level)
        
        # 4. 构建嵌套
        self._build_nesting(all_zs)
        
        return ChanlunResultModel(
            code=klines.iloc[0]['code'],
            level=target_level,
            kline_type='K_DAY',  # 从参数获取
            computed_at=datetime.now(),
            bi_list=bi_list,
            duan_list=duan_list,
            zs_list=all_zs,
            zou_shi_list=[],
            meta={'kline_count': len(klines)}
        )
    
    def _build_zs_at_level(
        self, 
        bi_list: list[BiModel], 
        duan_list: list[BiModel], 
        level: TrendLevel
    ) -> list[ZhongshuModel]:
        """在指定级别构建中枢：3 段重叠"""
        segments = self._get_segments_at_level(bi_list, duan_list, level)
        zs_list = []
        i = 0
        
        while i + 2 < len(segments):
            seg1, seg2, seg3 = segments[i], segments[i+1], segments[i+2]
            
            # 3 段重叠区间
            zg = min(seg1.high, seg3.high)  # 重叠上沿
            zd = max(seg1.low, seg3.low)    # 重叠下沿
            
            if zg > zd:  # 有重叠
                zs = ZhongshuModel(
                    id=f"ZS_{level}_{len(zs_list)}",
                    level=level,
                    begin=seg1.start_time,
                    end=seg3.end_time,
                    begin_logical=0,  # 需要从 K 线数据计算
                    end_logical=0,
                    zg=zg,
                    zd=zd,
                    gg=max(seg1.high, seg2.high, seg3.high),
                    dd=min(seg1.low, seg2.low, seg3.low),
                    bi_in=seg1.id,
                    bi_out=seg3.id if i + 3 < len(segments) else None,
                    segment_count=3,
                    type=ZSType.NORMAL,
                )
                
                # 检查延伸（后续段未突破 ZG/ZD）
                j = i + 3
                while j < len(segments):
                    seg = segments[j]
                    if seg.low <= zs.zg and seg.high >= zs.zd:  # 仍在中枢内
                        zs.segment_count += 1
                        zs.end = seg.end_time
                        zs.gg = max(zs.gg, seg.high)
                        zs.dd = min(zs.dd, seg.low)
                        zs.type = ZSType.EXTENDED if zs.segment_count < 9 else ZSType.UPGRADED
                        j += 1
                    else:
                        zs.bi_out = seg.id
                        break
                
                zs_list.append(zs)
                i = j
            else:
                i += 1
        
        return zs_list
    
    def _classify_zs_type(self, zs: ZhongshuModel) -> ZSType:
        """标注中枢类型"""
        if zs.segment_count >= 9:
            return ZSType.UPGRADED
        elif zs.segment_count > 3:
            return ZSType.EXTENDED
        else:
            return ZSType.NORMAL
    
    def _build_nesting(self, all_zs: list[ZhongshuModel]) -> None:
        """构建子中枢嵌套关系"""
        # 按级别分组
        by_level = {}
        for zs in all_zs:
            if zs.level not in by_level:
                by_level[zs.level] = []
            by_level[zs.level].append(zs)
        
        # 高级别中枢包含低级别中枢
        for level, zs_list in by_level.items():
            prev_level = get_prev_level(level)
            if prev_level in by_level:
                for zs in zs_list:
                    for sub_zs in by_level[prev_level]:
                        if self._is_overlap(zs, sub_zs):
                            zs.sub_zs.append(sub_zs.id)
                            sub_zs.parent_zs_id = zs.id
    
    def _is_overlap(self, zs1: ZhongshuModel, zs2: ZhongshuModel) -> bool:
        """判断两个中枢是否重叠"""
        return zs1.zg >= zs2.zd and zs1.zd <= zs2.zg
```

#### 5.3.2 增量更新（实时 K 线）

```python
# backend/domains/chanlun/services.py
class IncrementUpdater:
    """增量更新：实时 K 线加入时，只重算受影响的中枢"""
    
    def update(
        self, 
        new_kline: KLineDataPoint, 
        cached_result: ChanlunResultModel
    ) -> ChanlunResultModel:
        """
        1. 判断新 K 线是否影响最后几笔
        2. 若影响，重算最后 N 笔（N 通常 ≤ 5）
        3. 重算受影响的中枢（最后 1-2 个）
        4. 保留历史中枢不变（is_sure=True 的不变）
        5. 返回增量更新（new_zs, updated_zs, removed_zs）
        """
        affected_bi = self._find_affected_bi(new_kline, cached_result.bi_list)
        if not affected_bi:
            return cached_result  # 无影响
        
        # 重算受影响的中枢
        # ...
        
        return updated_result
    
    def _find_affected_bi(
        self, 
        new_kline: KLineDataPoint, 
        bi_list: list[BiModel]
    ) -> list[BiModel]:
        """查找受影响的笔（最后 N 笔）"""
        # 实现逻辑...
        pass
```

#### 5.3.3 WebSocket 增量更新（修复 v1.0 问题 8）

**消息格式定义**：
```python
# backend/domains/chanlun/models.py
class ChanlunUpdateMessage(BaseModel):
    model_config = ConfigDict(strict=True)
    
    type: Literal["chanlun_update"]
    data: ChanlunIncrement

class ChanlunIncrement(BaseModel):
    model_config = ConfigDict(strict=True)
    
    code: str
    level: TrendLevel
    new_zs: list[ZhongshuModel] = Field(default_factory=list)
    updated_zs: list[ZhongshuModel] = Field(default_factory=list)
    removed_zs_ids: list[str] = Field(default_factory=list)
    computed_at: datetime
```

**广播函数**（在 `backend/presentation/ws.py` 中）：
```python
# backend/presentation/ws.py
async def broadcast_chanlun_update(code: str, level: str, increment: ChanlunIncrement):
    """缠论增量更新推送"""
    message = ChanlunUpdateMessage(
        type="chanlun_update",
        data=increment
    )
    
    # 广播到所有订阅该股票的客户端
    for connection in active_connections:
        if connection.subscriptions.includes(code):
            await connection.send_json(message.model_dump())
```

**触发时机**：
- 实时 K 线推送触发 `IncrementUpdater.update()`
- 增量结果广播到前端
- 前端 `ZhongshuPrimitive` 增量更新（只重画受影响的中枢）

#### 5.3.4 orval 自动生成前端 hook

修改 Pydantic schema 后运行 `pnpm run orval`，自动生成：
- `usePostApiV1ChanlunAnalyzeMutation`（mutation）
- `useGetApiV1ChanlunResultCodeGetQuery`（query）
- `useDeleteApiV1ChanlunCacheCodeDeleteMutation`（mutation）
- `useGetApiV1ChanlunLevelsGetQuery`（query）

### 5.4 中枢 Primitive 实现（修复 v1.0 问题 9）

> **关键修复**：与现有 `KLineChartEngine.tsx` 集成，而非独立实现

#### 5.4.1 ZhongshuPrimitive

```typescript
// frontend/src/domains/market-data/primitives/ZhongshuPrimitive.ts
import {
    ISeriesPrimitive,
    IPrimitivePaneView,
    type Time,
    IChartApi,
    ISeriesApi,
    CandlestickSeriesOptions,
} from 'lightweight-charts';
import { Zhongshu } from '../types/ChanlunTypes';
import { KLineTheme } from '../types/theme';

export class ZhongshuPrimitive implements ISeriesPrimitive {
    private paneViews: ZhongshuPaneView[];
    private zhongshuList: Zhongshu[];
    private theme: KLineTheme;
    private showSubLevel: boolean;
    
    constructor(
        private series: ISeriesApi<CandlestickSeriesOptions>,
        zhongshuList: Zhongshu[],
        theme: KLineTheme,
        showSubLevel: boolean
    ) {
        this.zhongshuList = zhongshuList;
        this.theme = theme;
        this.showSubLevel = showSubLevel;
        this.paneViews = [new ZhongshuPaneView(series, zhongshuList, theme, showSubLevel)];
    }
    
    update(zhongshuList: Zhongshu[], showSubLevel: boolean): void {
        this.zhongshuList = zhongshuList;
        this.showSubLevel = showSubLevel;
        this.paneViews[0].update(zhongshuList, showSubLevel);
    }
    
    paneViews(): IPrimitivePaneView[] {
        return this.paneViews;
    }
    
    priceAxisPaneViews() {
        // ZG/ZD 价格轴标签
        return [];
    }
    
    timeAxisPaneViews() {
        // 中枢起止时间轴标签
        return [];
    }
    
    // v5.2: 点击命中测试
    hitTest(x: number, y: number): { zsId: string } | null {
        for (const zs of this.zhongshuList) {
            const bounds = this._getBounds(zs);
            if (
                x >= bounds.x && x <= bounds.x + bounds.w &&
                y >= bounds.y && y <= bounds.y + bounds.h
            ) {
                return { zsId: zs.id };
            }
        }
        return null;
    }
    
    // zOrder: 画在 K 线之下
    zOrder(): 'top' | 'bottom' | 'normal' {
        return 'bottom';
    }
    
    private _getBounds(zs: Zhongshu): { x: number; y: number; w: number; h: number } {
        // 计算中枢的边界（用于 hitTest）
        // 实现逻辑...
        return { x: 0, y: 0, w: 0, h: 0 };
    }
}

class ZhongshuPaneView implements IPrimitivePaneView {
    private renderer: ZhongshuRenderer;
    
    constructor(
        private series: ISeriesApi<CandlestickSeriesOptions>,
        zhongshuList: Zhongshu[],
        theme: KLineTheme,
        showSubLevel: boolean
    ) {
        this.renderer = new ZhongshuRenderer(series, zhongshuList, theme, showSubLevel);
    }
    
    update(zhongshuList: Zhongshu[], showSubLevel: boolean): void {
        this.renderer.update(zhongshuList, showSubLevel);
    }
    
    renderer(): IPrimitivePaneRenderer {
        return this.renderer;
    }
}

class ZhongshuRenderer implements IPrimitivePaneRenderer {
    private zhongshuList: Zhongshu[] = [];
    private showSubLevel = false;
    private theme: KLineTheme;
    private series: ISeriesApi<CandlestickSeriesOptions>;
    
    constructor(
        series: ISeriesApi<CandlestickSeriesOptions>,
        zhongshuList: Zhongshu[],
        theme: KLineTheme,
        showSubLevel: boolean
    ) {
        this.series = series;
        this.zhongshuList = zhongshuList;
        this.theme = theme;
        this.showSubLevel = showSubLevel;
    }
    
    update(zhongshuList: Zhongshu[], showSubLevel: boolean): void {
        this.zhongshuList = zhongshuList;
        this.showSubLevel = showSubLevel;
    }
    
    draw(target: CanvasRenderingTarget2D): void {
        target.useBitmapCoordinateSpace((scope) => {
            const ctx = scope.context;
            
            for (const zs of this.zhongshuList) {
                this.drawZhongshu(ctx, zs, scope);
                
                // 次级别嵌套
                if (this.showSubLevel && zs.sub_zs) {
                    for (const subZs of zs.sub_zs) {
                        this.drawZhongshu(ctx, subZs, scope, true);
                    }
                }
            }
        });
    }
    
    private drawZhongshu(
        ctx: CanvasRenderingContext2D,
        zs: Zhongshu,
        scope: BitmapCoordinatesRenderingScope,
        isSub = false
    ): void {
        const timeScale = this.series.chart().timeScale();
        
        // 时间 → X 坐标
        const x1 = timeScale.timeToCoordinate(zs.begin as Time) ?? 0;
        const x2 = timeScale.timeToCoordinate(zs.end as Time) ?? 0;
        
        // 价格 → Y 坐标
        const yZG = this.series.priceToCoordinate(zs.zg) ?? 0;
        const yZD = this.series.priceToCoordinate(zs.zd) ?? 0;
        const yGG = this.series.priceToCoordinate(zs.gg) ?? 0;
        const yDD = this.series.priceToCoordinate(zs.dd) ?? 0;
        
        const colors = this.theme.zhongshuColors[zs.level];
        const alpha = isSub ? 0.5 : 1.0;  // 次级别半透明
        
        // 1. 外层（DD,GG）半透明矩形 + 虚线边框
        ctx.fillStyle = `rgba(${hexToRgb(colors.border)}, ${0.05 * alpha})`;
        ctx.fillRect(x1, Math.min(yGG, yDD), x2 - x1, Math.abs(yDD - yGG));
        ctx.strokeStyle = `rgba(${hexToRgb(colors.border)}, ${0.3 * alpha})`;
        ctx.setLineDash([4, 4]);
        ctx.strokeRect(x1, Math.min(yGG, yDD), x2 - x1, Math.abs(yDD - yGG));
        
        // 2. 内层（ZD,ZG）实色矩形 + 实线边框
        ctx.fillStyle = `rgba(${hexToRgb(colors.fill)}, ${alpha})`;
        ctx.fillRect(x1, Math.min(yZG, yZD), x2 - x1, Math.abs(yZD - yZG));
        ctx.strokeStyle = colors.border;
        ctx.lineWidth = zs.level === 'WEEK' ? 2 : zs.level === 'MONTH' ? 3 : 1;
        ctx.setLineDash([]);
        ctx.strokeRect(x1, Math.min(yZG, yZD), x2 - x1, Math.abs(yZD - yZG));
        
        // 3. 级别标签（左上角）
        ctx.fillStyle = colors.border;
        ctx.font = '11px Inter, sans-serif';
        ctx.fillText(
            `${zs.level}中枢 [${zs.segment_count}段]`,
            x1 + 4,
            Math.min(yZG, yZD) - 4
        );
    }
}

function hexToRgb(hex: string): string {
    const result = /^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec(hex);
    return result ? `${parseInt(result[1], 16)},${parseInt(result[2], 16)},${parseInt(result[3], 16)}` : '0,0,0';
}
```

#### 5.4.2 中枢点击交互（需 v5.2 hitTest）

```typescript
// domains/market-data/components/KLineChartContainer.tsx
export function KLineChartContainer() {
    const engineRef = useRef<KLineChartEngine | null>(null);
    const { chanlun, setChanlunData } = useKLineDataStore();
    
    // 订阅图表点击
    useEffect(() => {
        if (!engineRef.current) return;
        
        const unsubscribe = engineRef.current.subscribeClick((param) => {
            if (!param.point) return;
            
            // 1. 检查是否点击了中枢
            const zhongshuPrimitive = engineRef.current?.getZhongshuPrimitive();
            if (zhongshuPrimitive) {
                const hit = zhongshuPrimitive.hitTest(param.point.x, param.point.y);
                if (hit) {
                    showZhongshuDetail(hit.zsId);
                    return;
                }
            }
            
            // 2. 检查是否点击了 marker
            // ...
            
            // 3. 双击检测（日 K → 分时跳转）
            handleDblClick(param);
        });
        
        return unsubscribe;
    }, []);
    
    return <div ref={containerRef} />;
}

function showZhongshuDetail(zsId: string) {
    const zhongshuList = useKLineDataStore.getState().chanlun.data;
    const zs = zhongshuList?.find(z => z.id === zsId);
    
    if (!zs) return;
    
    // 弹出详情浮窗（使用 V3 组件）
    showDialog({
        title: `${zs.level}中枢 [${zs.segment_count}段·${zs.type}]`,
        content: (
            <div className="space-y-4">
                <div>区间: ZD {zs.zd} / ZG {zs.zg}</div>
                <div>波动: DD {zs.dd} / GG {zs.gg}</div>
                <div>时间: {zs.begin} → {zs.end}</div>
                <div>进笔: #{zs.bi_in} 出笔: #{zs.bi_out || '未离开'}</div>
                <div>子中枢: {zs.sub_zs.length} 个 [展开]</div>
                <div className="flex gap-2">
                    <Button variant="quantum">查看完整走势</Button>
                    <Button variant="outline">定位到起止</Button>
                </div>
            </div>
        ),
    });
}
```

**中枢详情浮窗内容**：
```
┌─────────────────────────────────────┐
│  5F 中枢 [7段·延伸]                 │
│  ─────────────────────────────────  │
│  区间: ZD 1680.00 / ZG 1695.00      │
│  波动: DD 1675.00 / GG 1700.00      │
│  时间: 2026-06-10 → 2026-06-17      │
│  进笔: #12 (上) 1682→1690           │
│  出笔: #19 (上) 1696→1705 (未确认)  │
│  子中枢: 2 个 [展开 ▼]              │
│  ─────────────────────────────────  │
│  [查看完整走势]  [定位到起止]  [关闭]│
└─────────────────────────────────────┘
```

### 5.5 本级别 + 次级别嵌套显示（Q4=B）

- **本级别中枢**：实色矩形（`alpha=1.0`）+ 完整边框 + 级别标签
- **次级别中枢**（`sub_zs_lst`）：半透明小矩形（`alpha=0.5`）+ 细边框，嵌套绘制
- 嵌套层级过深（>2 层）时折叠，点击 "子中枢: N 个 [展开]" 展开
- UI 开关："显示次级别" checkbox（默认开）

### 5.6 延伸/扩展/升级可视化

| 类型 | 可视化 | 说明 |
|---|---|---|
| `normal` | 标准双层矩形 | 3 段重叠形成 |
| `extended` | 矩形延长，标签显示 `[7段·延伸]` | 同色，仅时间延长 |
| `expanded` | 边框加粗 1.5x + 填充色加深 | 级别升高包含旧中枢 |
| `upgraded` | 颜色切换到上一级配色 + 边框加粗 2x | 9 段延伸升级，标签 `[9段·升级]` |

### 5.7 增量更新与历史回放

**增量更新**（实时 K 线）：
1. WebSocket 收到 `chanlun_update` 消息
2. 解析 `increment: {new_zs, updated_zs, removed_zs}`
3. `ZhongshuPrimitive.update()` 只重画受影响的中枢
4. 未受影响的中枢保持原状（性能优化）

**历史回放**（时间轴拖动）：
- 用户拖动时间轴时，`subscribeVisibleLogicalRangeChange` 触发
- 过滤：只显示 `end_logical < currentLogicalRange.from` 的已确定中枢
- 最后一个中枢（`is_sure=false`）实时显示/隐藏，提示"未确认"

### 5.8 缠论元素叠加（可选，笔/线段绘制）

除中枢外，可选叠加：
- **笔（Bi）**：用 LineSeries 画顶底分型连线，颜色按方向（上红下绿）
- **线段（Duan）**：更粗的 LineSeries
- **走势（ZouShi）**：标注走势起止点

UI 开关：在"中枢面板"提供 checkbox：
- [x] 显示中枢（默认）
- [ ] 显示次级别中枢
- [ ] 显示笔
- [ ] 显示线段
- [ ] 显示走势

---

## 6. 模块 C：领域叠加交互

### 6.1 交易记录叠加

#### 6.1.1 视觉设计

```
          ▲ 买 100    ← 买入箭头（红，belowBar）
    ╔════════════════╗ ← 持仓色块（多头绿 rgba(38,166,154,0.08)）
    ║   K K K K K K  ║
    ╚════════════════╝
                    ▼ 卖 100  ← 卖出箭头（绿，aboveBar）
```

#### 6.1.2 实现

**买卖点箭头**（通过 `useKLineMarkers` 统一管理）：
```typescript
// shared/hooks/useKLineMarkers.ts
export function useTradeMarkers(trades: TradeRecord[]) {
    const markers = useMemo(() => {
        return trades.map(t => ({
            time: t.time_key as Time,
            position: t.direction === 'buy' ? 'belowBar' : 'aboveBar',
            color: t.direction === 'buy' ? 'hsl(var(--quantum-growth))' : 'hsl(var(--quantum-loss))',
            shape: t.direction === 'buy' ? 'arrowUp' : 'arrowDown',
            text: `${t.direction === 'buy' ? '买' : '卖'} ${formatShares(t.shares)}`,
        }));
    }, [trades]);
    
    return markers;
}
```

**持仓色块**（PositionBandPrimitive）：
```typescript
// domains/market-data/primitives/PositionBandPrimitive.ts
export class PositionBandPrimitive implements ISeriesPrimitive {
    constructor(
        private series: ISeriesApi<CandlestickSeriesOptions>,
        private positions: Position[]
    ) {}
    
    zOrder(): 'top' | 'bottom' | 'normal' {
        return 'bottom';  // 画在 K 线背景层
    }
    
    paneViews(): IPrimitivePaneView[] {
        return [new PositionBandPaneView(this.series, this.positions)];
    }
}

class PositionBandPaneView implements IPrimitivePaneView {
    renderer(): IPrimitivePaneRenderer {
        return {
            draw: (target: CanvasRenderingTarget2D) => {
                target.useBitmapCoordinateSpace((scope) => {
                    const ctx = scope.context;
                    
                    for (const pos of this.positions) {
                        const x1 = this.series.chart().timeScale().timeToCoordinate(pos.entryTime);
                        const x2 = pos.exitTime 
                            ? this.series.chart().timeScale().timeToCoordinate(pos.exitTime)
                            : scope.bitmapSize.width;  // 未平仓到右边界
                        
                        const color = pos.direction === 'long' 
                            ? 'hsla(var(--quantum-growth), 0.08)'   // 多头绿
                            : 'hsla(var(--quantum-loss), 0.08)';    // 空头红
                        
                        ctx.fillStyle = color;
                        ctx.fillRect(x1, 0, x2 - x1, scope.bitmapSize.height);
                    }
                });
            }
        };
    }
}
```

**点击下钻**：
- 点击箭头 → 弹窗显示：时间/价格/数量/方向/盈亏/持仓时长/关联策略
- 点击色块 → 弹窗显示：该次持仓完整信息（入场→出场 + 最大盈利/最大回撤）

### 6.2 事件/因子信号叠加（12 类，修复 B3/B5/B6）

#### 6.2.1 现有 12 类 marker 保留

| feature_id | shape | position | 颜色 | 文本 |
|---|---|---|---|---|
| `ma_cross` | arrowUp/Down | below/aboveBar | 红/绿 | 金叉/死叉 |
| `ma_align` | circle | below/aboveBar | 红/绿 | 多头/空头排列 |
| `volume_spike` | square | aboveBar | 1.5x黄/2x橙/3x红/5x深红 | 放量Nx |
| `consecutive` | square | below/aboveBar | 红/绿 | 子类型原文 |
| `gap` | arrowUp/Down | above/belowBar | 红/绿 | 跳空向上/向下 |
| `rsi_extreme` | circle | below/aboveBar | 红/绿 | RSI超卖/超买 |
| `macd_cross` | arrowUp/Down | below/aboveBar | 红/绿 | MACD金叉/死叉 |
| `kdj_cross` | arrowUp/Down | below/aboveBar | 红/绿 | KDJ金叉/死叉 |
| `limit_move` | square | aboveBar | 红/绿 | 涨停/跌停 |
| `boll_break` | arrowUp/Down | above/belowBar | 红/绿 | 上轨/下轨突破 |
| `ma_penetrate_3` | circle | inBar | 灰 | 一阳穿三线 |
| `breakout_high` | circle | inBar | 灰 | 突破N日新高 |

#### 6.2.2 修复 B6：迁移到 createSeriesMarkers

所有 markers 通过 `useKLineMarkers` 管理，内部使用 `createSeriesMarkers`。

#### 6.2.3 修复 B5：实时信号自动追加

```typescript
// shared/hooks/useKLineMarkers.ts
export function useRealtimeSignalMarker() {
    const { subscribeToAlerts } = useWebSocket();
    
    useEffect(() => {
        const unsubscribe = subscribeToAlerts((alert) => {
            // 不再只入 alertQueue，直接追加到 markers
            useKLineDataStore.getState().appendEventMarker(alert);
            notify.info(`新信号: ${alert.feature_id} @ ${alert.code}`);
        });
        
        return unsubscribe;
    }, []);
}
```

#### 6.2.4 修复 B3：onLocateKLine 真实定位

```typescript
// domains/market-data/components/KLineChartContainer.tsx
function handleLocateKLine(timeKey: string): void {
    const engine = engineRef.current;
    if (!engine) return;
    
    const chart = engine.getChart();
    const timeScale = chart.timeScale();
    
    // 滚动时间轴到 timeKey
    const coordinate = timeScale.timeToCoordinate(timeKey as Time);
    if (coordinate !== null) {
        const visibleRange = timeScale.getVisibleLogicalRange();
        const currentCenter = (visibleRange.from + visibleRange.to) / 2;
        const targetLogical = timeScale.coordinateToLogical(coordinate);
        
        if (targetLogical !== null) {
            const offset = currentCenter - targetLogical;
            timeScale.setVisibleLogicalRange({
                from: visibleRange.from + offset,
                to: visibleRange.to + offset,
            });
        }
    }
    
    // 高亮该 K 线 2 秒
    highlightKLine(timeKey, 2000);
}
```

#### 6.2.5 点击 marker 触发追溯

```typescript
// shared/hooks/useKLineMarkers.ts
export function useMarkerClick() {
    const engine = engineRef.current;
    
    useEffect(() => {
        if (!engine) return;
        
        const unsubscribe = engine.subscribeClick((param) => {
            const marker = findMarkerAtPoint(param.point);
            if (marker) {
                // 触发事件追溯弹窗
                useEventStore.getState().focusEvent(marker.eventData);
            }
        });
        
        return unsubscribe;
    }, []);
}
```

### 6.3 新闻/公告叠加（信息地雷，Q8=B）

#### 6.3.1 视觉设计

```
    K K K K K 📰×3 K K K K K    ← K 线下方新闻图标（橙色，带计数）
```

- 图标：📰 或小红旗，橙色 `#ffb74d`
- 同日多条聚类：图标上显示数字（×3）
- 悬停：显示标题列表浮窗
- 点击：弹出新闻详情浮窗（不跳转独立面板，Q8=B）

#### 6.3.2 实现

**NewsIconPrimitive**（自定义图标，不用 marker）：
```typescript
// domains/market-data/primitives/NewsIconPrimitive.ts
export class NewsIconPrimitive implements ISeriesPrimitive {
    constructor(
        private series: ISeriesApi<CandlestickSeriesOptions>,
        private newsGroups: NewsGroup[]
    ) {}
    
    zOrder(): 'top' | 'bottom' | 'normal' {
        return 'top';  // 画在 K 线之上
    }
    
    paneViews(): IPrimitivePaneView[] {
        return [new NewsIconPaneView(this.series, this.newsGroups)];
    }
}

class NewsIconPaneView implements IPrimitivePaneView {
    renderer(): IPrimitivePaneRenderer {
        return {
            draw: (target: CanvasRenderingTarget2D) => {
                target.useBitmapCoordinateSpace((scope) => {
                    const ctx = scope.context;
                    
                    for (const group of this.newsGroups) {
                        const x = this.series.chart().timeScale().timeToCoordinate(group.time);
                        const lastBar = this.series.dataByIndex(/* last index in group.time */);
                        const y = this.series.priceToCoordinate(lastBar.low) + 20;  // K 线下方 20px
                        
                        // 画图标背景圆
                        ctx.fillStyle = '#ffb74d';
                        ctx.beginPath();
                        ctx.arc(x, y, 10, 0, 2 * Math.PI);
                        ctx.fill();
                        
                        // 画数字
                        ctx.fillStyle = '#fff';
                        ctx.font = 'bold 10px Inter';
                        ctx.textAlign = 'center';
                        ctx.fillText(group.news.length.toString(), x, y + 3);
                    }
                });
            }
        };
    }
    
    // hitTest 实现...
}
```

**悬停标题列表浮窗**：
```typescript
// 监听 crosshair 移动
engine.subscribeCrosshairMove((param) => {
    const hit = newsIconPrimitive.hitTest(param.point.x, param.point.y);
    if (hit) {
        showNewsTooltip(hit.news);  // 显示标题列表
    } else {
        hideNewsTooltip();
    }
});
```

**点击详情浮窗**：
```typescript
engine.subscribeClick((param) => {
    const hit = newsIconPrimitive.hitTest(param.point.x, param.point.y);
    if (hit) {
        showNewsDetailDialog(hit.news[0]);  // 点击第一条，浮窗内可切换
    }
});
```

**新闻详情浮窗内容**：
```
┌──────────────────────────────────────────┐
│  📰 贵州茅台: 3 条相关新闻               │
│  ──────────────────────────────────────  │
│  [1] 茅台发布2026年中报，净利润同比增长15% │
│      来源：上交所公告 · 2026-06-17 18:30  │
│  [2] 茅台获机构调研，关注新品进展          │
│      来源：证券时报 · 2026-06-17 14:20    │
│  [3] 白酒板块走强，茅台领涨                │
│      来源：财联社 · 2026-06-17 10:15      │
│  ──────────────────────────────────────  │
│  [查看原文]  [关闭]                       │
└──────────────────────────────────────────┘
```

#### 6.3.3 后端 API（待接入）

当前 `Announcement` 类型已定义但无 API。本期前端先做 Primitive + 浮窗，后端 API 后续补：
- `GET /api/v1/announcement/{code}` — 获取个股公告/新闻列表
- `GET /api/v1/announcement/{code}/by_date?date=` — 按日期查询
- 数据源：富途公司公告 API + 第三方新闻聚合（后续）

### 6.4 笔记叠加（双向联动，修复 B2）

#### 6.4.1 修复 B2：笔记创建时传 time_key

```typescript
// domains/market-data/components/NotePanel.tsx
const handleCreate = () => {
    const currentDate = useKLineDataStore.getState().getCurrentDate();
    const newNote = noteStorage.saveNote({
        stock_code: currentStock,
        title: '新建笔记',
        content: '',
        time_key: formatYYYYMMDD(currentDate),  // ← 修复：传入当前 K 线日期
        show_on_chart: true,                      // ← 默认显示
        chart_marker: { color: '#9333ea', position: 'aboveBar', shape: 'circle' },
    });
    addNote(newNote);
    setSelectedNoteId(newNote.id);
};
```

**UI 增强**：NotePanel 增加"K 线日期"选择器（默认当前主图可见最后一根 K 线日期）。

#### 6.4.2 双向联动

**K 线 → 笔记列表**（点击 K 线笔记标记定位）：
```typescript
// shared/hooks/useKLineMarkers.ts
export function useNoteMarkers(notes: Note[]) {
    const markers = useMemo(() => {
        return notes
            .filter(n => n.show_on_chart !== false && n.time_key)
            .map(n => ({
                time: n.time_key as Time,
                position: n.chart_marker?.position ?? 'aboveBar',
                color: n.chart_marker?.color ?? '#9333ea',
                shape: n.chart_marker?.shape ?? 'circle',
                text: '📝',
                data: n,  // 附加原始数据
            }));
    }, [notes]);
    
    return markers;
}
```

**点击 marker → 定位笔记列表**：
```typescript
engine.subscribeClick((param) => {
    const marker = findMarkerAtPoint(param.point);
    if (marker && marker.data instanceof Note) {
        // 定位到笔记面板对应条目（高亮 + 滚动）
        const note = marker.data;
        useNoteStore.getState().selectNote(note.id);
        document.getElementById(`note-${note.id}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
});
```

**笔记列表 → K 线**（点击笔记条目跳转 K 线）：
```typescript
// domains/market-data/components/NotePanel.tsx
const handleNoteClick = (note: Note) => {
    useNoteStore.getState().setSelectedNoteId(note.id);
    
    if (note.time_key && note.stock_code === currentStock) {
        // 同股：跳转 K 线到该日期
        scrollToKLineDate(note.time_key);
    } else if (note.stock_code !== currentStock) {
        // 跨股：切换股票后跳转
        useKLineDataStore.getState().setCurrentStock(note.stock_code);
        setTimeout(() => scrollToKLineDate(note.time_key), 500);  // 等 K 线加载
    }
};

function scrollToKLineDate(date: string) {
    const engine = engineRef.current;
    if (!engine) return;
    
    const chart = engine.getChart();
    const timeScale = chart.timeScale();
    const coord = timeScale.timeToCoordinate(date as Time);
    
    if (coord !== null) {
        const range = timeScale.getVisibleLogicalRange();
        const logical = timeScale.coordinateToLogical(coord);
        const offset = (range.from + range.to) / 2 - logical;
        
        timeScale.setVisibleLogicalRange({
            from: range.from + offset,
            to: range.to + offset,
        });
    }
    
    highlightKLine(date, 2000);
}
```

### 6.5 策略回测叠加

#### 6.5.1 三层叠加

```
Pane N+1: 策略净值曲线（归一化，独立 pane）
        ════════════════════════
Pane 0:  主图 K 线
        ╔════════════════╗ ← 持仓色块（背景）
        ║ K K ▲ K K K ▼ K║ ← 信号箭头
        ╚════════════════╝
```

#### 6.5.2 实现

**信号箭头**（通过 `useKLineMarkers`）：
```typescript
// domains/strategy/hooks/useStrategyMarkers.ts
export function useStrategyMarkers(signals: StrategySignal[]) {
    const markers = useMemo(() => {
        return signals.map(s => ({
            time: s.time as Time,
            position: s.action === 'buy' ? 'belowBar' : 'aboveBar',
            color: s.action === 'buy' ? 'hsl(var(--quantum-growth))' : 'hsl(var(--quantum-loss))',
            shape: s.action === 'buy' ? 'arrowUp' : 'arrowDown',
            text: `${s.strategy_name}:${s.action}`,
            data: s,
        }));
    }, [signals]);
    
    return markers;
}
```

**持仓色块**（复用 PositionBandPrimitive）：
```typescript
const strategyPositions = signalsToPositions(signals);  // 信号转持仓区间
const positionPrimitive = new PositionBandPrimitive(mainSeries, strategyPositions);
mainSeries.attachPrimitive(positionPrimitive);
```

**净值曲线（独立 pane）**：
```typescript
// domains/strategy/components/StrategyNetValueChart.tsx
export function StrategyNetValueChart({ equityCurve }: { equityCurve: EquityCurvePoint[] }) {
    const chartRef = useRef<HTMLDivElement>(null);
    const seriesRef = useRef<ISeriesApi<LineSeriesOptions>>();
    
    useEffect(() => {
        if (!chartRef.current) return;
        
        const chart = createChart(chartRef.current, {
            // 配置...
        });
        
        const series = chart.addSeries(LineSeries, {
            color: 'hsl(var(--quantum-purple))',
            lineWidth: 2,
            priceScaleId: 'netvalue',
            lastValueVisible: true,
        }, /* paneIndex */ 1);  // 独立 pane
        
        chart.priceScale('netvalue').applyOptions({
            scaleMargins: { top: 0.1, bottom: 0.1 },
        });
        
        // 归一化到 100 基准
        const base = equityCurve[0]?.equity ?? 1;
        const data = equityCurve.map(p => ({
            time: p.time as Time,
            value: (p.equity / base) * 100,
        }));
        
        series.setData(data);
        seriesRef.current = series;
        
        return () => chart.remove();
    }, [equityCurve]);
    
    return <div ref={chartRef} />;
}
```

**关键约束**：
- 净值曲线**必须独立 pane**，不可叠加主图（量纲不同会压缩价格可视范围）
- 归一化到 100 基准，便于多策略对比
- paneIndex 动态分配（在指标 pane 之后）

#### 6.5.3 回测参数浮窗

点击信号箭头 → 显示：
```
┌──────────────────────────────────────┐
│  MA 交叉策略 · 买入信号              │
│  ──────────────────────────────────  │
│  时间: 2026-06-15                    │
│  价格: 1685.00                       │
│  信号: MA5 上穿 MA10                 │
│  当时因子值:                         │
│    MA5: 1682.30  MA10: 1680.50       │
│    MACD: 12.5/11.8/0.7               │
│  策略参数: fast=5, slow=10, ma_type=EMA │
│  ──────────────────────────────────  │
│  [查看完整回测]  [关闭]              │
└──────────────────────────────────────┘
```

### 6.6 多股票叠加（Q9=B 5只, Q10=A 归一化, Q11=A 切换主图）

#### 6.6.1 修复 B4：启用归一化模式

```typescript
// domains/market-data/components/OverlayStockManager.tsx
export function OverlayStockManager({ 
    overlayStocks, 
    mainStockData 
}: {
    overlayStocks: OverlayStock[];
    mainStockData: KLineDataPoint[];
}) {
    const engine = engineRef.current;
    
    useEffect(() => {
        if (!engine) return;
        
        // 限制最多 5 只（Q9=B）
        const visibleStocks = overlayStocks.slice(0, 5);
        
        // 更新或创建 overlay series
        visibleStocks.forEach((stock, idx) => {
            const series = engine.addOverlaySeries(stock.code, {
                color: OVERLAY_COLOR_PALETTE[idx % 5],
                lineWidth: 2,
                priceScaleId: 'overlay',
            });
            
            // 归一化（Q10=A，修复 B4）
            const data = stock.klineData;
            const basePrice = data[0]?.close ?? 1;  // 基准日 = 可见范围第一根
            const normalizedData = data.map(p => ({
                time: p.time as Time,
                value: ((p.close - basePrice) / basePrice) * 100,  // 百分比
            }));
            
            series.setData(normalizedData);
        });
    }, [overlayStocks, mainStockData]);
    
    return null;  // 纯逻辑组件，无 UI
}
```

#### 6.6.2 chip 交互（Q11=A 切换主图）

```typescript
// domains/market-data/components/OverlayStockChip.tsx
export function OverlayStockChip({ stock, isMain }: { stock: OverlayStock; isMain: boolean }) {
    const handleClick = () => {
        if (isMain) return;  // 主图股不可点击
        
        // 切换为 主图：当前主图股加入叠加，点击股变主图
        const currentMain = useKLineDataStore.getState().currentStock;
        const currentMainInfo = useKLineDataStore.getState().currentStockInfo;
        
        // 当前主图加入叠加
        useKLineDataStore.getState().addOverlayStock({
            code: currentMain,
            name: currentMainInfo?.name,
            color: getNextPaletteColor(),
            mode: 'normalized',
            visible: true,
        });
        
        // 移除被点击股的叠加
        useKLineDataStore.getState().removeOverlayStock(stock.code);
        
        // 切换主图
        useKLineDataStore.getState().setCurrentStock(stock.code);
    };
    
    return (
        <Chip
            label={stock.name}
            color={stock.color}
            onClick={handleClick}
            onDelete={() => useKLineDataStore.getState().removeOverlayStock(stock.code)}
            deleteIcon={<CloseIcon />}
        />
    );
}
```

#### 6.6.3 性能保护

- 叠加股超过 5 只时，显示警告并拒绝添加
- 叠加股数据加载时显示 loading 态
- 使用 `React.memo` 优化 chip 渲染

---

## 7. 模块 D：周期与导航

### 7.1 日 K → 分时跳转（Q12=A）

**触发**：双击日 K 线 → 跳转到分时面板（用 1 分钟数据填充）

**实现**：
```typescript
// domains/market-data/components/KLineChartContainer.tsx
function handleDblClick(param: MouseEventParams) {
    if (!param.time) return;
    
    // 切换到 1 分钟周期
    useKLineDataStore.getState().setPeriod('1m');
    
    // 滚动到对应时间
    setTimeout(() => {
        const engine = engineRef.current;
        if (!engine) return;
        
        const chart = engine.getChart();
        const timeScale = chart.timeScale();
        const coord = timeScale.timeToCoordinate(param.time);
        
        if (coord) {
            const logical = timeScale.coordinateToLogical(coord);
            const range = timeScale.getVisibleLogicalRange();
            const offset = (range.from + range.to) / 2 - logical;
            
            timeScale.setVisibleLogicalRange({
                from: range.from + offset,
                to: range.to + offset,
            });
        }
    }, 500);  // 等 1 分钟数据加载
}
```

### 7.2 周期切换快捷键

| 快捷键 | 周期 |
|---|---|
| `1` + `Enter` | 1 分钟 |
| `5` + `Enter` | 5 分钟 |
| `15` + `Enter` | 15 分钟 |
| `30` + `Enter` | 30 分钟 |
| `60` + `Enter` | 60 分钟 |
| `D` + `Enter` | 日线 |
| `W` + `Enter` | 周线 |
| `M` + `Enter` | 月线 |

**实现**：
```typescript
// domains/market-data/hooks/usePeriodShortcut.ts
export function usePeriodShortcut() {
    useEffect(() => {
        const handleKeyDown = (e: KeyboardEvent) => {
            if (e.target instanceof HTMLInputElement) return;  // 忽略输入框
            
            const periodMap: Record<string, string> = {
                '1': '1m',
                '5': '5m',
                '15': '15m',
                '30': '30m',
                '60': '60m',
                'd': 'day',
                'w': 'week',
                'm': 'month',
            };
            
            if (periodMap[e.key.toLowerCase()]) {
                useKLineDataStore.getState().setPeriod(periodMap[e.key.toLowerCase()]);
            }
        };
        
        window.addEventListener('keydown', handleKeyDown);
        return () => window.removeEventListener('keydown', handleKeyDown);
    }, []);
}
```

---

## 8. 模块 E：架构重构

### 8.1 `KLineChartEngine.tsx` 增强（修复 A1）

当前 `KLineChartEngine.tsx` 已经是纯渲染引擎，需增强以下功能：

| 功能 | 实现方式 |
|---|---|
| 中枢 Primitive 集成 | `setZhongshuData()` / `clearZhongshu()` |
| 持仓色块 Primitive | `addPositionBand()` / `removePositionBand()` |
| 新闻图标 Primitive | `addNewsIcons()` / `removeNewsIcons()` |
| Marker 统一管理 | `setMarkers()` （内部使用 `createSeriesMarkers`） |
| Click 事件 | `subscribeClick()` / `unsubscribeClick()` |
| Crosshair 事件 | `subscribeCrosshairMove()` / `unsubscribeCrosshairMove()` |

**关键设计**：`KLineChartEngine` 不知道 store，所有数据走 props，未来 backtest/factor/strategy 复用同一 Engine。

### 8.2 统一 markers 管理器（修复 A2 + B6）

```typescript
// shared/hooks/useKLineMarkers.ts
import { createSeriesMarkers, type ISeriesMarkersApi } from 'lightweight-charts';
import { useMemo, useEffect, useRef } from 'react';

export function useKLineMarkers(
    series: ISeriesApi<CandlestickSeriesOptions> | null,
    markerProviders: MarkerProvider[]
) {
    const markersApiRef = useRef<ISeriesMarkersApi | null>(null);
    
    // 初始化
    useEffect(() => {
        if (!series) return;
        
        markersApiRef.current = createSeriesMarkers(series, []);
        
        return () => {
            markersApiRef.current?.setMarkers([]);
            markersApiRef.current = null;
        };
    }, [series]);
    
    // 更新 markers
    useEffect(() => {
        if (!markersApiRef.current) return;
        
        // 合并所有 provider 的 markers
        const allMarkers: SeriesMarker<Time>[] = [];
        for (const provider of markerProviders) {
            allMarkers.push(...provider.getMarkers());
        }
        
        // 排序：按 time 升序，同 time 按 priority 升序
        allMarkers.sort((a, b) => {
            if (a.time !== b.time) return a.time < b.time ? -1 : 1;
            const pa = findProviderByMarker(a)?.priority ?? 99;
            const pb = findProviderByMarker(b)?.priority ?? 99;
            return pa - pb;
        });
        
        markersApiRef.current.setMarkers(allMarkers);
    }, [markerProviders]);
}

interface MarkerProvider {
    id: string;
    priority: number;
    getMarkers(): SeriesMarker<Time>[];
    onClick?(time: Time, marker: SeriesMarker<Time>): void;
}
```

**领域 Provider 实现示例**：
```typescript
// domains/portfolio/hooks/useTradeMarkerProvider.ts
export function useTradeMarkerProvider(trades: TradeRecord[]): MarkerProvider {
    const markers = useMemo(() => {
        return trades.map(t => ({
            time: t.time_key as Time,
            position: t.direction === 'buy' ? 'belowBar' : 'aboveBar',
            color: t.direction === 'buy' ? 'hsl(var(--quantum-growth))' : 'hsl(var(--quantum-loss))',
            shape: t.direction === 'buy' ? 'arrowUp' : 'arrowDown',
            text: `${t.direction === 'buy' ? '买' : '卖'} ${formatShares(t.shares)}`,
            data: t,
        }));
    }, [trades]);
    
    return {
        id: 'trade',
        priority: 10,
        getMarkers: () => markers,
        onClick: (time, marker) => {
            showTradeDetail(marker.data);
        },
    };
}
```

### 8.3 主题与颜色集中管理（修复 A3）

使用现有 `shared/store/useThemeStore.ts`，无需新建 `theme/klineTheme.ts`。

**颜色 Token**（已在 `tailwind.config.ts` 定义）：
```typescript
// tailwind.config.ts
export default {
    theme: {
        extend: {
            colors: {
                'quantum-blue': '#00D4FF',
                'quantum-purple': '#9D00FF',
                'quantum-growth': '#ef5350',  // 涨
                'quantum-loss': '#26a69a',    // 跌
                'deep-space': '#0A0E27',
                'deep-space-surface': '#131722',
                'deep-space-border': '#1E222D',
            },
        },
    },
};
```

所有颜色硬编码统一改为从 `useThemeStore` 读取 Tailwind token。

### 8.4 死代码清理（修复 A4）

| 文件/目录 | 状态 | 操作 |
|---|---|---|
| `features/kline/` | 已废弃（V1 风格） | 删除 |
| `PaneManager.tsx` | 已废弃 | 删除 |
| `IndicatorRenderer.tsx` | 已废弃 | 删除 |
| `TimeShareDataProvider.tsx` | 已废弃 | 删除 |
| `TradeMarkers.tsx` | 已迁移到 `useKLineMarkers.ts` | 删除 |
| `StatsOverlay.tsx` | 已迁移到 `KLineChartEngine.tsx` | 删除 |

---

## 9. P0 Bug 修复清单（10 项）

> **注意**：以下基于 v3 代码重新验证，部分 Bug 可能已修复或表现不同。

| # | Bug | 文件位置 | 修复方案 | 状态 |
|---|---|---|---|---|
| B1 | `currentKlineType` 状态管理 | `domains/market-data/store/useKLineDataStore.ts` | 验证并修复状态管理 | 待验证 |
| B2 | `NotePanel` 创建时不传 `time_key` | `domains/market-data/components/NotePanel.tsx` | 传入当前 K 线日期 | 待修复 |
| B3 | `onLocateKLine` 回调未实现 | `domains/market-data/components/KLineChartContainer.tsx` | 实现滚动 + 高亮逻辑 | 待修复 |
| B4 | `OverlayStockState.mode` 写死 `'absolute'` | `domains/market-data/store/useKLineDataStore.ts` | 启用归一化模式 | 待修复 |
| B5 | WebSocket 实时信号不追加到 markers | `shared/hooks/useKLineMarkers.ts` | 实时信号直接追加 | 待修复 |
| B6 | `series.setMarkers()` 已废弃 | `shared/hooks/useKLineMarkers.ts` | 迁移到 `createSeriesMarkers` | 待修复 |
| B7 | `key={independentResults...}` 强刷 chart | `domains/market-data/components/KLineChartArea.tsx` | 使用 `React.memo` + 稳定引用 | 待修复 |
| B8 | IndicatorPopover 颜色/线型选择器无效 | `domains/market-data/components/IndicatorPopover.tsx` | 实现颜色/线型变更逻辑 | 待修复 |
| B9 | HK/US 看到 A 股红涨绿跌 | `domains/market-data/adapters/CandlestickAdapter.ts` | 根据市场切换涨跌色 | 待修复 |
| B10 | 5 处死代码 | 多个位置 | 删除死代码 | 待清理 |

---

## 10. 实施路线图

### Phase 1: 后端缠论引擎（第 8 个领域）
| 步骤 | 任务 | 工期 | 依赖 |
|---|---|---|---|
| 1.1 | 创建 `domains/chanlun/` 领域 | 1 天 | 无 |
| 1.2 | 实现 `BiEngine` + `ZhongshuEngine` | 3 天 | 1.1 |
| 1.3 | 实现 `ChanlunRepository` Protocol + `SqliteChanlunRepository` | 1 天 | 1.1 |
| 1.4 | 实现 FastAPI Router（`/api/v1/chanlun/`） | 1 天 | 1.2, 1.3 |
| 1.5 | 单元测试 | 2 天 | 1.2, 1.3, 1.4 |

### Phase 2: 前端中枢显示
| 步骤 | 任务 | 工期 | 依赖 |
|---|---|---|---|
| 2.1 | 实现 `ZhongshuPrimitive` | 2 天 | 无 |
| 2.2 | 集成到 `KLineChartEngine.tsx` | 1 天 | 2.1 |
| 2.3 | 实现 `ChanlunControlPanel.tsx` | 1 天 | 2.2 |
| 2.4 | 实现中枢详情浮窗 | 1 天 | 2.2 |
| 2.5 | orval 生成前端 hooks | 0.5 天 | Phase 1.4 |

### Phase 3: 十字光标与基础视觉
| 步骤 | 任务 | 工期 | 依赖 |
|---|---|---|---|
| 3.1 | 修改 `KLineChartEngine.tsx` 支持 Magnet 模式 | 0.5 天 | 无 |
| 3.2 | 实现 `OHLCStatusBar` 组件 | 1 天 | 无 |
| 3.3 | 实现 `KLineTooltip` 组件（Shift 触发） | 1 天 | 3.2 |
| 3.4 | 实现 CrosshairLabels 智能避让算法 | 1 天 | 无 |

### Phase 4: 领域叠加交互
| 步骤 | 任务 | 工期 | 依赖 |
|---|---|---|---|
| 4.1 | 实现 `useKLineMarkers.ts` 统一管理器 | 1 天 | 无 |
| 4.2 | 迁移现有 markers 到新管理器（修复 B6） | 1 天 | 4.1 |
| 4.3 | 实现 `PositionBandPrimitive` | 1 天 | 无 |
| 4.4 | 实现 `NewsIconPrimitive` | 1 天 | 无 |
| 4.5 | 修复 B2/B3/B4/B5 | 1 天 | 4.1 |

### Phase 5: 测试与优化
| 步骤 | 任务 | 工期 | 依赖 |
|---|---|---|---|
| 5.1 | 单元测试（后端引擎） | 2 天 | Phase 1 |
| 5.2 | E2E 测试（前端中枢显示） | 2 天 | Phase 2 |
| 5.3 | 性能优化（大数据量） | 1 天 | Phase 1, 2 |
| 5.4 | 文档更新 | 0.5 天 | 全部 |

**总工期估算**：约 4 周

---

## 11. 风险与注意事项

### 11.1 技术风险

| 风险 | 影响 | 缓解措施 |
|---|---|---|
| **缠论计算性能** | 日线→月线全级别递归可能超时 | 分段计算 + 进度回调 + 缓存 |
| **LWC v5.2 hitTest 兼容性** | 中枢点击可能不工作 | 提供 fallback（通过 `subscribeClick` 手动计算） |
| **实时增量更新复杂度** | 增量逻辑可能出错 | 先实现全量更新，增量作为优化 |
| **跨浏览器兼容性** | Canvas 渲染可能不一致 | 使用 LWC 官方示例测试 |

### 11.2 产品风险

| 风险 | 影响 | 缓解措施 |
|---|---|---|
| **缠论学习曲线** | 用户可能不理解中枢 | 提供教程 + 默认关闭中枢显示 |
| **信息密度过高** | 同时显示中枢+笔+线段可能混乱 | 默认只显示中枢，其他可选 |
| **性能感知** | 大数据量时可能卡顿 | 虚拟化 + Web Worker 隔离计算 |

### 11.3 架构风险

| 风险 | 影响 | 缓解措施 |
|---|---|---|
| **与现有代码冲突** | 重构可能引入新 Bug | 逐步迁移 + 保持向后兼容 |
| **状态管理复杂度** | `useKLineDataStore` 可能膨胀 | 按功能拆分 sub-store |
| **Primitive 生命周期** | attach/detach 可能泄漏 | 严格测试 + 使用 WeakRef |

---

## 12. 附录

### 12.1 参考资料

| 资料 | 链接 |
|---|---|
| Lightweight Charts v5 文档 | https://tradingview.github.io/lightweight-charts/ |
| 缠论原文 | https://book.chanlun.org/ |
| chan.py 框架 | https://github.com/chanpy/chan.py |
| TradingView Pine Script 中枢指标 | https://www.tradingview.com/script/ |
| v2 DDD 重构计划 | `docs/API架构升级/后端DDD重构迁移计划-v2.md` |
| V3 SmartWorkspace 设计 | `docs/ui/10_UI线框设计_SmartWorkspace_v3.md` |

### 12.2 相关文档

| 文档 | 位置 |
|---|---|
| 项目总览 | `.trae/rules/00-project-overview.md` |
| 后端开发规范 | `.trae/rules/01-backend-python.md`（包含原 FastAPI 迁移规范） |
| 前端开发规范 | `.trae/rules/02-frontend-react.md` |
| API 设计规范 | `.trae/rules/03-api-design.md` |
| Git 提交规范 | `.trae/rules/04-git-commit.md` |
| 测试规范 | `.trae/rules/06-testing.md` |
| 规则演化 | `.trae/rules/07-rule-evolution.md` |

### 12.3 更新日志

| 版本 | 日期 | 作者 | 变更说明 |
|---|---|---|---|
| v1.0 | 2026-06-17 | AI | 初始版本 |
| v1.1 | 2026-06-17 | AI | 修复架构规范性问题（遵循 v2 DDD + v3 前端规范） |

---

**文档结束**

> **重要提示**：本文档 v1.1 版本已修复 v1.0 中的所有严重架构规范性问题。实施前请务必阅读 `.trae/rules/*.md` 确保遵循项目规范。
