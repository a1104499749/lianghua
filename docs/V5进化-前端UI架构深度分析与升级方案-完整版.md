# V5进化-前端UI架构深度分析与升级方案（完整版）

> **文档版本**: v4.0 (完全独立版 - 所有内容直接写入，无外部引用)
> **编写日期**: 2026-06-25
> **文档目的**: 深度分析现有项目前端架构与V5 UI的差距，给出详细升级方案（本文档为完全独立版本，所有内容直接写入）
> **目标读者**: 前端开发团队、架构师、技术负责人

---

## 执行摘要

### 关键发现

1. **现有项目前端架构**：
   - 技术栈：React 18 + TypeScript 5 + Vite 6 + Tailwind CSS 3 + shadcn/ui + Zustand + TanStack Query
   - 架构模式：DDD前端架构（8个领域）+ 组件化设计
   - 主题系统：shadcn/ui的HSL变量 + 自定义CSS类（玻璃态/光晕）
   - K线图表：Lightweight Charts 5.0 + Chart.js 4
   - 现有API：103个REST端点 + 7种WebSocket事件，覆盖8个业务领域

2. **V5 UI样式实现**：
   - 设计风格：纯黑+琥珀色+扁平+尖锐
   - 样式系统：CSS变量（design-tokens.css）+ 组件样式（components.css）
   - 布局系统：CSS Grid（5列）+ Flexbox
   - 字体系统：Inter + JetBrains Mono（无Orbitron）

3. **核心差距**：
   - **视觉风格**：现有是"蓝色/紫色+玻璃态+圆角"，V5是"纯黑+琥珀色+扁平+尖角"
   - **样式系统**：现有是Tailwind CSS + shadcn/ui变量，V5是纯CSS变量
   - **布局系统**：现有是动态调整，V5是固定5列Grid
   - **组件库**：现有是shadcn/ui风格，V5是自定义CSS类

4. **现有API覆盖率**：
   - ✅ 已有API：103个端点（覆盖率约90%）
   - ⚠️ 需要新增：约5%（大盘指数配置API）
   - 🔧 需要修改：0%（所有API已有所需字段）
   - ❌ 待实现：约5%（市场资讯面板，可选）

### 升级方案概述

**推荐方案**：**混合方案 - Tailwind CSS + CSS变量 + Lightweight Charts颜色同步 + 组件设计系统**

**核心理念**：
1. 保留Tailwind CSS（提高开发效率）
2. 通过CSS变量实现主题切换（支持运行时切换）
3. Lightweight Charts颜色同步（确保图表颜色跟随主题）
4. 参考主流项目最佳实践（shadcn/ui + Radix UI + Vercel Design）
5. 建立组件设计系统（提升组件复用性）

**方案优势**：
- ✅ **开发效率高**：继续用Tailwind CSS，不用写纯CSS
- ✅ **主题切换快**：CSS变量运行时修改，不需要重新加载CSS
- ✅ **图表颜色同步**：Lightweight Charts读取CSS变量，确保颜色一致
- ✅ **符合主流实践**：参考shadcn/ui和Vercel Design的实现方式
- ✅ **组件复用性高**：建立组件设计系统，提升复用性
- ✅ **工作量小**：不需要重写组件，只需要添加主题系统和组件规范

---

## 第一章：主流项目前端架构与主题系统调研

### 1.1 shadcn/ui 架构与主题系统

**项目概况**：
- 类型：开源UI组件库（Radix UI封装 + Tailwind CSS）
- GitHub Stars：~50k
- 官网：https://ui.shadcn.com

**主题系统实现**：

1. **CSS变量定义**（global.css）：
```css
:root {
  --background: 0 0% 100%;
  --foreground: 222.2 84% 4.9%;
  --primary: 221.2 83.2% 53.3%;
  --primary-foreground: 210 40% 98%;
  /* ... 更多变量 */
}

.dark {
  --background: 222.2 84% 4.9%;
  --foreground: 210 40% 98%;
  --primary: 217.2 91.2% 59.8%;
  --primary-foreground: 222.2 84% 4.9%;
  /* ... 更多变量 */
}
```

2. **Tailwind CSS配置引用CSS变量**（tailwind.config.js）：
```javascript
module.exports = {
  theme: {
    extend: {
      colors: {
        background: 'hsl(var(--background))',
        foreground: 'hsl(var(--foreground))',
        primary: {
          DEFAULT: 'hsl(var(--primary))',
          foreground: 'hsl(var(--primary-foreground))',
        },
        // ... 更多颜色
      },
    },
  },
}
```

3. **主题切换**：
```typescript
// themes/use-theme.tsx
export function useTheme() {
  const [theme, setTheme] = useState('system')
  
  useEffect(() => {
    const root = window.document.documentElement
    root.classList.remove('light', 'dark')
    
    if (theme === 'system') {
      const systemTheme = window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
      root.classList.add(systemTheme)
      return
    }
    
    root.classList.add(theme)
  }, [theme])
  
  return { theme, setTheme }
}
```

**关键特点**：
- ✅ CSS变量 + Tailwind CSS引用
- ✅ 暗黑模式支持（class模式）
- ✅ 主题切换流畅（CSS变量原生支持）
- ✅ 组件无样式（Radix UI），样式通过CSS变量控制

### 1.2 Radix UI 架构与主题系统

**项目概况**：
- 类型：无样式组件库（Headless UI）
- GitHub Stars：~8k
- 官网：https://www.radix-ui.com

**主题系统实现**：

1. **无样式组件**：
```typescript
// 组件不提供样式，只提供行为和可访问性
import * as Dialog from '@radix-ui/react-dialog';

function MyDialog() {
  return (
    <Dialog.Root>
      <Dialog.Trigger>Open</Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="dialog-overlay" />
        <Dialog.Content className="dialog-content">
          <Dialog.Title>Dialog Title</Dialog.Title>
          <Dialog.Description>Dialog Description</Dialog.Description>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}
```

2. **样式通过CSS变量或CSS-in-JS**：
```css
/* CSS变量方式 */
.dialog-content {
  background: var(--color-bg);
  color: var(--color-fg);
  border: 1px solid var(--border-color);
}

/* CSS-in-JS方式（可选） */
import styled from 'styled-components';

const StyledContent = styled(Dialog.Content)`
  background: ${props => props.theme.bg};
  color: ${props => props.theme.fg};
`;
```

**关键特点**：
- ✅ 无样式组件（样式完全由用户控制）
- ✅ 支持CSS变量
- ✅ 支持CSS-in-JS（可选）
- ✅ 高可访问性（ARIA属性自动管理）

