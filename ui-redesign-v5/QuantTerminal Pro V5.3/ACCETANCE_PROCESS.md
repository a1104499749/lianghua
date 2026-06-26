# QuantTerminal Pro V5.3 - 验收流程文档

**版本**: 1.0
**日期**: 2026-06-26
**目的**: 确保代码质量和 UI 还原度，建立系统化的验收标准

---

## 📋 验收流程概述

每个开发阶段完成后，必须按照以下步骤进行验收。只有当前阶段通过验收，才能进入下一阶段。

```mermaid
graph TD
    A[代码编写完成] --> B[阶段1: 编译检查]
    B --> C{编译通过?}
    C -->|否| D[修复编译错误]
    D --> B
    C -->|是| E[阶段2: 构建检查]
    E --> F{构建成功?}
    F -->|否| D
    F -->|是| G[阶段3: 开发服务器启动]
    G --> H{服务器正常启动?}
    H -->|否| D
    H -->|是| I[阶段4: 浏览器预览]
    I --> J{UI正常显示?}
    J -->|否| D
    J -->|是| K[阶段5: 控制台错误检查]
    K --> L{无错误?}
    L -->|否| D
    L -->|是| M[阶段6: UI还原度核对]
    M --> N{与V5.2一致?}
    N -->|否| O[调整UI]
    O --> M
    N -->|是| P[✅ 验收通过]
```

---

## ✅ 阶段 1: 编译检查

### 目标
确保 TypeScript 代码没有类型错误和语法错误。

### 步骤
1. 运行 TypeScript 检查：
   ```bash
   cd "I:\Project\lianghua\ui-redesign-v5\QuantTerminal Pro V5.3"
   node node_modules/typescript/bin/tsc --noEmit
   ```

2. 检查输出：
   - ✅ 如果没有错误，继续下一阶段
   - ❌ 如果有错误，修复后重新检查

### 验收标准
- [ ] 零个 TypeScript 编译错误
- [ ] 零个 TypeScript 编译警告（可选）

### 常见问题
- **导入路径错误**: 检查相对路径是否正确
- **类型不匹配**: 检查接口定义和数据结构
- **缺少依赖**: 运行 `pnpm install`

---

## ✅ 阶段 2: 构建检查

### 目标
确保 Vite 可以成功构建生产版本。

### 步骤
1. 运行构建命令：
   ```bash
   cd "I:\Project\lianghua\ui-redesign-v5\QuantTerminal Pro V5.3"
   node node_modules/vite/dist/node/cli.js build
   ```

2. 检查输出：
   - ✅ 看到 `✓ built in Xs` 表示构建成功
   - ❌ 看到 `✗ Build failed` 表示构建失败

3. 检查构建产物：
   ```bash
   ls -la dist/
   ```
   - ✅ 应该有 `index.html` 和 `assets/` 目录
   - ❌ 如果 `dist/` 目录不存在，构建失败

### 验收标准
- [ ] 构建成功（零错误）
- [ ] 生成 `dist/` 目录
- [ ] 构建产物大小合理（JS < 500KB, CSS < 100KB）

### 常见问题
- **模块解析失败**: 检查 `vite.config.ts` 中的 `extensions` 配置
- **导入错误**: 检查文件路径和扩展名
- **语法错误**: 检查最近的代码修改

---

## ✅ 阶段 3: 开发服务器启动

### 目标
确保开发服务器可以正常启动，并且可以访问。

### 步骤
1. 启动开发服务器：
   ```bash
   cd "I:\Project\lianghua\ui-redesign-v5\QuantTerminal Pro V5.3"
   pnpm run dev
   ```

2. 检查服务器输出：
   - ✅ 看到 `Local: http://localhost:3000` 表示启动成功
   - ❌ 看到 `Error: listen EADDRINUSE` 表示端口被占用

3. 测试服务器响应：
   ```bash
   curl http://localhost:3000
   ```
   - ✅ 返回 HTML 内容
   - ❌ 连接拒绝或超时

### 验收标准
- [ ] 开发服务器成功启动
- [ ] 可以通过浏览器访问 `http://localhost:3000`
- [ ] 热模块替换（HMR）正常工作

