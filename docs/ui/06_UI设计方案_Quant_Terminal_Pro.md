# Quant Terminal Pro - UI设计方案（差异化版本）

> **设计目标**：打造一个风格化、现代化、具有特色的量化交易平台界面  
> **设计理念**：融合Bloomberg Terminal的专业感 + TradingView的现代感 + 独特的"量子态"视觉语言  
> **版本**：v2.0 - 用户视角重构版  
> **日期**：2026-06-16

---

## 目录

1. [设计理念：Quant Terminal Pro](#1-设计理念quant-terminal-pro)
2. [用户视角：8个领域的价值主张](#2-用户视角8个领域的价值主张)
3. [视觉设计系统](#3-视觉设计系统)
4. [全局布局设计](#4-全局布局设计)
5. [8个领域UI设计](#5-8个领域ui设计)
6. [差异化特色设计](#6-差异化特色设计)
7. [技术栈适配](#7-技术栈适配)
8. [实施路线图](#8-实施路线图)

---

## 1. 设计理念：Quant Terminal Pro

### 1.1 核心设计原则

**"专业但不陈旧，高效但不冷酷，独特但不炫技"**

| 原则 | 说明 | 设计体现 |
|------|------|----------|
| **专业感** | 面向量化分析师、交易员等专业用户 | 终端美学、信息密度、键盘快捷键、WCAG AAA高对比度 |
| **现代感** | 避免"老派"金融软件的视觉陈旧感 | 渐变微光、粒子背景、流畅微交互、玻璃态效果 |
| **独特性** | 创造"量子态"视觉语言，与TradingView/Bloomberg形成差异化 | 量子渐变、数据粒子、动态网格、霓虹光晕 |

### 1.2 三种风格的融合策略

```
Bloomberg Terminal  (专业感)    +    TradingView  (现代感)    +    Quantum Visual  (独特性)
      ↓                                ↓                              ↓
  终端美学                        低饱和配色                      量子渐变
  信息密度                        社交协作                      数据粒子
  键盘优先                        降低疲劳                      动态网格
  高对比度                        Inter字体                     霓虹光晕
      ↓                                ↓                              ↓
              ↘                ↙                ↘
                    Quant Terminal Pro 设计系统
              ↗                ↗                ↗
```

### 1.3 设计灵感来源

| 来源 | 借鉴元素 | 差异化改造 |
|------|----------|------------|
| **Bloomberg Terminal** | 琥珀色主题、等宽字体、信息密度 | 用现代渐变替代纯色、用微光替代扁平 |
| **TradingView** | 暗色主题、低饱和配色、图表交互 | 增加"量子态"视觉效果、强化品牌特色 |
| **Cyberpunk 2077** | 霓虹光晕、数据粒子、未来感UI | 降低饱和度避免"炫技"、聚焦数据可读性 |
| **Apple Vision Pro** | 玻璃态、空间计算、深度层次 | 用 subtle 玻璃态替代重度毛玻璃、保持信息密度 |

---

## 2. 用户视角：8个领域的价值主张

### 2.1 重新定义：从"功能模块"到"用户心智模型"

**旧版（功能视角）**：
- market-data：行情数据模块
- factor：因子分析模块
- strategy：策略编辑模块
- ...

**新版（用户视角）**：
- 每个领域 = 一个**用户角色** + 一个**核心动作** + 一个**价值主张**

### 2.2 8个领域的用户心智模型

| # | 领域 | 用户角色 | 核心动作 | 价值主张 | 心智模型 |
|---|------|----------|----------|----------|----------|
| ① | **market-data** | 市场观察者 | **洞察**市场 | "我需要快速理解市场在发生什么" | 📊 **Insight Hub** - 实时、全面、可操作的市场洞察 |
| ② | **factor** | 因子研究员 | **发现**信号 | "我需要找到能带来超额收益的因子" | 🔬 **Factor Lab** - 科学的因子挖掘、回测验证、持续监控 |
| ③ | **strategy** | 策略架构师 | **构建**规则 | "我需要把因子组合成可执行的交易规则" | ⚙️ **Strategy Forge** - 灵活的策略编辑、可视化的规则构建、版本管理 |
| ④ | **backtest** | 策略验证者 | **验证**想法 | "我需要确认策略在历史数据上是否有效" | 🧪 **Backtest Engine** - 严谨的回测框架、多维度的性能分析、避免过拟合 |
| ⑤ | **portfolio** | 资产管理者 | **优化**配置 | "我需要优化资产配置、控制风险" | 💼 **Portfolio Optimizer** - 智能的资产配置、动态的再平衡、实时的盈亏监控 |
| ⑥ | **monitor** | 风险监控者 | **监控**异动 | "我需要实时监控市场异动、策略表现、风险指标" | 🚨 **Monitor Center** - 全面的监控面板、智能的预警规则、多渠道的通知 |
| ⑦ | **report** | 结果沟通者 | **生成**报告 | "我需要向团队/客户展示策略表现、风险状况" | 📄 **Report Generator** - 自动化的报告生成、可定制的报告模板、多格式导出 |
| ⑧ | **risk** | 风险守护者 | **控制**风险 | "我需要识别、度量、控制各类风险" | 🛡️ **Risk Controller** - 全面的风险度量、动态的风险限额、压力测试 |

### 2.3 用户旅程地图（User Journey Map）

```
┌─────────────────────────────────────────────────────────────────┐
│                    量化交易完整用户旅程                            │
└─────────────────────────────────────────────────────────────────┘

阶段1：市场洞察 ────────────────────────────────────────────────
  [market-data] 观察市场 → 发现机会 → 记录笔记
       ↓
阶段2：因子研究 ────────────────────────────────────────────────
  [factor] 挖掘因子 → 回测验证 → 监控表现
       ↓
阶段3：策略构建 ────────────────────────────────────────────────
  [strategy] 设计规则 → 编写代码 → 版本管理
       ↓
阶段4：回测验证 ────────────────────────────────────────────────
  [backtest] 运行回测 → 分析性能 → 优化参数
       ↓
阶段5：组合管理 ────────────────────────────────────────────────
  [portfolio] 配置资产 → 动态再平衡 → 监控盈亏
       ↓
阶段6：风险监控 ────────────────────────────────────────────────
  [monitor] 设置预警 → 实时监控 → 接收通知
       ↓
阶段7：报告生成 ────────────────────────────────────────────────
  [report] 自动生成 → 定制模板 → 导出分享
       ↓
阶段8：风险控制 ────────────────────────────────────────────────
  [risk] 度量风险 → 设定限额 → 压力测试
```

---

## 3. 视觉设计系统

### 3.1 颜色系统（Color System）

#### 3.1.1 基础配色

**设计理念**：**"量子渐变"** - 不是单一颜色，而是有深度的渐变

| 角色 | 颜色名称 | 色值 | 使用场景 | 设计理由 |
|------|----------|------|----------|----------|
| **主色** | Quantum Blue | `#0066FF` → `#00D4FF` | 品牌色、主按钮、链接 | 科技感、信任感、不同于Bloomberg的琥珀色 |
| **辅色** | Quantum Purple | `#6B00FF` → `#D400FF` | 装饰元素、徽章、光晕 | 未来感、与蓝色形成冷暖对比 |
| **功能色-涨** | Growth Green | `#00C853` (低饱和) | 上涨、盈利、买入 | 比TradingView更饱和一点，更有活力 |
| **功能色-跌** | Loss Red | `#FF5252` (低饱和) | 下跌、亏损、卖出 | 比TradingView更饱和一点，更有警示性 |
| **中性色-背景** | Deep Space | `#0A0E27` → `#1A1F3A` | 背景、卡片 | 比纯黑更有深度，带有蓝色调的"太空感" |
| **中性色-表面** | Surface Dark | `#1E2340` | 卡片、面板、对话框 | 与背景形成层次，但不刺眼 |
| **中性色-边框** | Border Subtle | `#2A2F4A` | 边框、分割线 | 低对比度，不干扰内容 |
| **中性色-文本** | Text Primary | `#E8EAFF` | 主要文本 | 高对比度(WCAG AAA)，保证可读性 |
| **中性色-文本次要** | Text Secondary | `#8B92B0` | 次要文本、标签 | 中对比度，用于辅助信息 |

#### 3.1.2 渐变系统（Gradient System）

**核心渐变**：用于按钮、卡片悬停、装饰元素

```css
/* 主渐变 - 用于主按钮、品牌元素 */
--gradient-primary: linear-gradient(135deg, #0066FF 0%, #00D4FF 100%);

/* 辅渐变 - 用于装饰、光晕 */
--gradient-secondary: linear-gradient(135deg, #6B00FF 0%, #D400FF 100%);

/* 量子渐变 - 用于特殊装饰、背景 */
--gradient-quantum: linear-gradient(135deg, #0066FF 0%, #6B00FF 50%, #D400FF 100%);

/* 深色渐变 - 用于卡片、面板 */
--gradient-dark: linear-gradient(180deg, #1E2340 0%, #0A0E27 100%);
```

#### 3.1.3 光晕效果（Glow Effects）

**设计理念**：用subtle的光晕营造"量子态"感觉，而不是厚重的阴影

```css
/* 蓝色光晕 - 用于聚焦状态、活跃元素 */
--glow-blue: 0 0 20px rgba(0, 102, 255, 0.3), 0 0 40px rgba(0, 102, 255, 0.1);

/* 紫色光晕 - 用于特殊状态、警告 */
--glow-purple: 0 0 20px rgba(107, 0, 255, 0.3), 0 0 40px rgba(107, 0, 255, 0.1);

/* 绿色光晕 - 用于成功状态、盈利 */
--glow-green: 0 0 20px rgba(0, 200, 83, 0.3), 0 0 40px rgba(0, 200, 83, 0.1);
```

### 3.2 字体系统（Typography System）

#### 3.2.1 字体选择

| 用途 | 字体名称 | 理由 |
|------|----------|------|
| **数据展示** | JetBrains Mono | 等宽字体、编程字体、终端感、可读性强 |
| **UI文本** | Inter Variable | 可变字体、加载快、字重丰富、现代感 |
| **标题** | Orbitron | 未来感字体、与"量子"主题契合（仅用于大标题） |

#### 3.2.2 字体层级

```css
/* 大标题 - 仅用于领域页面标题 */
.text-hero {
  font-family: 'Orbitron', monospace;
  font-size: 48px;
  font-weight: 700;
  letter-spacing: 0.02em;
  background: linear-gradient(135deg, #0066FF 0%, #D400FF 100%);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
}

/* 页面标题 */
.text-h1 {
  font-family: 'Inter Variable', sans-serif;
  font-size: 32px;
  font-weight: 700;
  color: #E8EAFF;
}

/* 数据展示 - K线价格、指标数值 */
.text-data {
  font-family: 'JetBrains Mono', monospace;
  font-size: 24px;
  font-weight: 500;
  color: #E8EAFF;
}

/* 正文 */
.text-body {
  font-family: 'Inter Variable', sans-serif;
  font-size: 14px;
  font-weight: 400;
  color: #E8EAFF;
}

/* 辅助文本 */
.text-caption {
  font-family: 'Inter Variable', sans-serif;
  font-size: 12px;
  font-weight: 400;
  color: #8B92B0;
}
```

### 3.3 间距系统（Spacing System）

**设计理念**：8px基准网格，保证对齐和节奏感

```css
--space-1: 8px;
--space-2: 16px;
--space-3: 24px;
--space-4: 32px;
--space-5: 48px;
--space-6: 64px;
--space-8: 96px;
--space-10: 128px;
```

### 3.4 圆角系统（Border Radius System）

**设计理念**：subtle圆角，不过分可爱，保持专业感

```css
--radius-sm: 4px;   /* 小元素：标签、徽章 */
--radius-md: 8px;   /* 中等元素：按钮、输入框 */
--radius-lg: 12px;  /* 大元素：卡片、面板 */
--radius-xl: 16px;  /* 超大元素：对话框、抽屉 */
```

### 3.5 阴影系统（Shadow System）

**设计理念**：用光晕替代阴影，营造"发光"感觉

```css
/* 卡片阴影 - 用光晕替代传统阴影 */
--shadow-card: 0 4px 24px rgba(0, 102, 255, 0.08);

/* 悬浮阴影 - 更强的光晕 */
--shadow-hover: 0 8px 32px rgba(0, 102, 255, 0.15), 0 0 20px rgba(0, 102, 255, 0.1);

/* 对话框阴影 - 最强光晕 */
--shadow-modal: 0 16px 48px rgba(0, 102, 255, 0.2), 0 0 40px rgba(0, 102, 255, 0.15);
```

---

## 4. 全局布局设计

### 4.1 布局结构（三栏布局 + 量子背景）

```
┌────────────────────────────────────────────────────────────────────┐
│  Quantum Background (动态粒子 + 网格)                                │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  TopBar (56px) - Logo + Navigation + User                    │  │
│  ├──────────────────────────────────────────────────────────────┤  │
│  │  ┌──────────┐ ┌─────────────────────────────────┐          │  │
│  │  │          │ │                                 │          │  │
│  │  │  Left    │ │    Main Content Area            │  Right  │  │
│  │  │  Sidebar │ │    (领域页面内容)                 │  Panel  │  │
│  │  │  (64px)  │ │                                 │  (320px)│  │
│  │  │          │ │                                 │          │  │
│  │  └──────────┘ └─────────────────────────────────┘          │  │
│  ├──────────────────────────────────────────────────────────────┤  │
│  │  StatusBar (32px) - Market Status + Connection + Notifications│ │
│  └──────────────────────────────────────────────────────────────┘  │
└────────────────────────────────────────────────────────────────────┘
```

### 4.2 TopBar设计（56px高度）

**设计亮点**：
- Logo区域：动态量子图标（旋转粒子）
- 导航栏：8个领域图标（icon + 标签），当前领域高亮+光晕
- 用户区：头像+通知铃铛（带未读计数）

```jsx
<TopBar>
  <Logo>
    <QuantumIcon animation="spin" />  // 动态量子图标
    <BrandName>QuantTerminal</BrandName>
  </Logo>
  
  <Navigation>
    {domains.map(domain => (
      <NavItem 
        key={domain.id}
        icon={domain.icon}
        label={domain.label}
        active={currentDomain === domain.id}
        glow={currentDomain === domain.id}  // 活跃态光晕
      />
    ))}
  </Navigation>
  
  <UserArea>
    <NotificationBell badge={unreadCount} />
    <UserAvatar src={user.avatar} />
  </UserArea>
</TopBar>
```

### 4.3 LeftSidebar设计（64px宽度，折叠态）

**设计亮点**：
- 极简图标导航（64px宽）
- 悬停展开显示标签（200px宽）
- 当前领域图标带光晕效果

### 4.4 RightPanel设计（320px宽度，智能上下文）

**设计亮点**：
- 根据当前领域动态切换内容
- 支持拖拽调整宽度
- 可折叠/展开

**8态RightPanel**：

| 领域 | RightPanel内容 | 设计特色 |
|------|---------------|----------|
| market-data | 股票列表 + 快速交易面板 | 实时价格刷新、闪光动画 |
| factor | 因子库 + 因子详情 | 因子评分雷达图 |
| strategy | 策略列表 + 策略编辑器 | Monaco代码编辑器 |
| backtest | 回测参数 + 回测结果 | 性能图表 |
| portfolio | 持仓列表 + 调仓面板 | 饼图+柱状图 |
| monitor | 预警列表 + 预警设置 | 状态指示灯 |
| report | 报告模板 + 报告预览 | PDF预览 |
| risk | 风险指标 + 压力测试 | 热力图 |

### 4.5 StatusBar设计（32px高度）

**设计亮点**：
- 市场状态：开盘/收盘（带动态点）
- 连接状态：WebSocket连接（绿色=已连接，红色=断开）
- 系统通知：滚动通知（可点击查看详情）

### 4.6 Quantum Background（量子背景）

**设计亮点**：**差异化核心特色**

- **动态粒子**：CSS动画 + Canvas绘制，粒子缓慢漂移
- **网格线**：淡蓝色网格，营造"数据空间"感
- **光晕点**：随机位置的光晕，营造"量子态"感觉

```css
.quantum-background {
  position: fixed;
  top: 0;
  left: 0;
  width: 100vw;
  height: 100vh;
  z-index: -1;
  background: 
    radial-gradient(circle at 20% 50%, rgba(0, 102, 255, 0.05) 0%, transparent 50%),
    radial-gradient(circle at 80% 50%, rgba(107, 0, 255, 0.05) 0%, transparent 50%),
    linear-gradient(180deg, #0A0E27 0%, #1A1F3A 100%);
}

.quantum-particles {
  position: fixed;
  top: 0;
  left: 0;
  width: 100vw;
  height: 100vh;
  z-index: -1;
  opacity: 0.3;
  /* Canvas绘制的粒子动画 */
}
```

---

## 5. 8个领域UI设计

### 5.1 领域①：market-data（洞察中心）

**用户心智**："我需要快速理解市场在发生什么"

**页面布局**：
```
┌─────────────────────────────────────────────────────────────────┐
│  Hero Section (可选)                                              │
│  "Market Insight" - 大标题 + 市场概览数据                          │
├─────────────────────────────────────────────────────────────────┤
│  Watchlist Panel (左)  │  Chart Panel (中)  │  Order Panel (右)   │
│  - 自选股列表          │  - K线图           │  - 快速交易         │
│  - 实时价格           │  - 技术指标叠加     │  - 买卖盘口         │
│  - 涨跌幅排序         │  - 绘图工具         │  - 成交记录         │
└─────────────────────────────────────────────────────────────────┘
```

**设计特色**：
- **K线图区域**：占据60%宽度，Lightweight Charts渲染
- **自选股列表**：实时价格刷新，涨停用**闪光动画**（不是静止的红色/绿色）
- **快速交易面板**：玻璃态设计，悬浮在K线图上方

**闪光动画CSS**：
```css
@keyframes price-flash {
  0% { background-color: rgba(0, 200, 83, 0.3); }
  100% { background-color: transparent; }
}

.price-up {
  animation: price-flash 0.5s ease-out;
}
```

### 5.2 领域②：factor（因子实验室）

**用户心智**："我需要找到能带来超额收益的因子"

**页面布局**：
```
┌─────────────────────────────────────────────────────────────────┐
│  Hero Section                                                    │
│  "Factor Lab" - 大标题 + 因子统计（已挖掘/测试中/已部署）           │
├─────────────────────────────────────────────────────────────────┤
│  Factor Tree (左)  │  Factor Detail (中)  │  Factor Chart (右)   │
│  - 因子分类树        │  - 因子公式         │  - IC曲线           │
│  - 因子列表         │  - 参数配置         │  - 分层回测         │
│  - 搜索框          │  - 代码片段         │  - 收益分布         │
└─────────────────────────────────────────────────────────────────┘
```

**设计特色**：
- **因子分类树**：可折叠/展开，当前选中因子高亮+光晕
- **因子公式编辑器**：Monaco Editor，支持语法高亮
- **IC曲线图**：渐变面积图，用Quantum Blue渐变

### 5.3 领域③：strategy（策略锻造炉）

**用户心智**："我需要把因子组合成可执行的交易规则"

**页面布局**：
```
┌─────────────────────────────────────────────────────────────────┐
│  Hero Section                                                    │
│  "Strategy Forge" - 大标题 + 策略统计（草稿/测试中/已上线）         │
├─────────────────────────────────────────────────────────────────┤
│  Strategy List (左) │  Strategy Editor (中) │  Strategy Meta (右)│
│  - 策略列表        │  - 可视化规则构建器   │  - 策略信息         │
│  - 版本历史        │  - Monaco代码编辑器   │  - 关联因子         │
│  - 搜索框         │  - 调试控制台        │  - 性能指标         │
└─────────────────────────────────────────────────────────────────┘
```

**设计特色**：
- **可视化规则构建器**：拖拽式节点编辑器（类似n8n/Node-RED）
- **Monaco代码编辑器**：暗色主题 + 量子语法高亮（关键字用Quantum Blue）
- **调试控制台**：终端风格，等宽字体，带光晕效果

### 5.4 领域④：backtest（回测引擎）

**用户心智**："我需要确认策略在历史数据上是否有效"

**页面布局**：
```
┌─────────────────────────────────────────────────────────────────┐
│  Hero Section                                                    │
│  "Backtest Engine" - 大标题 + 回测统计（总回测次数/平均收益率）     │
├─────────────────────────────────────────────────────────────────┤
│  Backtest Config (左) │  Backtest Result (中) │  Performance (右)│
│  - 回测参数配置      │  -  equity曲线       │  - 年化收益         │
│  - 时间范围选择      │  -  回撤图           │  - 夏普比率         │
│  - 基准选择         │  -  交易记录         │  - 最大回撤         │
└─────────────────────────────────────────────────────────────────┘
```

**设计特色**：
- **Equity曲线**：渐变面积图，收益部分用Growth Green渐变，回撤部分用Loss Red渐变
- **回测参数配置**：卡片式布局，每个参数一个卡片，带图标
- **性能仪表盘**：圆形仪表盘（Gauge），用渐变弧线

### 5.5 领域⑤：portfolio（组合优化器）

**用户心智**："我需要优化资产配置、控制风险"

**页面布局**：
```
┌─────────────────────────────────────────────────────────────────┐
│  Hero Section                                                    │
│  "Portfolio Optimizer" - 大标题 + 组合统计（总市值/收益率/风险）   │
├─────────────────────────────────────────────────────────────────┤
│  Holdings (左)  │  Allocation Chart (中)  │  Rebalance (右)     │
│  - 持仓列表      │  - 饼图               │  - 再平衡建议       │
│  - 盈亏显示      │  -  风险贡献图         │  - 调仓模拟         │
│  - 权重调整     │  -  效率前沿           │  - 交易成本分析     │
└─────────────────────────────────────────────────────────────────┘
```

**设计特色**：
- **资产配置饼图**：渐变扇形，每个资产用不同的渐变
- **效率前沿图**：散点图 + 曲线，用Quantum Purple渐变
- **再平衡面板**：拖拽式权重调整，实时预览效果

### 5.6 领域⑥：monitor（监控中心）

**用户心智**："我需要实时监控市场异动、策略表现、风险指标"

**页面布局**：
```
┌─────────────────────────────────────────────────────────────────┐
│  Hero Section                                                    │
│  "Monitor Center" - 大标题 + 监控统计（活跃预警/触发的预警/静音）   │
├─────────────────────────────────────────────────────────────────┤
│  Alert List (左)  │  Monitor Dashboard (中) │  Alert Config (右)│
│  - 预警列表       │  - 实时监控面板        │  - 预警规则配置     │
│  - 过滤/排序      │  -  指标卡片网格       │  - 通知渠道设置     │
│  - 批量操作      │  -  时序图            │  - 静音时段         │
└─────────────────────────────────────────────────────────────────┘
```

**设计特色**：
- **实时监控面板**：卡片网格，每个指标一个卡片，带状态指示灯（绿/黄/红）
- **状态指示灯**：脉冲动画，红色预警时快速脉冲
- **时序图**：迷你折线图，嵌入卡片中

### 5.7 领域⑦：report（报告生成器）

**用户心智**："我需要向团队/客户展示策略表现、风险状况"

**页面布局**：
```
┌─────────────────────────────────────────────────────────────────┐
│  Hero Section                                                    │
│  "Report Generator" - 大标题 + 报告统计（本月生成/模板数量/分享次数）│
├─────────────────────────────────────────────────────────────────┤
│  Report List (左)  │  Report Editor (中)  │  Report Preview (右)│
│  - 报告列表       │  - 拖拽式布局编辑器    │  - PDF预览         │
│  - 模板库         │  -  组件库            │  - 导出按钮         │
│  - 搜索框        │  -  实时编辑          │  - 分享链接         │
└─────────────────────────────────────────────────────────────────┘
```

**设计特色**：
- **拖拽式布局编辑器**：类似Canva/ Figma的拖拽界面
- **组件库**：图表组件、表格组件、文本组件，拖拽到画布
- **PDF预览**：实时渲染，支持缩放/翻页

### 5.8 领域⑧：risk（风险控制器）

**用户心智**："我需要识别、度量、控制各类风险"

**页面布局**：
```
┌─────────────────────────────────────────────────────────────────┐
│  Hero Section                                                    │
│  "Risk Controller" - 大标题 + 风险统计（VaR/预期损失/压力测试结果） │
├─────────────────────────────────────────────────────────────────┤
│  Risk Metrics (左)  │  Risk Chart (中)  │  Stress Test (右)    │
│  - 风险指标列表    │  -  VaR热力图       │  - 压力测试场景     │
│  - 限额设置       │  -  风险贡献图       │  - 测试结果         │
│  - 预警阈值      │  -  敏感性分析       │  - 历史灾难对比     │
└─────────────────────────────────────────────────────────────────┘
```

**设计特色**：
- **VaR热力图**：24x7热力图（类似GitHub Contributions），颜色从绿到红
- **风险贡献图**：水平条形图，用渐变条（从Quantum Blue到Loss Red）
- **压力测试面板**：场景卡片，带"运行"按钮，点击后显示加载动画

---

## 6. 差异化特色设计

### 6.1 Quantum Background（量子背景）- 核心差异化

**设计理念**：营造"前沿量化"的视觉氛围，与TradingView/Bloomberg形成明显差异

**实现方案**：
1. **Canvas粒子动画**：用Canvas API绘制200-300个粒子，缓慢漂移
2. **网格线**：CSS background-image绘制淡蓝色网格
3. **光晕点**：CSS radial-gradient绘制3-5个光晕点，缓慢移动

**性能优化**：
- 粒子数量根据设备性能动态调整（高端设备300个，低端设备100个）
- 使用`requestAnimationFrame`代替`setInterval`
- 页面不可见时暂停动画（`document.visibilityState`）

**代码示例**：
```tsx
// QuantumBackground.tsx
import { useEffect, useRef } from 'react';

export function QuantumBackground() {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  
  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas.getContext('2d');
    let animationId: number;
    
    // 粒子数组
    const particles = Array.from({ length: 200 }, () => ({
      x: Math.random() * canvas.width,
      y: Math.random() * canvas.height,
      vx: (Math.random() - 0.5) * 0.5,
      vy: (Math.random() - 0.5) * 0.5,
      size: Math.random() * 2 + 0.5,
      opacity: Math.random() * 0.5 + 0.1,
    }));
    
    // 动画循环
    function animate() {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      
      particles.forEach(p => {
        p.x += p.vx;
        p.y += p.vy;
        
        // 边界检测
        if (p.x < 0 || p.x > canvas.width) p.vx *= -1;
        if (p.y < 0 || p.y > canvas.height) p.vy *= -1;
        
        // 绘制粒子
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.size, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(0, 102, 255, ${p.opacity})`;
        ctx.fill();
      });
      
      animationId = requestAnimationFrame(animate);
    }
    
    animate();
    
    return () => cancelAnimationFrame(animationId);
  }, []);
  
  return (
    <canvas 
      ref={canvasRef}
      style={{
        position: 'fixed',
        top: 0,
        left: 0,
        width: '100vw',
        height: '100vh',
        zIndex: -1,
        opacity: 0.3,
      }}
    />
  );
}
```

### 6.2 Quantum Glow（量子光晕）- 交互反馈

**设计理念**：用光晕替代传统阴影，营造"发光"感觉

**使用场景**：
- 按钮悬停：光晕扩散
- 输入框聚焦：光晕出现
- 卡片悬停：光晕增强
- 活跃导航项：持续光晕

**CSS实现**：
```css
/* 按钮悬停光晕 */
.btn-primary:hover {
  box-shadow: 
    0 0 20px rgba(0, 102, 255, 0.4),
    0 0 40px rgba(0, 102, 255, 0.2),
    inset 0 0 20px rgba(0, 102, 255, 0.1);
  transform: translateY(-2px);
}

/* 输入框聚焦光晕 */
.input:focus {
  border-color: #0066FF;
  box-shadow: 
    0 0 10px rgba(0, 102, 255, 0.3),
    0 0 20px rgba(0, 102, 255, 0.1);
}

/* 活跃导航项持续光晕 */
.nav-item.active {
  box-shadow: 
    0 0 15px rgba(0, 102, 255, 0.5),
    inset 0 0 15px rgba(0, 102, 255, 0.2);
}
```

### 6.3 Quantum Gradient Text（量子渐变文字）- 品牌特色

**设计理念**：标题用渐变文字，强化品牌识别度

**使用场景**：
- 领域页面大标题
- Logo文字
- 重要数据展示

**CSS实现**：
```css
/* 量子渐变文字 */
.text-quantum-gradient {
  background: linear-gradient(135deg, #0066FF 0%, #6B00FF 50%, #D400FF 100%);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
  animation: gradient-shift 3s ease infinite;
  background-size: 200% 200%;
}

@keyframes gradient-shift {
  0% { background-position: 0% 50%; }
  50% { background-position: 100% 50%; }
  100% { background-position: 0% 50%; }
}
```

### 6.4 Glass Morphism（玻璃态）- Subtle奢华感

**设计理念**：用subtle的玻璃态替代厚重的毛玻璃，保持信息密度

**使用场景**：
- 快速交易面板（悬浮在K线图上）
- 对话框背景
- 下拉菜单

**CSS实现**：
```css
/* Subtle玻璃态 */
.glass {
  background: rgba(30, 35, 64, 0.7);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  border: 1px solid rgba(255, 255, 255, 0.1);
}

/* 更强玻璃态（对话框） */
.glass-strong {
  background: rgba(30, 35, 64, 0.85);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border: 1px solid rgba(255, 255, 255, 0.15);
}
```

### 6.5 Micro Interactions（微交互）- 提升质感

**设计理念**：用微交互提升用户体验，但不是"炫技"

**微交互列表**：

| 交互 | 动画 | 时长 | 缓动函数 |
|------|------|------|----------|
| 按钮悬停 | 光晕扩散 + 轻微上移 | 200ms | ease-out |
| 卡片悬停 | 光晕增强 + 阴影加深 | 200ms | ease-out |
| 输入框聚焦 | 光晕出现 + 边框变色 | 150ms | ease-out |
| 页面切换 | 内容淡入 + 轻微上移 | 300ms | ease-out |
| 数据刷新 | 闪光动画 | 500ms | ease-out |
| 预警触发 | 红色脉冲 + 震动 | 1000ms | ease-in-out |
| 加载状态 | 量子粒子旋转 | 循环 | linear |

**代码示例**：
```css
/* 页面切换动画 */
.page-enter {
  opacity: 0;
  transform: translateY(10px);
}

.page-enter-active {
  opacity: 1;
  transform: translateY(0);
  transition: opacity 300ms ease-out, transform 300ms ease-out;
}

/* 预警触发脉冲 */
@keyframes alert-pulse {
  0%, 100% { box-shadow: 0 0 0 0 rgba(255, 82, 82, 0.4); }
  50% { box-shadow: 0 0 0 10px rgba(255, 82, 82, 0); }
}

.alert-triggered {
  animation: alert-pulse 1s ease-in-out 3;
}
```

---

## 7. 技术栈适配

### 7.1 技术栈回顾

| 技术 | 版本 | 用途 | 适配设计系统 |
|------|------|------|--------------|
| **React** | 18.3 | UI框架 | 组件化设计、Hooks状态管理 |
| **TypeScript** | 5.6 | 类型安全 | 设计Token类型定义 |
| **Vite** | 6.0 | 构建工具 | 快速开发、HMR |
| **Tailwind CSS** | 3.4 | 样式框架 | 设计Token配置（`tailwind.config.js`） |
| **shadcn/ui** | 集成中 | 组件库 | 主题定制、组件样式覆盖 |
| **Lightweight Charts** | 4.1 | K线图 | 自定义样式、配色 |
| **TanStack Query** | 5.59 | 数据请求 | 缓存策略、实时更新 |
| **Zustand** | 5.0 | 状态管理 | 全局状态、UI状态 |

### 7.2 Tailwind CSS配置（设计Token）

**文件**：`tailwind.config.js`

```js
/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        // 主色
        'quantum-blue': '#0066FF',
        'quantum-blue-light': '#00D4FF',
        // 辅色
        'quantum-purple': '#6B00FF',
        'quantum-purple-light': '#D400FF',
        // 功能色
        'growth-green': '#00C853',
        'loss-red': '#FF5252',
        // 中性色
        'deep-space': '#0A0E27',
        'surface-dark': '#1E2340',
        'border-subtle': '#2A2F4A',
        'text-primary': '#E8EAFF',
        'text-secondary': '#8B92B0',
      },
      fontFamily: {
        'mono': ['JetBrains Mono', 'monospace'],
        'sans': ['Inter Variable', 'sans-serif'],
        'display': ['Orbitron', 'monospace'],
      },
      backgroundImage: {
        'gradient-primary': 'linear-gradient(135deg, #0066FF 0%, #00D4FF 100%)',
        'gradient-secondary': 'linear-gradient(135deg, #6B00FF 0%, #D400FF 100%)',
        'gradient-quantum': 'linear-gradient(135deg, #0066FF 0%, #6B00FF 50%, #D400FF 100%)',
      },
      boxShadow: {
        'glow-blue': '0 0 20px rgba(0, 102, 255, 0.3), 0 0 40px rgba(0, 102, 255, 0.1)',
        'glow-purple': '0 0 20px rgba(107, 0, 255, 0.3), 0 0 40px rgba(107, 0, 255, 0.1)',
        'glow-green': '0 0 20px rgba(0, 200, 83, 0.3), 0 0 40px rgba(0, 200, 83, 0.1)',
      },
      animation: {
        'gradient-shift': 'gradient-shift 3s ease infinite',
        'alert-pulse': 'alert-pulse 1s ease-in-out 3',
        'price-flash': 'price-flash 0.5s ease-out',
      },
      keyframes: {
        'gradient-shift': {
          '0%': { backgroundPosition: '0% 50%' },
          '50%': { backgroundPosition: '100% 50%' },
          '100%': { backgroundPosition: '0% 50%' },
        },
        'alert-pulse': {
          '0%, 100%': { boxShadow: '0 0 0 0 rgba(255, 82, 82, 0.4)' },
          '50%': { boxShadow: '0 0 0 10px rgba(255, 82, 82, 0)' },
        },
        'price-flash': {
          '0%': { backgroundColor: 'rgba(0, 200, 83, 0.3)' },
          '100%': { backgroundColor: 'transparent' },
        },
      },
    },
  },
  plugins: [
    require('@tailwindcss/typography'),
    require('@tailwindcss/forms'),
  ],
};
```

### 7.3 shadcn/ui主题定制

**文件**：`src/styles/theme.css`

```css
@layer base {
  :root {
    /* 设计Token CSS变量 */
    --color-quantum-blue: 210 100% 50%;
    --color-quantum-purple: 266 100% 50%;
    --color-growth-green: 142 100% 40%;
    --color-loss-red: 0 100% 60%;
    
    /* shadcn/ui Token覆盖 */
    --background: 230 50% 5%;  /* #0A0E27 */
    --foreground: 228 100% 93%;  /* #E8EAFF */
    --card: 230 30% 12%;  /* #1E2340 */
    --card-foreground: 228 100% 93%;
    --popover: 230 30% 12%;
    --popover-foreground: 228 100% 93%;
    --primary: 210 100% 50%;  /* Quantum Blue */
    --primary-foreground: 0 0% 100%;
    --secondary: 230 20% 15%;
    --secondary-foreground: 228 100% 93%;
    --muted: 230 20% 15%;
    --muted-foreground: 228 30% 60%;
    --accent: 266 100% 50%;  /* Quantum Purple */
    --accent-foreground: 0 0% 100%;
    --destructive: 0 100% 60%;  /* Loss Red */
    --destructive-foreground: 0 0% 100%;
    --border: 230 20% 20%;
    --input: 230 20% 20%;
    --ring: 210 100% 50%;  /* Focus ring = Quantum Blue */
    
    /* 图表配色 */
    --chart-1: 210 100% 50%;  /* Quantum Blue */
    --chart-2: 266 100% 50%;  /* Quantum Purple */
    --chart-3: 142 100% 40%;  /* Growth Green */
    --chart-4: 0 100% 60%;   /* Loss Red */
    --chart-5: 197 100% 50%;  /* Cyan */
  }
}

