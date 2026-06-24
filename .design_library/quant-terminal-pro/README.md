# Quant Terminal Pro 设计系统

> 量化终端专业版设计系统 — 从 lianghua 前端项目提取的深色科幻风格设计 Token 和组件库

## 概览

| 属性 | 值 |
|------|-----|
| 名称 | Quant Terminal Pro |
| 主题 | Dark-only（纯深色） |
| 来源 | React 18 + TypeScript + Tailwind CSS + shadcn/ui |
| 设计风格 | 深空科幻 / 玻璃拟态 / 量子渐变 |

## 文件结构

```
quant-terminal-pro/
├── README.md                    # 本文件
├── colors_and_type.css          # 全量 Design Token（CSS 自定义属性）
└── components/
    ├── index.json               # 组件索引
    ├── button.json              # 按钮组件规范
    ├── card.json                # 卡片组件规范
    ├── input.json               # 输入框组件规范
    ├── glass-panel.json         # 玻璃面板组件规范
    ├── tabs.json                # 标签页组件规范
    └── badge.json               # 徽章组件规范
```

---

## Token 体系

所有 Token 定义于 `colors_and_type.css` 的 `:root` 中。Token 分为三层：**源 Token**（shadcn/ui 原始命名）、**扩展 Token**（Tailwind 风格命名）、**便携别名**（面向消费者的统一命名）。

### 命名约定

| 层级 | 前缀 | 示例 | 用途 |
|------|------|------|------|
| 源 Token | `--background`, `--foreground` 等 | `--primary: #0066FF` | shadcn/ui 原始变量 |
| 扩展 Token | `--quantum-*`, `--deep-*`, `--text-*` | `--quantum-blue: #0066FF` | 项目扩展变量 |
| 便携别名 | `--color-*`, `--radius-*`, `--type-*` | `--color-accent-primary: var(--primary)` | 消费者推荐使用 |

> 消费者（组件 JSON、预览页面、文档、UI Kit）**必须**优先使用便携别名，而非源 Token。

---

### 颜色 Token

#### 基础背景 / 文字 / 边框（shadcn/ui 源 Token）

| Token | 值 | 用途 |
|-------|-----|------|
| `--background` | `#0c1030` | 页面主背景 |
| `--foreground` | `#e8eaff` | 主文字色 |
| `--card` | `#1e2340` | 卡片背景 |
| `--popover` | `#1e2340` | 弹出层背景 |
| `--muted` | `#222840` | 弱化区域背景 |
| `--secondary` | `#2a2f4a` | 次要区域背景 |
| `--primary` | `#0066FF` | 主强调色（量子蓝） |
| `--accent` | `#6B00FF` | 辅助强调色（量子紫） |
| `--ring` | `#0066FF` | 焦点环颜色 |
| `--border` | `#2a2f4a` | 默认边框 |
| `--input` | `#2a2f4a` | 输入框边框 |
| `--destructive` | `#ff3333` | 危险/错误色 |
| `--success` | `#00c853` | 成功色 |

#### 量子品牌色

| Token | 值 | 用途 |
|-------|-----|------|
| `--quantum-blue` | `#0066FF` | 品牌主色 |
| `--quantum-blue-light` | `#00D4FF` | 品牌亮色 / 数据高亮 |
| `--quantum-cyan` | `#00D4FF` | 青色辅助 |
| `--quantum-purple` | `#6B00FF` | 紫色强调 |
| `--quantum-purple-light` | `#D400FF` | 亮紫 / 渐变终点 |
| `--quantum-pink` | `#D400FF` | 粉色辅助 |
| `--quantum-orange` | `#FF8C00` | 警告 / 注意 |
| `--quantum-green` | `#00C853` | 上涨 / 正向信号 |
| `--quantum-growth` | `#00C853` | 增长指标 |
| `--quantum-loss` | `#FF5252` | 下跌 / 亏损 |

#### 深空色系

| Token | 值 | 用途 |
|-------|-----|------|
| `--deep-space` | `#0A0E27` | 最深层背景 |
| `--deep-space-2` | `#1A1F3A` | 次层背景 |
| `--deep-surface` | `#1E2340` | 表面层（卡片/面板） |
| `--deep-border` | `#2A2F4A` | 分隔线 / 边框 |

