# SKILL.md — Quant Terminal Pro (量化终端专业版)

> Dark-only, data-dense terminal design system extracted from React + Tailwind + shadcn/ui.

---

## 1. 设计系统概览

| 属性 | 值 |
|---|---|
| 名称 | Quant Terminal Pro |
| 类型 | Dashboard / Data-dense terminal UI |
| 主题 | 仅深色 (deep space sci-fi aesthetic) |
| 来源 | React 18 + Tailwind CSS + shadcn/ui 前端项目 |
| 视觉基调 | 深空科幻终端，量子辉光效果，玻璃态面板 |
| 个性 | 专业、数据密集、未来感、高性能 |

---

## 2. 文件清单

| 文件 | 用途 |
|---|---|
| `colors_and_type.css` | 设计令牌 + 字体导入 + 工具类 |
| `components.css` | 全部组件的 CSS 定义 |
| `components/index.json` | 组件名列表 |
| `components/button.json` | Button 结构化规格 |
| `components/card.json` | Card 结构化规格 |
| `components/input.json` | Input 结构化规格 |
| `components/glass-panel.json` | Glass Panel 结构化规格 |
| `components/tabs.json` | Tabs 结构化规格 |
| `components/badge.json` | Badge 结构化规格 |
| `preview/component-*.html` | 各组件预览页 |

---

## 3. 色彩系统

### 3.1 核心色

| 令牌 | 色值 | 用途 |
|---|---|---|
| `--primary` / `--quantum-blue` | `#0066FF` | 主色，按钮、焦点环、活跃态 |
| `--accent` / `--quantum-purple` | `#6B00FF` | 强调色，ghost hover、渐变 |
| `--quantum-blue-light` | `#00D4FF` | 亮蓝，hover 文字、section 标题 |
| `--quantum-cyan` | `#00D4FF` | 青色，数据高亮 |
| `--quantum-purple-light` | `#D400FF` | 亮紫，渐变终点 |
| `--quantum-orange` | `#FF8C00` | 警告色 |
| `--quantum-green` / `--quantum-growth` | `#00C853` | 涨/成功 |
| `--quantum-loss` | `#FF5252` | 跌/危险 |

### 3.2 深空背景

| 令牌 | 色值 | 用途 |
|---|---|---|
| `--background` | `#0c1030` | 页面底色 |
| `--deep-space` | `#0A0E27` | 最深背景 |
| `--deep-space-2` | `#1A1F3A` | 次级深色 |
| `--card` / `--deep-surface` | `#1E2340` | 卡片/面板背景 |
| `--muted` | `#222840` | 静音区域 |
| `--secondary` | `#2a2f4a` | 次级按钮/边框 |

### 3.3 文字层级

| 令牌 | 色值 | 用途 |
|---|---|---|
| `--foreground` / `--text-primary` | `#E8EAFF` | 主文字 |
| `--muted-foreground` / `--text-secondary` | `#8B92B0` | 辅助文字 |
| `--text-tertiary` | `#6B7299` | 三级文字 |

### 3.4 A 股涨跌色

| 令牌 | 色值 | 含义 |
|---|---|---|
| `--up` | `#f85149` | 涨（红） |
| `--down` | `#3fb950` | 跌（绿） |

### 3.5 状态色

| 令牌 | 色值 | 用途 |
|---|---|---|
| `--destructive` | `#ff3333` | 错误/危险 |
| `--success` | `#00c853` | 成功 |

### 3.6 辉光阴影

```css
--shadow-glow-blue:   0 0 20px rgba(0,102,255,0.3), 0 0 40px rgba(0,102,255,0.1);
--shadow-glow-purple: 0 0 20px rgba(107,0,255,0.3), 0 0 40px rgba(107,0,255,0.1);
--shadow-glow-green:  0 0 20px rgba(0,200,83,0.3),  0 0 40px rgba(0,200,83,0.1);
--shadow-glow-red:    0 0 20px rgba(255,82,82,0.3),  0 0 40px rgba(255,82,82,0.1);
--shadow-card:        0 4px 24px rgba(0,102,255,0.08);
--shadow-hover:       0 8px 32px rgba(0,102,255,0.15), 0 0 20px rgba(0,102,255,0.1);
--shadow-modal:       0 16px 48px rgba(0,102,255,0.2), 0 0 40px rgba(0,102,255,0.15);
```

### 3.7 渐变

```css
--gradient-primary:   linear-gradient(135deg, #0066FF 0%, #00D4FF 100%);
--gradient-secondary: linear-gradient(135deg, #6B00FF 0%, #D400FF 100%);
--gradient-quantum:  linear-gradient(135deg, #0066FF 0%, #6B00FF 50%, #D400FF 100%);
--gradient-dark:     linear-gradient(180deg, #1E2340 0%, #0A0E27 100%);
```

---

## 4. 玻璃态 (Glass Morphism)