@layer components {
  /* Quantum Glow 工具类 */
  .glow-blue {
    box-shadow: 
      0 0 20px hsl(var(--primary) / 0.3),
      0 0 40px hsl(var(--primary) / 0.1);
  }
  
  .glow-purple {
    box-shadow: 
      0 0 20px hsl(var(--accent) / 0.3),
      0 0 40px hsl(var(--accent) / 0.1);
  }
  
  /* Glass Morphism 工具类 */
  .glass {
    background: hsla(230, 30%, 12%, 0.7);
    backdrop-filter: blur(10px);
    -webkit-backdrop-filter: blur(10px);
    border: 1px solid hsla(0, 0%, 100%, 0.1);
  }
}
```

### 7.4 Lightweight Charts自定义样式

**文件**：`src/components/Chart/ChartConfig.ts`

```ts
import { createChart, ColorType, CrosshairMode } from 'lightweight-charts';

export function createQuantumChart(container: HTMLElement) {
  const chart = createChart(container, {
    layout: {
      background: { type: ColorType.Solid, color: '#0A0E27' },
      textColor: '#E8EAFF',
      fontSize: 14,
      fontFamily: 'JetBrains Mono, monospace',
    },
    grid: {
      vertLines: { color: '#2A2F4A', style: 1 },
      horzLines: { color: '#2A2F4A', style: 1 },
    },
    crosshair: {
      mode: CrosshairMode.Normal,
      vertLine: {
        color: '#0066FF',
        width: 1,
        style: 2,
        labelBackgroundColor: '#0066FF',
      },
      horzLine: {
        color: '#0066FF',
        width: 1,
        style: 2,
        labelBackgroundColor: '#0066FF',
      },
    },
    rightPriceScale: {
      borderColor: '#2A2F4A',
      scaleMargins: { top: 0.1, bottom: 0.1 },
    },
    timeScale: {
      borderColor: '#2A2F4A',
      timeVisible: true,
      secondsVisible: false,
    },
    handleScroll: { mouseWheel: true, pressedMouseMove: true },
    handleScale: { mouseWheel: true, pinch: true },
  });
  
  return chart;
}