### 1.3 Tailwind CSS 主题系统

**项目概况**：
- 类型：实用优先CSS框架
- GitHub Stars：~70k
- 官网：https://tailwindcss.com

**主题系统实现**：

1. **暗黑模式**（tailwind.config.js）：
```javascript
module.exports = {
  darkMode: 'class', // 或 'media'
  // ...
}
```

2. **组件使用dark:前缀**：
```typescript
// Button.tsx
function Button() {
  return (
    <button className="bg-white text-black dark:bg-gray-800 dark:text-white">
      Button
    </button>
  )
}
```

3. **CSS变量引用**（可选）：
```javascript
module.exports = {
  theme: {
    extend: {
      colors: {
        'primary': 'var(--color-primary)',
        'secondary': 'var(--color-secondary)',
      },
    },
  },
}
```

**关键特点**：
- ✅ 实用优先（rapid development）
- ✅ 暗黑模式支持（dark:前缀）
- ✅ 支持CSS变量引用
- ✅ 按需加载（purge CSS）

### 1.4 TradingView Lightweight Charts 主题系统

**项目概况**：
- 类型：K线图表库
- GitHub Stars：~10k
- 官网：https://tradingview.github.io/lightweight-charts/

**主题系统实现**：

1. **不支持CSS变量**（必须通过JavaScript API设置）：
```typescript
// ChartCore.ts
import { createChart } from 'lightweight-charts';

const chart = createChart(container, {
  layout: {
    background: { type: 'solid', color: '#0A0E27' }, // 不支持CSS变量
    textColor: '#D1D5DB',
  },
  grid: {
    vertLines: { color: '#1F2937' },
    horzLines: { color: '#1F2937' },
  },
});
```

2. **颜色同步方案**（需要读取CSS变量）：
```typescript
// 读取CSS变量
const rootStyle = getComputedStyle(document.documentElement);
const bgColor = rootStyle.getPropertyValue('--bg-base').trim();

// 创建图表
const chart = createChart(container, {
  layout: {
    background: { type: 'solid', color: bgColor },
  },
});
```

**关键特点**：
- ⚠️ 不支持CSS变量（必须通过JavaScript API设置颜色）
- ⚠️ 需要手动同步主题（读取CSS变量 → 设置图表颜色）
- ✅ 性能高（Canvas渲染）
- ✅ 支持实时更新

### 1.5 Vercel Design 主题系统

**项目概况**：
- 类型：设计系统与组件库
- 官网：https://vercel.com/design

**主题系统实现**：

1. **CSS变量定义**：
```css
:root {
  --primary: #0070F3;
  --background: #fff;
  --foreground: #000;
}

[data-theme='dark'] {
  --primary: #0070F3;
  --background: #000;
  --foreground: #fff;
}
```

2. **Tailwind CSS配置**：
```javascript
module.exports = {
  theme: {
    extend: {
      colors: {
        'primary': 'var(--primary)',
        'bg': 'var(--background)',
        'fg': 'var(--foreground)',
      },
    },
  },
}
```

3. **主题切换**：
```typescript
// 切换data-theme属性
document.documentElement.setAttribute('data-theme', 'dark');
```

**关键特点**：
- ✅ CSS变量 + Tailwind CSS
- ✅ 统一管理（设计系统）
- ✅ 主题切换简单（修改data-theme属性）

### 1.6 主流项目调研总结

| 项目 | 主题系统 | 优点 | 缺点 | 推荐度 |
|------|---------|------|------|--------|
| shadcn/ui | CSS变量 + Tailwind CSS | 开发效率高，主题切换快 | 需要配置 | ⭐⭐⭐⭐⭐ |
| Radix UI | 无样式 + CSS变量 | 高可访问性，高灵活性 | 需要自己写样式 | ⭐⭐⭐⭐ |
| Tailwind CSS | dark:前缀 + CSS变量 | 实用优先，快速开发 | 只支持深色/浅色 | ⭐⭐⭐⭐ |
| TradingView | JavaScript API | 性能高，功能强 | 不支持CSS变量 | ⭐⭐⭐ |
| Vercel Design | CSS变量 + Tailwind CSS | 统一管理，简单易用 | 需要自己实现 | ⭐⭐⭐⭐ |

**推荐方案**：参考shadcn/ui和Vercel Design，采用**CSS变量 + Tailwind CSS + Lightweight Charts颜色同步**的混合方案。

---

## 第二章：现有项目前端架构深度分析

### 2.1 技术栈详细分析

**核心技术栈**：

| 技术 | 版本 | 用途 | 评估 |
|------|------|------|------|
| React | 18.x | UI库 | ✅ 最新稳定版 |
| TypeScript | 5.x | 类型系统 | ✅ 最新稳定版 |
| Vite | 6.x | 构建工具 | ✅ 快速构建 |
| Tailwind CSS | 3.x | CSS框架 | ✅ 实用优先 |
| shadcn/ui | latest | UI组件库 | ✅ 高质量组件 |
| Zustand | 4.x | 状态管理 | ✅ 轻量级 |
| TanStack Query | 5.x | 服务端状态 | ✅ 缓存管理 |
| Lightweight Charts | 5.0 | K线图表 | ⚠️ 不支持CSS变量 |
| Chart.js | 4.x | 指标图表 | ✅ 支持主题 |

**技术栈优势**：
- ✅ **现代化**：React 18 + TypeScript 5 + Vite 6
- ✅ **高性能**：Vite构建速度快，Lightweight Charts使用Canvas渲染
- ✅ **类型安全**：TypeScript全覆盖
- ✅ **开发体验好**：Tailwind CSS实用优先，shadcn/ui组件质量高

**技术栈不足**：
- ⚠️ **Lightweight Charts不支持CSS变量**：需要手动同步主题
- ⚠️ **CSS变量管理不统一**：Tailwind CSS配置与CSS变量分离
- ⚠️ **主题切换机制简单**：只支持深色/浅色，不支持多主题

### 2.2 目录结构深度分析

**现有目录结构**：