| 令牌 | 值 | 用途 |
|---|---|---|
| `--glass-bg` | `rgba(30,35,64,0.7)` | 基础玻璃背景 |
| `--glass-blur` | `blur(10px) saturate(150%)` | 基础模糊 |
| `--glass-border` | `rgba(255,255,255,0.1)` | 基础边框 |
| `--glass-strong-bg` | `rgba(30,35,64,0.85)` | 强玻璃背景 |
| `--glass-strong-blur` | `blur(20px) saturate(180%)` | 强模糊 |
| `--glass-strong-border` | `rgba(255,255,255,0.15)` | 强边框 |

---

## 5. 字体系统

| 令牌 | 字体 | 用途 |
|---|---|---|
| `--font-sans` / `--type-sans` | Inter Variable, Inter, system-ui | 正文、UI 文字 |
| `--font-mono` / `--type-mono` | JetBrains Mono, ui-monospace | 数值、数据、代码 |
| `--font-display` / `--type-display` | Orbitron, monospace | 标题、关键指标 |

**字体导入**（已在 `colors_and_type.css` 顶部）:
```css
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&family=Orbitron:wght@400;500;600;700&display=swap');
```

**工具类**: `.text-data` / `.font-mono` — 启用等宽数字 (`tabular-nums`)。
**涨跌色类**: `.color-up` / `.color-down`。

---

## 6. 圆角

| 令牌 | 值 | 用途 |
|---|---|---|
| `--radius-sm` | `4px` | 小元素（badge 内部、tab trigger） |
| `--radius` / `--radius-md` | `8px` | 按钮、输入框 |
| `--radius-lg` | `12px` | 卡片、面板 |
| `--radius-xl` | `16px` | 大面板 |

---

## 7. 布局尺寸

| 令牌 | 值 | 用途 |
|---|---|---|
| `--spacing-topbar` | `56px` | 顶部导航栏高度 |
| `--spacing-statusbar` | `32px` | 底部状态栏高度 |
| `--spacing-sidebar` | `64px` | 侧边栏折叠宽度 |
| `--spacing-sidebar-expanded` | `240px` | 侧边栏展开宽度 |
| `--spacing-rightpanel` | `320px` | 右侧面板宽度 |

---

## 8. 便携别名 (Portable Aliases)

消费端（组件 JSON、预览页、文档、UI Kit）**必须**优先使用 `--color-*` / `--radius-*` / `--type-*` 别名，而非源令牌名。

```css
/* 颜色别名示例 */
--color-bg-base: var(--background);
--color-accent-primary: var(--primary);
--color-market-up: var(--up);

/* 圆角别名示例 */
--radius-default: var(--radius);
--radius-large: var(--radius-lg);

/* 字体别名示例 */
--type-sans: var(--font-sans);
--type-mono: var(--font-mono);
--type-display: var(--font-display);
```

完整别名列表见 `colors_and_type.css` 中 "Portable Alias Layer" 段。

---

## 9. 组件规格

### 9.1 Button

**变体** (7): `default` | `secondary` | `outline` | `ghost` | `destructive` | `quantum` | `link`

**尺寸** (4): `default` (40px) | `sm` (36px) | `lg` (44px) | `icon` (40x40px)

| 变体 | 背景 | 文字 | Hover 效果 |
|---|---|---|---|
| default | `--quantum-blue` | `#fff` | glow-blue + translateY(-0.5px) |
| secondary | `--secondary` | `--secondary-foreground` | 背景加深 |
| outline | transparent | `--foreground` | 蓝色边框 + 蓝色文字 |
| ghost | transparent | `--foreground` | 紫色半透明背景 |
| destructive | `--destructive` | `#fff` | glow-red + translateY(-0.5px) |
| quantum | `--gradient-quantum` | `#fff` | glow-purple + 渐变位移 |
| link | transparent | `--quantum-blue` | 下划线 + 亮蓝文字 |

**结构**: `inline-flex items-center justify-center gap-2`, `rounded-md`, `transition-all duration-200`

**使用规则**:
- 主操作用 `default`
- Hero/CTA 用 `quantum`
- 工具栏/侧边栏用 `ghost`
- 行内文字操作用 `link`

**禁止发明**: loading spinner、icon-button 组合、button-group

### 9.2 Card

**辉光变体** (5): `default` | `blue` | `purple` | `green` | `red`

**结构**: `rounded-lg border border-border bg-card`, `shadow-card`, 玻璃态背景, quantum-panel-hover 过渡

**部位**:
| 部位 | 选择器 | 用途 |
|---|---|---|
| header | `.card-header` | 标题 + 描述区域 |
| title | `.card-title` | Orbitron 字体标题 |
| description | `.card-description` | muted 副标题 |
| content | `.card-content` | 主体内容 |
| footer | `.card-footer` | 操作区域 |

**Hover**: `shadow-hover` + `translateY(-2px)` + 蓝色边框