export const QUANTUM_CANDLE_COLORS = {
  upColor: '#00C853',      // Growth Green
  downColor: '#FF5252',    // Loss Red
  borderUpColor: '#00C853',
  borderDownColor: '#FF5252',
  wickUpColor: '#00C853',
  wickDownColor: '#FF5252',
};
```

---

## 8. 实施路线图

### Phase 1: 设计系统搭建（Week 1-2）

**目标**：建立完整的设计系统，输出设计Token、组件库、文档

**任务**：
- [ ] 配置Tailwind CSS设计Token（`tailwind.config.js`）
- [ ] 定制shadcn/ui主题（`theme.css`）
- [ ] 创建基础组件库（`Button`, `Input`, `Card`, `Badge`等）
- [ ] 实现Quantum Background组件（`QuantumBackground.tsx`）
- [ ] 编写设计系统文档（`docs/ui/设计系统文档.md`）

**交付物**：
- Tailwind配置文件中定义的设计Token
- 基础组件库（10+组件）
- Quantum Background组件（Canvas粒子动画）
- 设计系统文档

### Phase 2: 8个领域页面开发（Week 3-6）

**目标**：基于新设计系统，开发8个领域页面

**任务**：
- [ ] 领域①：market-data页面（洞察中心）
- [ ] 领域②：factor页面（因子实验室）
- [ ] 领域③：strategy页面（策略锻造炉）
- [ ] 领域④：backtest页面（回测引擎）
- [ ] 领域⑤：portfolio页面（组合优化器）
- [ ] 领域⑥：monitor页面（监控中心）
- [ ] 领域⑦：report页面（报告生成器）
- [ ] 领域⑧：risk页面（风险控制器）

**每个领域页面包含**：
- 页面布局组件
- 领域特色组件（如K线图、因子编辑器、策略构建器等）
- RightPanel内容组件
- 微交互实现

**交付物**：
- 8个领域页面（完整功能）
- 领域特色组件（30+组件）
- RightPanel智能上下文（8态）

### Phase 3: 差异化特色实现（Week 7-8）

**目标**：实现核心差异化特色（Quantum Background、Quantum Glow、微交互）

**任务**：
- [ ] 优化Quantum Background性能（动态调整粒子数量）
- [ ] 实现Quantum Glow交互反馈（按钮、输入框、卡片）
- [ ] 实现Quantum Gradient Text（渐变文字）
- [ ] 实现Glass Morphism（玻璃态组件）
- [ ] 实现Micro Interactions（微交互库）
- [ ] 性能测试与优化（FPS监控、内存占用）

**交付物**：
- 差异化特色完整实现
- 性能优化报告
- 微交互库文档

### Phase 4: 测试与上线（Week 9-10）

**目标**：测试、修复Bug、部署上线

**任务**：
- [ ] 单元测试（Vitest）
- [ ] E2E测试（Playwright）
- [ ] 性能测试（Lighthouse）
- [ ] 无障碍测试（axe-core）
- [ ] 部署到 staging 环境
- [ ] 用户验收测试（UAT）
- [ ] 部署到生产环境

**交付物**：
- 测试报告
- 性能报告（Lighthouse Score > 90）
- 生产环境部署

---

## 9. 设计决策记录（ADR）

### ADR-001: 选择"Quant Terminal Pro"设计风格

**状态**：已接受

**背景**：
- 需要设计一个差异化、现代化、有特色的量化交易平台界面
- 主流风格有：TradingView风格（现代但专业感不足）、Bloomberg Terminal风格（专业但视觉陈旧）、现代Fintech Dashboard（视觉吸引但信息密度低）
- 需要融合三种风格的优点，创造差异化

**决策**：
采用"Quant Terminal Pro"设计风格，融合：
- Bloomberg Terminal的专业感（终端美学、信息密度、键盘优先）
- TradingView的现代感（低饱和配色、降低视觉疲劳、社交协作）
- 独特的"量子态"视觉语言（量子渐变、数据粒子、动态网格、霓虹光晕）

**后果**：
- ✅ **正面**：与TradingView/Bloomberg形成明显差异化，品牌识别度高，用户记忆点强
- ⚠️ **风险**：设计实现复杂度高（Canvas粒子动画、光晕效果），需要性能优化
- 🔄 **权衡**：牺牲部分性能（粒子动画）换取视觉差异化，但通过动态调优降低风险

### ADR-002: 从"功能模块"重新定义为"用户心智模型"

**状态**：已接受

**背景**：
- 旧版设计按"功能模块"划分（market-data、factor、strategy等）
- 用户视角不清晰，价值主张不明确
- 需要重新定义8个领域，从用户心智模型出发

**决策**：
重新定义8个领域为"用户角色 + 核心动作 + 价值主张"：
1. market-data → 市场观察者 · 洞察市场
2. factor → 因子研究员 · 发现信号
3. strategy → 策略架构师 · 构建规则
4. backtest → 策略验证者 · 验证想法
5. portfolio → 资产管理者 · 优化配置
6. monitor → 风险监控者 · 监控异动
7. report → 结果沟通者 · 生成报告
8. risk → 风险守护者 · 控制风险

**后果**：
- ✅ **正面**：用户视角清晰，每个领域有明确的价值主张，易于理解和记忆
- ⚠️ **风险**：需要重新设计8个领域页面，工作量增加
- 🔄 **权衡**：短期工作量增加，长期用户体验提升、产品定位清晰

### ADR-003: 选择Canvas + CSS实现Quantum Background

**状态**：已接受

**背景**：
- 需要实现"量子背景"差异化特色（动态粒子 + 网格 + 光晕）
- 技术方案选择：Canvas API vs WebGL vs CSS动画

**决策**：
采用Canvas API + CSS动画混合方案：
- **Canvas**：绘制200-300个粒子（性能好、可控性强）
- **CSS**：绘制网格线、光晕点（性能更好、代码更简单）

**后果**：
- ✅ **正面**：Canvas性能好（60fps），CSS简单（无需额外库），混合方案灵活
- ⚠️ **风险**：Canvas绘制复杂粒子效果需要一定开发时间
- 🔄 **权衡**：选择Canvas而非WebGL（降低复杂度），选择混合方案而非纯Canvas（利用CSS优势）

---

## 10. 附录

### 10.1 设计灵感图片（Pinterest Board）

- [TradingView UI案例分析](https://rondesignlab.com/cases/tradingview-platform-for-traders)
- [Bloomberg Terminal风格组件库](https://github.com/Deaxu/terminal-ui)
- [Cyberpunk 2077 UI设计](https://www.pinterest.com/pin/cyberpunk-2077-ui/)
- [Apple Vision Pro UI设计](https://www.apple.com/vision-pro/)

### 10.2 设计系统文件结构

```
src/
├── styles/
│   ├── theme.css           # shadcn/ui主题定制
│   ├── quantum.css         # Quantum设计系统（渐变、光晕、微交互）
│   └── tailwind.css        # Tailwind指令
├── components/
│   ├── ui/                 # 基础UI组件（Button, Input, Card...）
│   ├── layout/             # 布局组件（TopBar, Sidebar, RightPanel...）
│   ├── quantum/            # Quantum特色组件（QuantumBackground, QuantumGlow...）
│   └── domain/             # 领域组件（8个领域）
├── hooks/
│   ├── useQuantumEffect.ts # Quantum特效Hooks
│   └── useMicroInteraction.ts
└── tailwind.config.js      # Tailwind设计Token配置
```

### 10.3 设计评审Checklist

**视觉设计评审**：
- [ ] 颜色对比度符合WCAG AAA标准（≥7:1）
- [ ] 字体可读性测试（JetBrains Mono数字对齐）
- [ ] 光晕效果不过度（subtle，不干扰内容）
- [ ] 粒子动画性能测试（60fps，低端设备降级）

**交互设计评审**：
- [ ] 微交互时长符合规范（200-300ms）
- [ ] 键盘导航完整（所有交互支持键盘）
- [ ] 焦点管理正确（Tab顺序、Focus Trap）
- [ ] 屏幕阅读器测试（ARIA标签完整）

**技术实现评审**：
- [ ] Tailwind Token覆盖完整（所有设计Token都有对应class）
- [ ] 组件可访问性（ARIA属性、Keyboard事件）
- [ ] 性能监控（FPS、内存、加载时间）
- [ ] 浏览器兼容性（Chrome, Firefox, Safari, Edge）

---

**文档版本**：v2.0  
**最后更新**：2026-06-16  
**作者**：Software Architect Agent  
**审查者**：待定

---

## 下一步行动

1. **设计评审**：与产品经理、设计师评审这份UI设计方案
2. **技术验证**：前端Leader验证技术可行性（Canvas性能、Tailwind配置）
3. **原型制作**：UI设计师制作高保真原型（Figma）
4. **开发启动**：按照实施路线图，启动Phase 1开发

**预期成果**：
- 一个风格化、现代化、具有特色的量化交易平台界面
- 与TradingView/Bloomberg形成明显差异化
- 用户体验提升、品牌识别度增强