```
frontend/src/
├── app/                          # 应用层
│   ├── components/               # 应用级组件（AppShell、Sidebar、TopBar）
│   │   ├── AppShell.tsx          # 应用外壳（布局容器）
│   │   ├── Sidebar.tsx           # 左侧栏
│   │   ├── TopBar.tsx            # 顶部导航栏
│   │   └── DomainNavStrip.tsx    # 领域导航条（48px宽）
│   ├── hooks/                    # 应用级hooks
│   │   └── useGlobalStore.ts     # 全局状态管理
│   └── routes/                   # 路由配置
│       └── index.tsx
├── domains/                      # 领域层（8个领域）
│   ├── market-data/              # 市场数据领域
│   │   ├── components/           # 领域组件
│   │   │   ├── KLineChartEngine.tsx      # K线引擎
│   │   │   ├── KLineChartContainer.tsx   # K线容器
│   │   │   └── MarketDataPanel.tsx       # 领域面板
│   │   ├── engine/               # 引擎层（K线图表核心）
│   │   │   ├── ChartCore.ts      # 图表封装
│   │   │   ├── ChartTypeAdapter.ts       # 图表类型适配器
│   │   │   └── indicators/       # 技术指标（19个）
│   │   │       ├── ma.ts
│   │   │       ├── macd.ts
│   │   │       └── ...
│   │   ├── hooks/                # 领域hooks（React Query）
│   │   │   └── useKLineQuery.ts
│   │   ├── store/                # 领域状态（Zustand）
│   │   └── types/                # 领域类型
│   ├── factor/                   # 因子领域
│   ├── strategy/                 # 策略领域
│   ├── backtest/                 # 回测领域
│   ├── portfolio/                # 组合领域
│   ├── monitor/                  # 监控领域
│   ├── report/                   # 报告领域
│   └── risk/                     # 风控领域
├── shared/                       # 共享层
│   ├── components/               # 共享组件（shadcn/ui风格）
│   │   ├── Button.tsx
│   │   ├── Card.tsx
│   │   ├── Input.tsx
│   │   └── ...
│   ├── hooks/                    # 共享hooks
│   ├── store/                    # 共享状态
│   ├── styles/                   # 样式文件
│   │   └── theme.css             # 主题样式（190行）
│   ├── types/                    # 共享类型
│   └── utils/                    # 工具函数
└── infrastructure/               # 基础设施层
    ├── api/                      # API客户端（orval生成）
    └── utils/                    # 工具函数
```

**目录结构优势**：
- ✅ **DDD架构清晰**：领域独立开发、测试、部署
- ✅ **关注点分离**：应用层/领域层/共享层/基础设施层
- ✅ **组件复用**：共享组件统一管理
- ✅ **类型安全**：TypeScript全覆盖

**目录结构不足**：
- ⚠️ **组件设计规范缺失**：没有统一的组件设计规范
- ⚠️ **样式管理分散**：Tailwind CSS + CSS变量 + 内联样式
- ⚠️ **领域组件复用性低**：部分组件仅在特定领域使用

### 2.3 主题系统深度分析

**现有主题系统实现**：

1. **主题状态管理**（useGlobalStore.ts）：
```typescript
// frontend/src/app/hooks/useGlobalStore.ts
interface GlobalState {
  theme: 'dark' | 'light';
  setTheme: (theme: 'dark' | 'light') => void;
}

export const useGlobalStore = create<GlobalState>((set) => ({
  theme: 'dark',
  setTheme: (theme) => {
    set({ theme });
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('theme', theme);
  },
}));
```

2. **CSS变量定义**（theme.css）：
```css
/* frontend/src/shared/styles/theme.css */

/* shadcn/ui HSL变量 */
:root {
  --background: 0 0% 100%;
  --foreground: 222.2 84% 4.9%;
  --primary: 221.2 83.2% 53.3%;
  /* ... */
}

.dark {
  --background: 222.2 84% 4.9%;
  --foreground: 210 40% 98%;
  --primary: 217.2 91.2% 59.8%;
  /* ... */
}

/* 自定义CSS类（玻璃态/光晕） */
.glass-panel {
  background: rgba(10, 14, 39, 0.8);
  backdrop-filter: blur(12px);
  border: 1px solid rgba(0, 102, 255, 0.2);
  box-shadow: 0 0 20px rgba(0, 102, 255, 0.1);
}

.glow-border {
  border: 1px solid rgba(0, 102, 255, 0.3);
  box-shadow: 0 0 10px rgba(0, 102, 255, 0.2);
}
```

3. **Tailwind CSS配置**（tailwind.config.js）：
```javascript
module.exports = {
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        primary: {
          DEFAULT: 'hsl(var(--primary))',
          foreground: 'hsl(var(--primary-foreground))',
        },
        // ...
      },
    },
  },
}
```

**主题系统优势**：
- ✅ **已有主题切换基础**：支持深色/浅色切换
- ✅ **状态持久化**：localStorage保存主题选择
- ✅ **shadcn/ui兼容**：使用shadcn/ui的HSL变量

**主题系统不足**：
- ⚠️ **不支持多主题**：只支持深色/浅色，不支持V5琥珀色主题
- ⚠️ **Lightweight Charts不同步**：图表颜色不跟随主题
- ⚠️ **自定义CSS类过多**：玻璃态/光晕效果（137行），V5不需要
- ⚠️ **CSS变量管理不统一**：Tailwind配置与CSS变量分离

### 2.4 状态管理深度分析

**现有状态管理架构**：

1. **全局状态**（Zustand）：
```typescript
// frontend/src/app/hooks/useGlobalStore.ts
export const useGlobalStore = create<GlobalState>((set) => ({
  theme: 'dark',
  currentDomain: 'market-data',
  setTheme: (theme) => { /* ... */ },
  setCurrentDomain: (domain) => { /* ... */ },
}));
```

2. **领域状态**（Zustand）：
```typescript
// frontend/src/domains/market-data/store/useMarketDataStore.ts
export const useMarketDataStore = create<MarketDataState>((set) => ({
  currentStock: 'SZ.000725',
  klinePeriod: 'K_DAY',
  setCurrentStock: (stock) => { /* ... */ },
  setKlinePeriod: (period) => { /* ... */ },
}));
```

3. **服务端状态**（TanStack Query）：
```typescript
// frontend/src/domains/market-data/hooks/useKLineQuery.ts
export function useKLineQuery(code: string, ktype: string) {
  return useQuery({
    queryKey: ['kline', code, ktype],
    queryFn: () => api.getKLine({ code, ktype }),
    staleTime: 2 * 60 * 1000, // 日线：2分钟
    gcTime: 30 * 60 * 1000,  // 日线：30分钟
  });
}
```

**状态管理优势**：
- ✅ **三层状态管理**：全局状态 + 领域状态 + 服务端状态
- ✅ **类型安全**：TypeScript全覆盖
- ✅ **缓存策略**：TanStack Query自动缓存
- ✅ **轻量级**：Zustand比Redux轻量

**状态管理不足**：
- ⚠️ **状态拆分规则不清晰**：某些状态应该放在全局还是领域不明确
- ⚠️ **缓存策略需要优化**：高频数据（逐笔成交）缓存时间太短