#### 市场涨跌色

| Token | 值 | 用途 |
|-------|-----|------|
| `--up` | `#f85149` | 涨（红） |
| `--down` | `#3fb950` | 跌（绿） |

#### 文字层级

| Token | 值 | 用途 |
|-------|-----|------|
| `--text-primary` | `#E8EAFF` | 主文字 |
| `--text-secondary` | `#8B92B0` | 次要文字 |
| `--text-tertiary` | `#6B7299` | 弱化文字 / 占位符 |

---

### 字体 Token

| Token | 值 | 用途 |
|------|-----|------|
| `--font-sans` | Inter Variable / Inter / system-ui | 正文 UI 字体 |
| `--font-mono` | JetBrains Mono / ui-monospace | 数据 / 代码字体 |
| `--font-display` | Orbitron | 标题 / 品牌展示字体 |

工具类 `.text-data` / `.font-mono` 自动启用 `font-variant-numeric: tabular-nums`（等宽数字对齐）。

---

### 圆角 Token

| Token | 值 | 用途 |
|------|-----|------|
| `--radius` / `--radius-md` | `8px` | 默认圆角 |
| `--radius-sm` | `4px` | 小型元素（Badge、Tab trigger） |
| `--radius-lg` | `12px` | 卡片、面板 |
| `--radius-xl` | `16px` | 弹窗、大型容器 |

---

### 阴影 Token

| Token | 效果 | 用途 |
|------|------|------|
| `--shadow-glow-blue` | 蓝色辉光扩散 | 主按钮 hover、焦点态 |
| `--shadow-glow-purple` | 紫色辉光扩散 | 辅助强调 hover |
| `--shadow-glow-green` | 绿色辉光扩散 | 上涨信号高亮 |
| `--shadow-glow-red` | 红色辉光扩散 | 下跌 / 危险高亮 |
| `--shadow-card` | 轻微蓝色投影 | 卡片默认状态 |
| `--shadow-hover` | 中等蓝色投影 + 辉光 | 卡片 / 面板 hover |
| `--shadow-modal` | 强烈蓝色投影 + 辉光 | 弹窗 / 遮罩层 |

---

### 渐变 Token

| Token | 方向 / 色值 | 用途 |
|------|-------------|------|
| `--gradient-primary` | 135deg, `#0066FF` -> `#00D4FF` | 主渐变（蓝到青） |
| `--gradient-secondary` | 135deg, `#6B00FF` -> `#D400FF` | 辅助渐变（紫到粉） |
| `--gradient-quantum` | 135deg, `#0066FF` -> `#6B00FF` -> `#D400FF` | 量子全光谱渐变 |
| `--gradient-dark` | 180deg, `#1E2340` -> `#0A0E27` | 深色纵向渐变 |

---

### 玻璃拟态 Token

| Token | 值 | 用途 |
|------|-----|------|
| `--glass-bg` | `rgba(30, 35, 64, 0.7)` | 标准玻璃背景 |
| `--glass-blur` | `blur(10px) saturate(150%)` | 标准模糊 + 饱和度 |
| `--glass-border` | `rgba(255, 255, 255, 0.1)` | 标准玻璃边框 |
| `--glass-strong-bg` | `rgba(30, 35, 64, 0.85)` | 强化玻璃背景 |
| `--glass-strong-blur` | `blur(20px) saturate(180%)` | 强化模糊 + 饱和度 |
| `--glass-strong-border` | `rgba(255, 255, 255, 0.15)` | 强化玻璃边框 |

---

### 布局尺寸 Token

| Token | 值 | 用途 |
|------|-----|------|
| `--spacing-topbar` | `56px` | 顶部导航栏高度 |
| `--spacing-statusbar` | `32px` | 底部状态栏高度 |
| `--spacing-sidebar` | `64px` | 侧边栏折叠宽度 |
| `--spacing-sidebar-expanded` | `240px` | 侧边栏展开宽度 |
| `--spacing-rightpanel` | `320px` | 右侧面板宽度 |

---

## 组件清单

共 6 个组件，定义于 `components/` 目录下的 JSON 规范文件。