### 常见问题
- **端口被占用**: 杀死占用端口的进程或修改 `vite.config.ts` 中的端口
- **依赖缺失**: 运行 `pnpm install`
- **Node 版本不兼容**: 检查 Node.js 版本（需要 18+）

---

## ✅ 阶段 4: 浏览器预览

### 目标
确保 UI 可以正常渲染，没有空白页面。

### 步骤
1. 打开浏览器访问 `http://localhost:3000`
2. 检查页面是否显示：
   - ✅ 显示五栏布局（TopBar + LeftSidebar + DomainNav + DomainPanel + CenterPanel + RightPanel）
   - ❌ 空白页面或加载动画一直转

3. 检查基本交互：
   - 点击 DomainNav 图标，检查 DomainPanel 是否切换
   - 按 Ctrl+K，检查搜索对话框是否打开
   - 点击不同域，检查内容是否更新

### 验收标准
- [ ] 页面正常加载（无空白）
- [ ] 五栏布局正确显示
- [ ] 基本交互正常工作

### 常见问题
- **空白页面**: 检查浏览器控制台是否有 JavaScript 错误
- **样式丢失**: 检查 CSS 文件是否正确导入
- **组件不显示**: 检查组件导出和导入是否正确

---

## ✅ 阶段 5: 控制台错误检查

### 目标
确保浏览器控制台没有错误和警告。

### 步骤
1. 打开浏览器开发者工具（F12）
2. 切换到 Console 标签页
3. 刷新页面（F5）
4. 检查控制台输出

### 验收标准
- [ ] 零个 JavaScript 错误（红色）
- [ ] 零个网络错误（红色）
- [ ] 警告（黄色）少于 5 个（可选）

### 常见错误和修复

#### 错误 1: `Uncaught TypeError: xxx is not a function`
- **原因**: 函数调用错误，可能是导入错误或数据格式错误
- **修复**: 检查函数导入和数据格式

#### 错误 2: `Uncaught Error: Assertion failed` (lightweight-charts)
- **原因**: lightweight-charts API 使用错误
- **修复**: 检查 API 调用是否正确，参考官方文档

#### 错误 3: `Warning: You provided a value prop to a form field without an onChange handler`
- **原因**: React 输入框使用 `value` 但没有 `onChange`
- **修复**: 使用 `defaultValue` 替代 `value`，或添加 `onChange` 处理程序

#### 错误 4: `Warning: Each child in a list should have a unique "key" prop`
- **原因**: 列表渲染时缺少 `key` 属性
- **修复**: 为列表项添加唯一的 `key` 属性

### 检查清单
- [ ] 打开页面时控制台无错误
- [ ] 切换域时控制台无错误
- [ ] 打开搜索对话框时控制台无错误
- [ ] K线图表渲染时控制台无错误

---

## ✅ 阶段 6: UI 还原度核对

### 目标
确保 V5.3 的 UI 与 V5.2 设计稿一致。

### 步骤
1. 打开 V5.2 设计稿：
   ```
   I:\Project\lianghua\ui-redesign-v5\QuantTerminal Pro V5.2\QuantTerminal Pro V5 — Professional Trading Terminal.html
   ```

2. 打开 V5.3 预览：
   ```
   http://localhost:3000
   ```

3. 逐项对比：

### 验收清单

#### 布局对齐
- [ ] 五栏布局宽度一致（220px + 48px + 300px + 1fr + 280px）
- [ ] TopBar 高度一致（48px）
- [ ] 各面板内边距一致

#### 颜色方案
- [ ] 背景色一致（`#0a0e17`）
- [ ] 表面色一致（`#1a1f2e`）
- [ ] 文字颜色一致（`#d1d4dc`）
- [ ] 强调色一致（`#00d4ff`）

#### 字体规范
- [ ] 字体大小一致（12px/14px/16px）
- [ ] 字体粗细一致（400/500/600）
- [ ] 等宽字体用于价格显示

#### 间距和对齐
- [ ] 内边距一致（8px/12px/16px）
- [ ] 外边距一致（8px/12px/16px）
- [ ] 元素对齐方式一致

#### 交互效果
- [ ] 鼠标悬停效果一致
- [ ] 活跃状态样式一致
- [ ] 过渡动画一致（0.2s）

### 对比工具
- 使用浏览器开发者工具测量元素尺寸
- 使用截图工具叠加对比
- 使用颜色拾取器核对颜色值