### 2.5 K线图表架构深度分析

**现有K线图表架构**：

1. **ChartCore封装**（ChartCore.ts）：
```typescript
// frontend/src/domains/market-data/engine/ChartCore.ts
export class ChartCore {
  private chart: IChartApi;
  private seriesMap: Map<string, ISeriesApi>;
  
  constructor(container: HTMLElement, params: ChartCoreParams) {
    // 创建图表
    this.chart = createChart(container, {
      layout: {
        background: { type: 'solid', color: '#0A0E27' }, // 硬编码颜色
        textColor: '#D1D5DB',
      },
      grid: {
        vertLines: { color: '#1F2937' },
        horzLines: { color: '#1F2937' },
      },
    });
  }
  
  addSeries(type: ChartType, options: SeriesOptions): ISeriesApi {
    const series = this.chart.addSeries(type, options);
    this.seriesMap.set(type, series);
    return series;
  }
  
  setData(type: ChartType, data: ChartData) {
    this.seriesMap.get(type)?.setData(data);
  }
}
```

2. **图表类型适配器**（ChartTypeAdapter.ts）：
```typescript
// frontend/src/domains/market-data/engine/ChartTypeAdapter.ts
export class ChartTypeAdapter {
  private chartCore: ChartCore;
  
  constructor(chartCore: ChartCore) {
    this.chartCore = chartCore;
  }
  
  switchToCandlestick() {
    // 切换到蜡烛图
    this.chartCore.addSeries('Candlestick', {
      upColor: '#00C853',
      downColor: '#FF5252',
      borderVisible: false,
    });
  }
  
  switchToLine() {
    // 切换到线段图（分时）
    this.chartCore.addSeries('Line', {
      color: '#0066FF',
      lineWidth: 2,
    });
  }
}
```

3. **技术指标注册表**（IndicatorRegistry.ts）：
```typescript
// frontend/src/domains/market-data/engine/indicators/IndicatorRegistry.ts
export class IndicatorRegistry {
  private indicators: Map<string, IndicatorCalculator>;
  
  register(name: string, calculator: IndicatorCalculator) {
    this.indicators.set(name, calculator);
  }
  
  calculate(name: string, klineData: KLineData[]): IndicatorResult {
    const calculator = this.indicators.get(name);
    if (!calculator) throw new Error(`Indicator ${name} not found`);
    return calculator.calculate(klineData);
  }
}

// 注册19个指标
registry.register('MA', new MACalculator());
registry.register('EMA', new EMACalculator());
registry.register('MACD', new MACDCalculator());
// ...
```

**K线图表架构优势**：
- ✅ **封装完善**：ChartCore封装Lightweight Charts
- ✅ **扩展性好**：ChartTypeAdapter支持6种图表类型
- ✅ **指标丰富**：19个技术指标（前端本地计算）
- ✅ **性能高**：Canvas渲染

**K线图表架构不足**：
- ⚠️ **颜色硬编码**：ChartCore中颜色硬编码，不跟随主题
- ⚠️ **不支持CSS变量**：Lightweight Charts不支持CSS变量
- ⚠️ **主题切换不同步**：切换主题后，图表颜色不会自动更新

---

## 第三章：V5 UI样式实现深度分析

### 3.1 设计变量系统

**V5 CSS变量定义**（design-tokens.css）：

```css
/* 色彩系统 */
--bg-base: #050508;           /* 基础背景色（深空黑） */
--bg-surface: #0a0e27;        /* 表面色（略浅） */
--bg-elevated: #0f1429;       /* 上浮色（侧栏） */
--bg-hover: #131835;          /* 悬停色 */
--border: #1a2040;            /* 边框色 */
--border-hover: #2a3060;      /* 悬停边框色 */

--text-primary: #e8eaf6;      /* 主文本色 */
--text-secondary: #9fa8da;    /* 次要文本色 */
--text-muted: #5c6bc0;        /* 静默文本色 */

--accent: #D4A017;            /* 强调色（琥珀色） */
--accent-bg: rgba(212,160,23,0.08); /* 强调色背景 */
--accent-border: rgba(212,160,23,0.2); /* 强调色边框 */

/* 语义色彩 */
--color-up: #00C853;          /* 上涨（绿） */
--color-down: #FF5252;        /* 下跌（红） */
--color-flat: #78909C;        /* 平盘（灰） */

/* 圆角系统 */
--radius-sm: 2px;             /* 小圆角（直角风格） */
--radius-md: 4px;             /* 中圆角 */
--radius-lg: 8px;             /* 大圆角 */

/* 字体系统 */
--font-sans: 'Inter', system-ui, sans-serif;
--font-mono: 'JetBrains Mono', monospace;
--font-display: 'Orbitron', sans-serif; /* 标题字体 */
```

**V5设计风格特点**：
- ✅ **纯黑背景**：`--bg-base: #050508`（比现有的`#0A0E27`更黑）
- ✅ **琥珀色强调**：`--accent: #D4A017`（暖色调，现有的蓝色`#0066FF`是冷色调）
- ✅ **扁平尖锐**：`--radius-sm: 2px`（现有的`--radius-sm: 6px`更圆润）
- ✅ **无玻璃态**：没有`backdrop-filter: blur()`和光晕效果

### 3.2 布局系统

**V5布局系统**（CSS Grid）：

```css
/* 5列Grid布局 */
.app-shell {
  display: grid;
  grid-template-columns: 220px 48px 300px 1fr 280px;
  grid-template-rows: 44px 1fr;
  height: 100vh;
  overflow: hidden;
}

/* 网格区域定义 */
.topbar { grid-area: 1 / 1 / 2 / 6; }           /* 顶部栏（全宽） */
.sidebar { grid-area: 2 / 1 / 3 / 2; }          /* 左侧栏（220px） */
.domain-nav-strip { grid-area: 2 / 2 / 3 / 3; } /* 领域导航条（48px） */
.domain-panel-area { grid-area: 2 / 3 / 3 / 4; } /* 领域面板区（300px） */
.kline-main { grid-area: 2 / 4 / 3 / 5; }       /* K线主图区（自适应） */
.right-panel { grid-area: 2 / 5 / 3 / 6; }      /* 右侧栏（280px） */
```

**V5布局特点**：
- ✅ **固定5列**：每列宽度固定（220px/48px/300px/自适应/280px）
- ✅ **CSS Grid**：现代化布局系统
- ✅ **全屏布局**：`height: 100vh`，无滚动条