**禁止发明**: card media slot、expandable card

### 9.3 Input

**结构**: `h-10 w-full rounded-md border border-input`, `bg-background/50` (半透明)

**焦点态**: `border-color: --quantum-blue` + `box-shadow: 0 0 10px rgba(0,102,255,0.3)`

**禁用态**: `cursor: not-allowed; opacity: 0.5`

**禁止发明**: input with prefix/suffix icon、textarea、search input

### 9.4 Glass Panel

**强度** (2): `subtle` | `strong`

**辉光** (5): `none` | `blue` | `purple` | `green` | `red`

| 强度 | 背景 | 模糊 | 边框 |
|---|---|---|---|
| subtle | `--glass-bg` (0.7) | `blur(10px) saturate(150%)` | `rgba(255,255,255,0.1)` |
| strong | `--glass-strong-bg` (0.85) | `blur(20px) saturate(180%)` | `rgba(255,255,255,0.15)` |

**使用规则**:
- `subtle` — 侧边栏面板、数据卡片
- `strong` — 模态框、覆盖层
- 辉光变体 — 强调/聚焦状态

**禁止发明**: glass-panel with header/footer slots

### 9.5 Tabs

**结构**:
- List: `inline-flex h-10 rounded-md bg-muted p-1`
- Trigger: `rounded-sm px-3 py-1.5 text-sm font-medium`
- Active: `bg-background text-foreground shadow-glow-blue`

**部位**: `.tabs-list` (容器) / `.tabs-trigger` (按钮) / `.tabs-content` (面板)

**使用规则**: 活跃 tab 带 quantum-blue 辉光阴影；用于侧边栏领域导航

**禁止发明**: vertical tabs、scrollable tabs

### 9.6 Badge

**变体** (6): `default` | `secondary` | `destructive` | `outline` | `success` | `warning`

| 变体 | 背景 | 文字 |
|---|---|---|
| default | `--quantum-blue` | `#fff` |
| secondary | `--secondary` | `--foreground` |
| destructive | `--destructive` | `#fff` |
| outline | transparent | `--foreground` (border: `--border`) |
| success | `rgba(0,200,83,0.2)` | `--quantum-green` |
| warning | `rgba(234,179,8,0.2)` | `#eab308` |

**结构**: `inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold`

**使用规则**:
- `default` — 主标签
- `success` — 正面信号（策略运行中）
- `destructive` — 警报/亏损
- `warning` — 谨慎状态

**禁止发明**: removable badge、badge with icon

---

## 10. 使用准则

### 10.1 强制规则

1. **始终使用深色背景** — 页面底色 `#0c1030` (`--background`)，禁止浅色主题
2. **容器元素必须使用玻璃态** — Card、Glass Panel、侧边栏等
3. **辉光效果克制使用** — 仅用于活跃状态和重点强调，不可大面积铺开
4. **数值数据必须用 JetBrains Mono** — 价格、涨跌幅、指标值等
5. **A 股涨跌色约定** — 涨 `#f85149` (红)，跌 `#3fb950` (绿)
6. **章节标题和关键指标使用 Orbitron** — `--font-display`

### 10.2 消费端引用规范

- CSS 引用: 优先使用便携别名 `--color-*` / `--radius-*` / `--type-*`
- 组件 JSON: `schemaVersion: 2`, `sourceKind: "structured-spec"`
- 新组件必须提供: `variantDimensions`, `representativeVariants`, `anatomy`, `structurePatterns`, `usageHints`, `doNotInvent`

### 10.3 禁止事项

- 禁止创建浅色主题变体
- 禁止使用非系统定义的字体
- 禁止在 `doNotInvent` 列表中的结构上扩展
- 禁止绕过便携别名直接引用源令牌（消费端场景）

---

## 11. 扩展指南

### 新增组件流程

1. 在 `components/` 下创建 `{component-name}.json`，遵循 schemaVersion 2 格式
2. 在 `components/index.json` 数组中追加组件名
3. 在 `components.css` 中追加组件 CSS 定义
4. 在 `preview/` 下创建 `component-{name}.html` 预览页
5. 更新本 SKILL.md 的组件规格章节

### 新增令牌流程

1. 在 `colors_and_type.css` 的 `:root` 中添加源令牌
2. 在 "Portable Alias Layer" 中添加对应的 `--color-*` / `--radius-*` / `--type-*` 别名
3. 更新本 SKILL.md 的对应章节

---

## 12. 技术约束

- **纯 CSS 实现** — 不依赖 JavaScript 框架
- **CSS 自定义属性** — 所有令牌通过 `:root` 定义
- **Google Fonts CDN** — 字体通过 `@import` 加载
- **浏览器兼容** — 需要 `backdrop-filter` 支持（Chrome 76+, Firefox 103+, Safari 9+）
- **无外部依赖** — 除 Google Fonts 外无第三方资源
