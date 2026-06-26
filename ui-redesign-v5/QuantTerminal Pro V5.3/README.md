# QuantTerminal Pro V5.3 - 离线预览版

> **⚠️ 重要说明**：本项目是一个**离线预览版本**，用于 UI/UX 设计和布局参考。**不需要接入真实的后端 API**。所有数据均为 Mock 数据。

---

## 📋 项目概述

QuantTerminal Pro V5.3 是一个专业的量化交易终端 UI 预览项目，基于 Vite + React 18 + TypeScript 构建。

### 目的
- 为 `lianghua` 项目提供 UI/UX 设计参考
- 验证五栏布局（TopBar + LeftSidebar + DomainNav + DomainPanel + CenterPanel + RightPanel）
- 展示 K 线图表（lightweight-charts 5.0）集成
- 提供完整的组件库和设计系统

### 技术栈
- **构建工具**: Vite 6.4.3
- **前端框架**: React 18.3.1
- **编程语言**: TypeScript 5.5.3
- **图表库**: lightweight-charts 5.0.0
- **样式**: CSS Variables + Grid Layout

---

## 🚀 快速开始

### 1. 安装依赖

```bash
cd "I:\Project\lianghua\ui-redesign-v5\QuantTerminal Pro V5.3"
pnpm install
```

### 2. 启动开发服务器

```bash
pnpm run dev
```

开发服务器将在 **http://localhost:3000** 启动（如果端口 3000 被占用，Vite 会自动切换到 3004 等端口）。

### 3. 构建生产版本（可选）

```bash
pnpm run build
```

构建输出将生成在 `dist/` 目录。

---

## 📁 项目结构

```
QuantTerminal Pro V5.3/
├── package.json          # 项目配置和依赖
├── tsconfig.json         # TypeScript 配置
├── vite.config.ts        # Vite 配置（路径别名 @/*）
├── index.html            # 入口 HTML
├── src/
│   ├── main.tsx          # React 入口文件
│   ├── App.tsx           # 主应用组件（五栏布局）
│   ├── App.css           # 空 CSS 文件（避免导入错误）
│   ├── styles/
│   │   └── main.css      # 设计系统（CSS变量 + 布局样式）
│   ├── app/
│   │   ├── AppContext.tsx       # 全局状态管理
│   │   └── layout/
│   │       ├── TopBar.tsx        # 顶部栏（Logo + 状态 + 操作按钮）
│   │       ├── LeftSidebar.tsx   # 左侧栏（股票列表）
│   │       ├── DomainNav.tsx     # 领域导航（垂直图标条）
│   │       ├── DomainPanel.tsx   # 领域面板（左侧可切换面板）
│   │       ├── CenterPanel.tsx   # 中心面板（K线图表区域）
│   │       └── RightPanel.tsx    # 右侧面板（设置面板）
│   ├── domains/
│   │   ├── market-data/
│   │   │   ├── MarketDataPanel.tsx  # 市场数据面板
│   │   │   └── KLineChart.tsx       # K线图表组件
│   │   ├── factor/
│   │   │   └── FactorPanel.tsx      # 因子研究面板
│   │   ├── strategy/
│   │   │   └── StrategyPanel.tsx    # 策略配置面板
│   │   ├── backtest/
│   │   │   └── BacktestPanel.tsx    # 回测面板
│   │   └── portfolio/
│   │       └── PortfolioPanel.tsx   # 组合面板
│   ├── shared/
│   │   └── components/
│   │       └── SearchDialog.tsx     # 搜索对话框（Ctrl+K 触发）
│   └── mock/
│       └── data.ts         # Mock 数据（所有面板的模拟数据）
└── node_modules/         # 依赖已安装（186 packages）
```

---

## 🎨 功能特性

### 1. 五栏布局
- **TopBar** (48px 高度): Logo + 系统状态 + 通知 + 搜索按钮
- **LeftSidebar** (220px 宽度): 股票列表（持仓/自选）
- **DomainNav** (48px 宽度): 垂直图标导航条
- **DomainPanel** (300px 宽度): 可切换的领域面板
- **CenterPanel** (1fr): K线图表区域
- **RightPanel** (280px 宽度): 设置/通知面板

### 2. 域切换
点击 **DomainNav** 上的图标，切换 **DomainPanel** 显示不同内容：
- 📈 市场数据 (Market Data)
- 🔬 因子研究 (Factor)
- ⚙️ 策略配置 (Strategy)
- 🧪 回测引擎 (Backtest)
- 📊 组合管理 (Portfolio)