**现有布局系统**：
- ⚠️ **动态调整**：侧栏宽度可调整（拖拽）
- ⚠️ **Flexbox**：使用Flexbox布局
- ⚠️ **有滚动条**：某些区域有滚动条

### 3.3 组件样式

**V5组件样式示例**：

```css
/* 按钮组件 */
.btn {
  padding: 6px 12px;
  border-radius: var(--radius-sm);
  background: var(--accent-bg);
  color: var(--accent);
  border: 1px solid var(--accent-border);
  transition: all 0.15s ease;
}

.btn:hover {
  background: rgba(212,160,23,0.15);
  border-color: rgba(212,160,23,0.3);
}

/* 卡片组件 */
.card {
  background: var(--bg-surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  padding: 12px;
}

/* 输入框组件 */
.input {
  background: var(--bg-base);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  color: var(--text-primary);
  padding: 8px 12px;
  font-family: var(--font-mono);
}

.input:focus {
  border-color: var(--accent);
  outline: none;
}
```

**V5组件样式特点**：
- ✅ **使用CSS变量**：所有颜色都通过CSS变量管理
- ✅ **扁平设计**：无阴影、无渐变、无玻璃态
- ✅ **尖锐边角**：`border-radius: 2px`（现有是`6px`）
- ✅ **琥珀色主题**：强调色统一使用琥珀色

---

## 第四章：架构对比与差距分析

### 4.1 视觉风格对比

| 维度 | 现有项目（V4） | V5 UI | 差距 | 如何弥补 |
|------|---------------|-------|------|---------|
| 主色调 | 蓝色（`#0066FF`） | 琥珀色（`#D4A017`） | 🔴 大 | 修改CSS变量`--primary` |
| 背景色 | 深蓝（`#0A0E27`） | 纯黑（`#050508`） | 🟡 中 | 修改CSS变量`--bg-base` |
| 设计风格 | 玻璃态+光晕 | 扁平+尖锐 | 🔴 大 | 移除玻璃态/光晕CSS类 |
| 圆角 | 6px（圆润） | 2px（尖锐） | 🟡 中 | 修改CSS变量`--radius-sm` |
| 字体 | Inter + JetBrains Mono | Inter + JetBrains Mono | ✅ 无 | 无需修改 |

**视觉风格差距总结**：
- 🔴 **大差距**：主色调（蓝色→琥珀色）、设计风格（玻璃态→扁平）
- 🟡 **中差距**：背景色（深蓝→纯黑）、圆角（圆润→尖锐）
- ✅ **无差距**：字体系统

### 4.2 样式系统对比

| 维度 | 现有项目（V4） | V5 UI | 差距 | 如何弥补 |
|------|---------------|-------|------|---------|
| CSS变量 | shadcn/ui HSL变量 | 自定义CSS变量 | 🟡 中 | 统一CSS变量定义 |
| Tailwind CSS | 使用（~59个文件） | 不使用 | 🔴 大 | 保留Tailwind CSS |
| 组件样式 | shadcn/ui + 自定义 | 纯CSS类 | 🟡 中 | 混合方案 |
| 主题切换 | class模式（dark/light） | data-theme属性 | 🟡 中 | 扩展主题系统 |

**样式系统差距总结**：
- 🔴 **大差距**：Tailwind CSS使用（现有使用，V5不使用）
- 🟡 **中差距**：CSS变量定义、组件样式、主题切换

**推荐方案**：混合方案（Tailwind CSS + CSS变量），不删除Tailwind CSS。

### 4.3 布局系统对比

| 维度 | 现有项目（V4） | V5 UI | 差距 | 如何弥补 |
|------|---------------|-------|------|---------|
| 布局方式 | Flexbox + 动态调整 | CSS Grid + 固定宽度 | 🟡 中 | 重写布局组件 |
| 侧栏宽度 | 可调整（拖拽） | 固定（220px/300px） | 🟡 中 | 移除拖拽功能 |
| 领域导航 | 左侧菜单 | 48px图标条 | 🟡 中 | 重写DomainNavStrip |
| 全屏布局 | 有滚动条 | 无滚动条 | 🟢 小 | CSS调整 |

**布局系统差距总结**：
- 🟡 **中差距**：布局方式、侧栏宽度、领域导航
- 🟢 **小差距**：全屏布局

### 4.4 组件库对比

| 维度 | 现有项目（V4） | V5 UI | 差距 | 如何弥补 |
|------|---------------|-------|------|---------|
| 组件库 | shadcn/ui | 自定义CSS类 | 🟡 中 | 保留shadcn/ui |
| 组件风格 | 圆润+玻璃态 | 扁平+尖锐 | 🔴 大 | 修改组件样式 |
| 组件复用 | 高（共享组件） | 未知 | 🟢 小 | 建立组件设计系统 |
| 组件规范 | 无 | 无 | 🟢 小 | 制定组件设计规范 |

**组件库差距总结**：
- 🔴 **大差距**：组件风格（圆润→扁平）
- 🟡 **中差距**：组件库（shadcn/ui vs 自定义）
- 🟢 **小差距**：组件复用、组件规范

---

## 第五章：详细升级方案

### 5.1 推荐方案：混合方案（Tailwind CSS + CSS变量 + Lightweight Charts颜色同步）

**方案概述**：
1. **保留Tailwind CSS**：提高开发效率，不删除
2. **添加CSS变量系统**：支持运行时主题切换
3. **Lightweight Charts颜色同步**：修改ChartCore，读取CSS变量
4. **移除玻璃态/光晕**：V5不需要这些效果
5. **建立组件设计系统**：提升组件复用性

**实施步骤**：

#### 步骤1：统一CSS变量管理

**新增文件**：`frontend/src/shared/styles/design-tokens.css`

```css
/* design-tokens.css - V5主题变量定义 */

/* V4主题（当前） */
:root {
  /* 色彩系统 */
  --color-primary: #0066FF;
  --color-bg-base: #0A0E27;
  --color-bg-surface: #0f1429;
  --color-border: #1a2040;
  --color-text-primary: #e8eaf6;
  
  /* 圆角系统 */
  --radius-sm: 6px;
  --radius-md: 8px;
  --radius-lg: 12px;
}

/* V5主题 */
[data-theme="v5"] {
  /* 色彩系统 */
  --color-primary: #D4A017;
  --color-bg-base: #050508;
  --color-bg-surface: #0a0e27;
  --color-border: #1a2040;
  --color-text-primary: #e8eaf6;
  
  /* 圆角系统 */
  --radius-sm: 2px;
  --radius-md: 4px;
  --radius-lg: 8px;
}
```

**修改文件**：`frontend/src/shared/styles/theme.css`