### 1. Button（按钮）

| 维度 | 可选值 |
|------|--------|
| variant | `default` / `secondary` / `outline` / `ghost` / `destructive` / `quantum` / `link` |
| size | `default` / `sm` / `lg` / `icon` |

- **default**: 量子蓝背景 + hover 蓝色辉光 + 微上移
- **quantum**: 紫-蓝渐变背景，用于 Hero / CTA
- **ghost**: 无背景无边框，用于工具栏 / 侧边栏操作
- **link**: 文字链接样式

结构：`inline-flex items-center justify-center gap-2`，`rounded-md`，`transition-all duration-200`

> 详见 `components/button.json`

### 2. Card（卡片）

| 维度 | 可选值 |
|------|--------|
| glow | `default` / `blue` / `purple` / `green` / `red` |

- 玻璃拟态背景 + `quantum-panel-hover` 过渡效果
- 标题使用 `font-display`（Orbitron）
- 描述文字使用 `text-muted-foreground`

结构：`rounded-lg border border-border bg-card`，`shadow-card`

> 详见 `components/card.json`

### 3. Input（输入框）

无变体维度，单一规范。

- 半透明背景（`bg-background/50`）保持玻璃拟态一致性
- 焦点态：量子蓝边框 + 蓝色辉光阴影
- 禁用态：`cursor-not-allowed opacity-50`

结构：`h-10 w-full rounded-md border border-input`，`transition-all duration-150`

> 详见 `components/input.json`

### 4. Glass Panel（玻璃面板）

| 维度 | 可选值 |
|------|--------|
| intensity | `subtle` / `strong` |
| glow | `none` / `blue` / `purple` / `green` / `red` |

- **subtle**: `blur(10px) saturate(150%)`，用于侧边栏面板、数据卡片
- **strong**: `blur(20px) saturate(180%)`，用于弹窗、遮罩层
- glow 变体用于强调 / 聚焦场景

结构：`rounded-lg border border-white/10`，`backdrop-filter`

> 详见 `components/glass-panel.json`

### 5. Tabs（标签页）

无变体维度，单一规范。

- 标签栏：`inline-flex h-10 rounded-md bg-muted p-1`
- 激活态：量子蓝辉光阴影（`shadow-glow-blue`）
- 用于侧边栏领域导航

结构：List + Trigger + Content 三部分

> 详见 `components/tabs.json`

### 6. Badge（徽章）

| 维度 | 可选值 |
|------|--------|
| variant | `default` / `secondary` / `destructive` / `outline` / `success` / `warning` |

- **default**: 量子蓝主徽章
- **success**: 绿色，正向信号
- **destructive**: 红色，告警 / 亏损
- **warning**: 黄色，注意状态

结构：`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold`

> 详见 `components/badge.json`

---

## 使用指南

### 引入 Token

在 HTML 文件中引入 `colors_and_type.css` 即可使用全部 Token：

```html
<link rel="stylesheet" href="colors_and_type.css">
```

### CSS 中使用

```css
.my-panel {
  background: var(--glass-bg);
  backdrop-filter: var(--glass-blur);
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-glow-blue);
  color: var(--color-text-primary);
  font-family: var(--type-sans);
}
```

### 工具类

```html
<span class="text-data color-up">+2.35%</span>
<span class="text-data color-down">-1.08%</span>
```

---

## 设计原则

1. **深空一致性** — 所有背景基于 `--deep-space` 到 `--deep-surface` 的色阶，保持统一的深空氛围
2. **玻璃拟态** — 面板和卡片使用半透明背景 + 模糊滤镜，营造层次感
3. **量子辉光** — 交互元素（按钮 hover、输入焦点、激活标签）使用对应颜色的辉光阴影
4. **数据可读性** — 涨跌色、等宽数字、清晰的文字层级确保金融数据快速可读
5. **Dark-only** — 不提供亮色主题，所有 Token 仅针对深色背景优化

---

## 来源标注

Token 和组件规范中均包含 `/* Source: structured-spec */` 标注，表示该定义来源于结构化设计规范提取，非手写猜测。组件 JSON 的 `confidence` 字段标识提取置信度。