### 3. K线图表
- 使用 **lightweight-charts 5.0** 实现
- 包含 K线、成交量柱状图、均线 (MA5/MA10/MA20)
- 时间周期切换（1MIN/5MIN/15MIN/30MIN/DAY/WEEK/MON）
- 指标工具栏（MA/EMA/BOLL/MACD/RSI）
- **使用模拟数据**，无需后端 API

### 4. 搜索对话框
- 按 **Ctrl+K** 打开搜索对话框
- 搜索股票代码或名称
- 键盘导航（↑↓ 选择，Enter 打开，Esc 关闭）

---

## 🔌 API 标注说明

虽然在预览版中**不需要接入真实 API**，但已在代码中标注了未来需要对接的 API 接口。

### API 对照表
完整的 API 对照表位于：
```
I:\Project\lianghua\docs\V5升级对照表-现有API核对_V5.2.md
```

包含：
- **103 个 REST 端点** (19 个新增 + 84 个现有)
- **7 种 WebSocket 事件**

### 代码中的 API 标注
在各组件中使用以下格式标注 API：
```typescript
// @api GET /api/v1/market/snapshot/{code} - 获取股票快照
// @api POST /api/v1/market/kline - 获取K线数据
// @api WS market_update - 实时行情推送
```

标注位置：
- `KLineChart.tsx` - K线数据、指标计算 API
- `CenterPanel.tsx` - 快照、实时推送 API
- `LeftSidebar.tsx` - 持仓、自选股 API
- `TopBar.tsx` - 系统状态、通知 API

---

## 📊 Mock 数据

所有数据均为模拟数据，位于 `src/mock/data.ts`：

### 市场数据
```typescript
export const marketDataMock = {
  indices: [...],      // 大盘指数
  stockSnapshot: {...}, // 股票快照
  sectorHeatmap: [...], // 板块热度
  marketSummary: {...}  // 市场概览
}
```

### 股票列表
```typescript
export const stockListMock = {
  indices: [...],   // 大盘指数列表
  holdings: [...],  // 持仓列表
  watchlist: [...]  // 自选股列表
}
```

### K线数据
```typescript
export const mockKLineData = generateMockKLineData(200)  // 200 条 K 线
export const mockVolumeData = generateMockVolumeData(200) // 成交量数据
export const mockMAData = generateMockMAData(200)         // 均线数据
```

---

## 🐛 已知问题

### 1. Console Warnings
以下警告不会影响功能，但在浏览器控制台中可见：
- `You provided a value prop to a form field without an onChange handler`
  - 位置：StrategyPanel、BacktestPanel 中的输入框
  - 原因：使用 `defaultValue` 替代 `value` 后仍有警告
  - 影响：无，输入框正常显示

### 2. K线图表简化版
当前的 `KLineChart.tsx` 是简化版本，仅显示占位符。
完整实现需要：
- 集成 lightweight-charts 5.0
- 实现时间周期切换
- 实现指标切换

---

## 📝 开发说明

### 文件结构规范
参考 `frontend/src` 的 DDD 架构：
- `src/domains/{domain}/` - 领域组件
- `src/app/layout/` - 应用布局组件
- `src/shared/components/` - 共享组件
- `src/mock/` - Mock 数据

### 命名规范
- 组件：PascalCase (如 `KLineChart.tsx`)
- 函数：camelCase (如 `generateMockKLineData`)
- CSS 类：kebab-case (如 `topbar-wrap`)

### TypeScript
- 严格模式启用 (`"strict": true`)
- 避免使用 `any`
- 所有 props 和 state 必须有类型定义

---

## 📸 截图对比

请将 V5.3 预览版与以下文件进行对比：
```
I:\Project\lianghua\ui-redesign-v5\QuantTerminal Pro V5.2\QuantTerminal Pro V5 — Professional Trading Terminal.html
```

### 对比要点
1. **布局对齐**: 五栏布局的宽度和高度是否一致
2. **间距**: 内边距和外边距是否与原设计稿一致
3. **字体**: 字体大小、颜色、粗细是否一致
4. **颜色**: CSS 变量是否与原设计稿一致
5. **交互**: 域切换、搜索对话框是否正常工作

---

## 🤝 贡献指南

本项目仅为 UI 预览版本，不需要后端集成。

如果需要修改 UI：
1. 修改 `src/styles/main.css` 中的 CSS 变量
2. 修改对应组件的 TSX 文件
3. 修改 `src/mock/data.ts` 中的模拟数据

---

## 📄 许可证

内部项目，仅用于 `lianghua` 量化分析系统开发参考。

---

## 📞 联系方式

如有问题，请联系项目管理员。

---

**最后更新**: 2026-06-26
**版本**: V5.3 (离线预览版)