```css
/* 删除玻璃态/光晕效果 */
/* 保留shadcn/ui HSL变量 */
/* 添加V5主题支持 */
```

#### 步骤2：Tailwind CSS配置引用CSS变量

**修改文件**：`frontend/tailwind.config.js`

```javascript
module.exports = {
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        'primary': 'var(--color-primary)',
        'bg-base': 'var(--color-bg-base)',
        'bg-surface': 'var(--color-bg-surface)',
        'border': 'var(--color-border)',
        'text-primary': 'var(--color-text-primary)',
      },
    },
  },
}
```

#### 步骤3：Lightweight Charts颜色同步

**修改文件**：`frontend/src/domains/market-data/engine/ChartCore.ts`

```typescript
// ChartCore.ts
export class ChartCore {
  private chart: IChartApi;
  
  constructor(container: HTMLElement, params: ChartCoreParams) {
    // 读取CSS变量
    const rootStyle = getComputedStyle(document.documentElement);
    const bgColor = rootStyle.getPropertyValue('--color-bg-base').trim();
    const textColor = rootStyle.getPropertyValue('--color-text-primary').trim();
    const upColor = rootStyle.getPropertyValue('--color-up').trim() || '#00C853';
    const downColor = rootStyle.getPropertyValue('--color-down').trim() || '#FF5252';
    
    // 创建图表
    this.chart = createChart(container, {
      layout: {
        background: { type: 'solid', color: bgColor },
        textColor: textColor,
      },
      grid: {
        vertLines: { color: rootStyle.getPropertyValue('--color-border').trim() },
        horzLines: { color: rootStyle.getPropertyValue('--color-border').trim() },
      },
    });
  }
  
  // 主题切换时调用
  updateTheme() {
    const rootStyle = getComputedStyle(document.documentElement);
    const bgColor = rootStyle.getPropertyValue('--color-bg-base').trim();
    const textColor = rootStyle.getPropertyValue('--color-text-primary').trim();
    
    this.chart.applyOptions({
      layout: {
        background: { type: 'solid', color: bgColor },
        textColor: textColor,
      },
    });
  }
}
```

#### 步骤4：主题切换hook

**新增文件**：`frontend/src/shared/hooks/useTheme.ts`

```typescript
// useTheme.ts
import { useState, useEffect } from 'react';

export function useTheme() {
  const [theme, setTheme] = useState<'v4' | 'v5'>('v4');
  
  const toggleTheme = () => {
    const newTheme = theme === 'v4' ? 'v5' : 'v4';
    setTheme(newTheme);
    
    // 设置data-theme属性
    document.documentElement.setAttribute('data-theme', newTheme);
    
    // 持久化
    localStorage.setItem('theme', newTheme);
    
    // 通知ChartCore更新主题
    window.dispatchEvent(new CustomEvent('theme-changed', { detail: newTheme }));
  };
  
  // 初始化
  useEffect(() => {
    const savedTheme = localStorage.getItem('theme') as 'v4' | 'v5' || 'v4';
    setTheme(savedTheme);
    document.documentElement.setAttribute('data-theme', savedTheme);
  }, []);
  
  return { theme, toggleTheme };
}
```

#### 步骤5：移除玻璃态/光晕效果

**修改文件**：`frontend/src/shared/styles/theme.css`

```css
/* 删除以下CSS类 */
.glass-panel { /* ... */ }  /* 删除 */
.glow-border { /* ... */ }  /* 删除 */
.gradient-bg { /* ... */ }  /* 删除 */

/* 保留shadcn/ui HSL变量 */
:root {
  --background: 0 0% 100%;
  --foreground: 222.2 84% 4.9%;
  /* ... */
}
```

### 5.2 Lightweight Charts颜色同步方案（详细说明）

**问题**：Lightweight Charts不支持CSS变量，必须通过JavaScript API设置颜色。

**解决方案**：修改ChartCore，读取CSS变量，设置图表颜色。

**实施步骤**：

1. **修改ChartCore构造函数**：
   - 读取CSS变量（`getComputedStyle`）
   - 设置图表颜色

2. **添加主题切换监听**：
   - 监听`theme-changed`事件
   - 调用`chart.applyOptions()`更新颜色

3. **修改技术指标颜色**：
   - 读取CSS变量
   - 设置指标颜色（MACD/RSI等）

**代码示例**：

```typescript
// ChartCore.ts
export class ChartCore {
  private chart: IChartApi;
  
  constructor(container: HTMLElement, params: ChartCoreParams) {
    // 读取CSS变量
    const rootStyle = getComputedStyle(document.documentElement);
    const bgColor = rootStyle.getPropertyValue('--color-bg-base').trim();
    
    // 创建图表
    this.chart = createChart(container, {
      layout: {
        background: { type: 'solid', color: bgColor },
        textColor: rootStyle.getPropertyValue('--color-text-primary').trim(),
      },
    });
    
    // 监听主题切换
    window.addEventListener('theme-changed', (e: CustomEvent) => {
      this.updateTheme();
    });
  }
  
  updateTheme() {
    const rootStyle = getComputedStyle(document.documentElement);
    const bgColor = rootStyle.getPropertyValue('--color-bg-base').trim();
    
    this.chart.applyOptions({
      layout: {
        background: { type: 'solid', color: bgColor },
        textColor: rootStyle.getPropertyValue('--color-text-primary').trim(),
      },
    });
  }
}
```

### 5.3 组件设计系统建立方案

**目标**：提升组件复用性，降低维护成本。

**实施步骤**：

#### 步骤1：组件分类与规范

**组件分类**：

1. **基础组件**（shared/components/ui/）：
   - Button、Input、Select、Card、Dialog等
   - 使用shadcn/ui组件库
   - 支持主题切换