---

## 📸 截图验证流程

### 目的
通过截图对比，确保 UI 还原度。

### 步骤
1. 截取 V5.2 设计稿的完整页面
2. 截取 V5.3 预览的完整页面
3. 使用图像编辑工具叠加对比
4. 标记不一致的区域
5. 修复不一致的 UI
6. 重新截图对比

### 截图清单
- [ ] 全页面截图（默认状态）
- [ ] TopBar 截图（放大）
- [ ] LeftSidebar 截图（放大）
- [ ] DomainNav 截图（放大）
- [ ] DomainPanel - 市场数据（放大）
- [ ] DomainPanel - 因子研究（放大）
- [ ] CenterPanel - K线图表（放大）
- [ ] 搜索对话框截图

---

## 🔌 API 标注检查

### 目的
确保代码中正确标注了 API 接口。

### 步骤
1. 打开 `docs/V5升级对照表-现有API核对_V5.2.md`
2. 检查每个组件的 API 标注
3. 确保标注格式正确：`// @api [METHOD] [ENDPOINT] - [描述]`

### 检查清单
- [ ] KLineChart.tsx - K线数据、指标计算 API
- [ ] CenterPanel.tsx - 快照、实时推送 API
- [ ] LeftSidebar.tsx - 持仓、自选股 API
- [ ] TopBar.tsx - 系统状态、通知 API
- [ ] MarketDataPanel.tsx - 市场数据 API
- [ ] FactorPanel.tsx - 因子研究 API
- [ ] StrategyPanel.tsx - 策略配置 API
- [ ] BacktestPanel.tsx - 回测 API
- [ ] PortfolioPanel.tsx - 组合管理 API

---

## 📝 验收报告模板

每次验收完成后，填写以下报告：

```markdown
# 验收报告 - [日期]

## 项目信息
- 项目: QuantTerminal Pro V5.3
- 版本: V5.3
- 验收阶段: [阶段 1-6]

## 验收结果
- ✅ 通过 / ❌ 未通过

## 检查发现的问题
1. [问题描述]
   - 位置: [文件路径:行号]
   - 错误: [错误信息]
   - 修复: [修复方法]

## 修复记录
- [x] [问题 1] - 已修复
- [ ] [问题 2] - 待修复

## 下一步行动
- [ ] 修复剩余问题
- [ ] 进入下一阶段

## 签名
- 验收人: [姓名]
- 日期: [YYYY-MM-DD]
```

---

## 🚫 禁止事项

### 代码质量
- ❌ 不允许忽略 TypeScript 编译错误
- ❌ 不允许提交构建失败代码
- ❌ 不允许在浏览器控制台有错误的情况下继续开发

### UI 还原
- ❌ 不允许明显的 UI 偏差（> 5px）
- ❌ 不允许颜色不一致
- ❌ 不允许字体大小不一致

### API 标注
- ❌ 不允许缺少 API 标注
- ❌ 不允许错误的 API 路径
- ❌ 不允许遗漏 WebSocket 事件标注

---

## ✅ 最终验收标准

### 功能完整性
- [ ] 五栏布局完整显示
- [ ] 域切换正常工作（5 个域）
- [ ] 搜索对话框正常工作（Ctrl+K）
- [ ] K线图表正常显示（lightweight-charts 5.0）

### 代码质量
- [ ] TypeScript 编译零错误
- [ ] Vite 构建成功
- [ ] 浏览器控制台零错误

### UI 还原度
- [ ] 与 V5.2 设计稿对比，相似度 > 95%
- [ ] 所有间距和颜色一致

### API 标注
- [ ] 所有组件都有 API 标注
- [ ] API 路径与 `docs/V5升级对照表-现有API核对_V5.2.md` 一致

### 文档完整性
- [ ] README.md 完整
- [ ] COMPLETION_REPORT.md 完整
- [ ] ACCEPTANCE_PROCESS.md 完整（本文档）

---

## 📞 问题升级

如果验收过程中遇到无法解决的问题：
1. 记录问题到 `ACCEPTANCE_REPORT.md`
2. 截图错误信息
3. 联系项目管理员
4. 等待解决方案

**不要**在问题未解决的情况下继续开发。

---

**最后更新**: 2026-06-26
**版本**: 1.0