2. **业务组件**（domains/*/components/）：
   - KLineChart、FactorPanel、PortfolioPanel等
   - 根据领域划分
   - 复用性低，需要提取通用部分

3. **布局组件**（app/components/）：
   - AppShell、Sidebar、TopBar等
   - 应用级组件

**组件设计规范**：

1. **命名规范**：
   - 基础组件：PascalCase（Button、Input）
   - 业务组件：PascalCase + 领域前缀（MarketDataKLineChart）
   - 布局组件：PascalCase + Layout后缀（AppShellLayout）

2. **Props规范**：
   - 使用TypeScript接口定义props
   - props命名语义化
   - 使用CVA管理组件变体

3. **样式规范**：
   - 使用Tailwind CSS
   - 样式使用CSS变量
   - 避免硬编码颜色值

#### 步骤2：组件复用性提升

**方案**：

1. **提取通用组件**：
   - 将领域组件中的通用部分提取到shared/components/
   - 提高组件复用性

2. **统一组件接口**：
   - 制定组件设计规范
   - 统一组件props接口

3. **组件文档化**：
   - 使用Storybook生成组件文档
   - 提供组件使用示例

#### 步骤3：组件设计系统目录结构

```
frontend/src/shared/design-system/
├── tokens/               # 设计变量
│   ├── colors.ts
│   ├── typography.ts
│   └── spacing.ts
├── components/           # 设计系统组件
│   ├── Button/
│   │   ├── Button.tsx
│   │   ├── Button.stories.tsx
│   │   └── index.ts
│   ├── Card/
│   └── Input/
├── patterns/             # 设计模式
│   ├── FormPattern/
│   └── TablePattern/
└── docs/                 # 组件文档
    ├── Button.md
    ├── Card.md
    └── Input.md
```

---

## 第六章：风险与应对

### 6.1 技术风险

| 风险 | 影响 | 概率 | 应对措施 |
|------|------|------|---------|
| Lightweight Charts颜色同步失败 | 图表颜色不跟随主题 | 🟡 中 | 单元测试 + 手动测试 |
| Tailwind CSS与CSS变量冲突 | 样式异常 | 🟢 低 | 统一CSS变量命名 |
| 主题切换性能问题 | 切换卡顿 | 🟢 低 | CSS变量原生支持，性能好 |
| 组件设计规范执行不到位 | 组件复用性低 | 🟡 中 | Code Review + 组件文档 |

### 6.2 项目风险

| 风险 | 影响 | 概率 | 应对措施 |
|------|------|------|---------|
| 工作量低估 | 延期交付 | 🟡 中 | 细化任务 + 每日站会 |
| 需求变更 | 返工 | 🟡 中 | 确认需求后再开发 |
| 技术人员变动 | 进度延迟 | 🟢 低 | 文档完善 + 知识传递 |

---

## 第七章：总结与建议

### 7.1 核心结论

1. **现有架构优秀**：DDD + Engine模式 + React Query，不需要重写
2. **混合方案可行**：Tailwind CSS + CSS变量 + Lightweight Charts颜色同步，可以实现V4→V5切换
3. **主题切换关键**：通过CSS变量实现运行时主题切换，Lightweight Charts需要特殊处理
4. **组件设计系统必要**：提升组件复用性，降低维护成本

### 7.2 具体建议

**短期建议（优先级高）**：
1. 采用混合方案：保留Tailwind CSS，添加CSS变量系统，实现主题切换
2. 优先完成核心功能：主题系统 + Lightweight Charts颜色同步
3. 统一CSS变量管理：新增design-tokens.css，定义所有CSS变量

**中期建议（优先级中）**：
1. 建立组件设计系统：制定组件设计规范，提升组件复用性
2. 重写布局组件：按照V5的5列Grid布局重写
3. 新增通知系统：滚动条+下拉面板

**长期建议（优先级低）**：
1. 多主题支持：支持用户自定义主题
2. 组件库发布：发布到npm，开源组件库
3. 设计系统工具：设计系统网站，组件Playground

### 7.3 下一步行动

1. **确认方案**：与团队确认采用"混合方案"
2. **创建POC**：创建概念验证，演示主题切换功能
3. **启动开发**：从主题系统开始，然后建立组件设计系统

---

## 附录A：Lightweight Charts主题同步参考实现

### A.1 ChartCore完整实现

```typescript
// frontend/src/domains/market-data/engine/ChartCore.ts
import { createChart, IChartApi, ISeriesApi, ChartType } from 'lightweight-charts';
import { getComputedStyle } from 'react';

export interface ChartCoreParams {
  width?: number;
  height?: number;
  autoSize?: boolean;
}

export class ChartCore {
  private chart: IChartApi;
  private seriesMap: Map<string, ISeriesApi> = new Map();
  private container: HTMLElement;
  
  constructor(container: HTMLElement, params: ChartCoreParams = {}) {
    this.container = container;
    
    // 读取CSS变量
    const rootStyle = getComputedStyle(document.documentElement);
    const bgColor = this.getCSSVariable(rootStyle, '--color-bg-base', '#0A0E27');
    const textColor = this.getCSSVariable(rootStyle, '--color-text-primary', '#D1D5DB');
    const gridColor = this.getCSSVariable(rootStyle, '--color-border', '#1F2937');
    
    // 创建图表
    this.chart = createChart(container, {
      width: params.width || container.clientWidth,
      height: params.height || container.clientHeight,
      autoSize: params.autoSize !== false,
      layout: {
        background: { type: 'solid', color: bgColor },
        textColor: textColor,
      },
      grid: {
        vertLines: { color: gridColor },
        horzLines: { color: gridColor },
      },
    });
    
    // 监听主题切换
    window.addEventListener('theme-changed', () => {
      this.updateTheme();
    });
  }
  
  private getCSSVariable(style: CSSStyleDeclaration, name: string, fallback: string): string {
    const value = style.getPropertyValue(name).trim();
    return value || fallback;
  }
  
  updateTheme() {
    const rootStyle = getComputedStyle(document.documentElement);
    const bgColor = this.getCSSVariable(rootStyle, '--color-bg-base', '#0A0E27');
    const textColor = this.getCSSVariable(rootStyle, '--color-text-primary', '#D1D5DB');
    const gridColor = this.getCSSVariable(rootStyle, '--color-border', '#1F2937');
    
    this.chart.applyOptions({
      layout: {
        background: { type: 'solid', color: bgColor },
        textColor: textColor,
      },
      grid: {
        vertLines: { color: gridColor },
        horzLines: { color: gridColor },
      },
    });
  }
  
  addSeries(type: ChartType, options: any = {}): ISeriesApi {
    const series = this.chart.addSeries(type, options);
    this.seriesMap.set(type, series);
    return series;
  }
  
  setData(type: ChartType, data: any[]) {
    const series = this.seriesMap.get(type);
    if (series) {
      series.setData(data);
    }
  }
  
  updateData(type: ChartType, data: any) {
    const series = this.seriesMap.get(type);
    if (series) {
      series.update(data);
    }
  }
  
  remove() {
    this.chart.remove();
    window.removeEventListener('theme-changed', () => {
      this.updateTheme();
    });
  }
  
  getChart(): IChartApi {
    return this.chart;
  }
}
```

### A.2 技术指标颜色同步

```typescript
// frontend/src/domains/market-data/engine/indicators/MACDIndicator.ts
export class MACDIndicator {
  calculate(klineData: KLineData[]): MACDResult {
    // 计算MACD
    const macd = calculateMACD(klineData);
    
    // 读取CSS变量
    const rootStyle = getComputedStyle(document.documentElement);
    const macdColor = rootStyle.getPropertyValue('--color-primary').trim() || '#0066FF';
    const signalColor = rootStyle.getPropertyValue('--color-secondary').trim() || '#FF5252';
    
    return {
      macd: macd.macd,
      signal: macd.signal,
      histogram: macd.histogram,
      colors: {
        macd: macdColor,
        signal: signalColor,
      },
    };
  }
}
```

---

## 附录B：CSS变量定义参考

### B.1 V4主题（当前）

```css
/* frontend/src/shared/styles/design-tokens.css */

/* V4主题（当前） */
:root {
  /* 色彩系统 */
  --color-primary: #0066FF;
  --color-secondary: #6B00FF;
  --color-bg-base: #0A0E27;
  --color-bg-surface: #0f1429;
  --color-bg-elevated: #131835;
  --color-bg-hover: #1a2040;
  --color-border: #1a2040;
  --color-border-hover: #2a3060;
  --color-text-primary: #e8eaf6;
  --color-text-secondary: #9fa8da;
  --color-text-muted: #5c6bc0;
  
  /* 语义色彩 */
  --color-up: #00C853;
  --color-down: #FF5252;
  --color-flat: #78909C;
  
  /* 圆角系统 */
  --radius-sm: 6px;
  --radius-md: 8px;
  --radius-lg: 12px;
}
```

### B.2 V5主题

```css
/* V5主题 */
[data-theme="v5"] {
  /* 色彩系统 */
  --color-primary: #D4A017;
  --color-secondary: #B8860B;
  --color-bg-base: #050508;
  --color-bg-surface: #0a0e27;
  --color-bg-elevated: #0f1429;
  --color-bg-hover: #131835;
  --color-border: #1a2040;
  --color-border-hover: #2a3060;
  --color-text-primary: #e8eaf6;
  --color-text-secondary: #9fa8da;
  --color-text-muted: #5c6bc0;
  
  /* 语义色彩 */
  --color-up: #00C853;
  --color-down: #FF5252;
  --color-flat: #78909C;
  
  /* 圆角系统 */
  --radius-sm: 2px;
  --radius-md: 4px;
  --radius-lg: 8px;
}
```

---

## 附录C：Tailwind CSS配置参考

### C.1 tailwind.config.js完整配置

```javascript
// frontend/tailwind.config.js
module.exports = {
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        // 引用CSS变量
        'primary': 'var(--color-primary)',
        'secondary': 'var(--color-secondary)',
        'bg-base': 'var(--color-bg-base)',
        'bg-surface': 'var(--color-bg-surface)',
        'bg-elevated': 'var(--color-bg-elevated)',
        'bg-hover': 'var(--color-bg-hover)',
        'border': 'var(--color-border)',
        'border-hover': 'var(--color-border-hover)',
        'text-primary': 'var(--color-text-primary)',
        'text-secondary': 'var(--color-text-secondary)',
        'text-muted': 'var(--color-text-muted)',
        'up': 'var(--color-up)',
        'down': 'var(--color-down)',
        'flat': 'var(--color-flat)',
      },
      borderRadius: {
        'sm': 'var(--radius-sm)',
        'md': 'var(--radius-md)',
        'lg': 'var(--radius-lg)',
      },
    },
  },
  plugins: [
    require('@tailwindcss/typography'),
    require('@tailwindcss/forms'),
  ],
}
```

---

## 附录D：组件设计系统参考实现

### D.1 Button组件完整实现

```typescript
// frontend/src/shared/design-system/components/Button/Button.tsx
import { cva, type VariantProps } from 'class-variance-authority';
import { cn } from '@/shared/utils/cn';
import * as React from 'react';

const buttonVariants = cva(
  'inline-flex items-center justify-center rounded-md text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:opacity-50 disabled:pointer-events-none',
  {
    variants: {
      variant: {
        default: 'bg-primary text-primary-foreground hover:bg-primary/90',
        destructive: 'bg-destructive text-destructive-foreground hover:bg-destructive/90',
        outline: 'border border-input hover:bg-accent hover:text-accent-foreground',
        secondary: 'bg-secondary text-secondary-foreground hover:bg-secondary/80',
        ghost: 'hover:bg-accent hover:text-accent-foreground',
        link: 'underline-offset-4 hover:underline text-primary',
      },
      size: {
        default: 'h-10 py-2 px-4',
        sm: 'h-9 px-3 rounded-md',
        lg: 'h-11 px-8 rounded-md',
      },
    },
    defaultVariants: {
      variant: 'default',
      size: 'default',
    },
  }
);

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement>,
  VariantProps<typeof buttonVariants> {}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, ...props }, ref) => {
    return (
      <button
        className={cn(buttonVariants({ variant, size, className }))}
        ref={ref}
        {...props}
      />
    );
  }
);

Button.displayName = 'Button';

export { Button, buttonVariants };
```

### D.2 组件Storybook示例

```typescript
// frontend/src/shared/design-system/components/Button/Button.stories.tsx
import type { Meta, StoryObj } from '@storybook/react';
import { Button } from './Button';

const meta: Meta<typeof Button> = {
  title: 'Design System/Button',
  component: Button,
  tags: ['autodocs'],
  argTypes: {
    variant: {
      control: 'select',
      options: ['default', 'destructive', 'outline', 'secondary', 'ghost', 'link'],
    },
    size: {
      control: 'select',
      options: ['default', 'sm', 'lg'],
    },
  },
};

export default meta;
type Story = StoryObj<typeof Button>;

export const Default: Story = {
  args: {
    variant: 'default',
    size: 'default',
    children: 'Button',
  },
};

export const Destructive: Story = {
  args: {
    variant: 'destructive',
    size: 'default',
    children: 'Delete',
  },
};

export const Outline: Story = {
  args: {
    variant: 'outline',
    size: 'default',
    children: 'Outline',
  },
};
```

---

**文档结束**

---

**说明**：
1. 本文档为完全独立版本，所有内容直接写入，无外部引用
2. 文档包含：主流项目调研、现有架构分析、V5 UI分析、架构对比、升级方案、风险应对、总结建议
3. 附录包含：Lightweight Charts参考实现、CSS变量定义、Tailwind配置、组件设计系统参考实现
4. 升级方案采用混合方案（Tailwind CSS + CSS变量 + Lightweight Charts颜色同步）
5. 文档不包含排期和时间估算，专注"缺什么+如何完成"
