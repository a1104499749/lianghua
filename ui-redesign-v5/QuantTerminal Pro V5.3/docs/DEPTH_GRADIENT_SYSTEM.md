# Radial Depth Gradient — 深度渐变系统

## 一、可行性分析: 完全可行 ✅

### 技术栈匹配

| 能力 | 当前技术栈 | 支持情况 |
|------|-----------|---------|
| `radial-gradient()` | CSS3 (所有现代浏览器) | ✅ 原生支持 |
| CSS 自定义属性 (`--var`) | CSS Variables | ✅ 原生支持 |
| TypeScript 类型安全 | TS 5.x | ✅ 完整类型 |
| Vite HMR 热更新 | Vite 6.x | ✅ 即时预览 |
| 运行时开销 | **纯 CSS，零 JS** | ✅ 无性能损耗 |

### 核心原理

```
radial-gradient(circle at center,
  [中心亮色] 0%,           ← 红色区域 (你的图中)
  [中心亮色] [distance]%,  ← 红色边界
  [边缘暗色] [distance+falloff]%,  ← 橙色过渡带 (你的图中)
  [边缘暗色] 100%          ← 橙色边界到边缘
)
```

**三个参数控制一切**:

```
参数 1: Distance (距离) ───────────┐
  范围: 10% ~ 90%                  │
  小值(10-30): 中心亮区紧凑 → 边缘很快变暗 → "聚光灯效果"     │
  大值(60-90): 中心亮区扩散 → 整体偏亮 → "柔光箱效果"        │
  你的图: 红框大小 = distance                              │
                                   │
参数 2: Intensity (对比强度) ──────┤
  范围: 0.0 ~ 1.0                  │
  低值(0-0.3): 几乎看不出 → "微妙层次"                       │
  中值(0.4-0.7): 明显立体 → "标准深度"                      │
  高值(0.8-1.0): 强烈凹陷感 → "强立体"                       │
  你的图: 红色亮度 vs 橙色暗度的差距 = intensity            │
                                   │
参数 3: Falloff (过渡带宽) ─────────┤
  范围: 5% ~ 50%                   │
  小值(5-15): 锐利突变 → "硬边切割感"                       │
  中值(18-25): 自然过渡 → "标准"                            │
  大值(30-50): 极柔和 → "空气刷渐变"                        │
  你的图: 红框→橙框之间的距离 = falloff                     │
                                   ▼
```

## 二、文件清单

### 核心工具
| 文件 | 用途 |
|------|------|
| `src/shared/utils/depthGradient.ts` | TypeScript 工具函数 (类型定义 + 预设配置 + CSS 生成器) |

### 生成脚本
| 文件 | 用途 |
|------|------|
| `scripts/generate-depth-css.ts` | Node.js 脚本，生成/预览不同参数的 CSS 输出 |

### 集成位置
| 文件 | 变更内容 |
|------|---------|
| `src/styles/main.css` | V5/V4 各添加 12 个深度变量 + 6 个工具类 + 7 个面板应用深度渐变 |

## 三、使用方法

### 方法 1: 直接用预设类名 (推荐)

```tsx
// 在组件中直接加 class
<div className="sidebar depth-v5-subtle">   {/* V5 微妙 */}
<div className="domain-panel depth-v4-medium"> {/* V4 标准 */}
<div className="kline-area depth-v5-strong">   {/* V5 强深度 */}
```

**可用类名**:
- `.depth-v5-subtle` / `.depth-v5-medium` / `.depth-v5-strong`
- `.depth-v4-subtle` / `.depth-v4-medium` / `.depth-v4-strong`
- `.depth-btn-inset` (按钮内凹) / `.depth-btn-raised` (按钮凸起)

### 方法 2: 用 CSS 变量自定义

```css
.my-panel {
  background: radial-gradient(circle at center,
    var(--depth-center-m) 0%,
    var(--depth-center-m) var(--depth-inner-m),
    var(--depth-edge-m)   var(--depth-outer-m),
    var(--depth-edge-m)   100%
  );
}
```

### 方法 3: 用脚本生成新参数组合

```bash
# 自定义参数: distance=35, intensity=0.8, falloff=15
npx tsx scripts/generate-depth-css.ts --custom 35,0.8,15

# 只看 V5 预设
npx tsx scripts/generate-depth-css.ts --theme v5

# 只看 V4 预设
npx tsx scripts/generate-depth-css.ts --theme v4
```

### 方法 4: TypeScript 动态生成 (运行时)

```tsx
import { generateDepthBackground, DEPTH_PRESETS_V5 } from '@/shared/utils/depthGradient'

const style = { background: generateDepthBackground(DEPTH_PRESETS_V5.medium.config) }
<div style={style}>...</div>
```

## 四、当前面板的深度分配

| 面板 | V5 深度 | V4 深度 | 理由 |
|------|---------|---------|------|
| TopBar | subtle (-s) | subtle (-s) | 窄条，太深会喧宾夺主 |
| LeftSidebar | subtle (-s) | subtle (-s) | 列表区，需要可读性 |
| DomainNav | subtle (-s) | subtle (-s) | 图标栏，窄 |
| DomainPanel | **medium (-m)** | **medium (-m)** | 主操作面板 |
| CenterPanel (K线) | **strong (-l)** | **strong -l** | 视觉焦点，最强深度 |
| RightPanel | subtle (-s) | subtle (-s) | 信息展示区 |
| Toolbar | subtle (-s) | subtle (-s) | 操作工具条 |

## 五、调参指南

### "V3 太蓝了，不舒服" 的解决方向

如果当前蓝色太纯/太均匀:

1. **降低 intensity** (0.8→0.5): 让中心和边缘的对比减弱
2. **增大 distance** (35%→55%): 让亮区更大，整体不那么"聚焦"
3. **增大 falloff** (16%→35%): 让过渡更柔和，减少突兀感
4. **调整 centerBoost 的蓝色通道**: 降低 B 通道增量 `[20,30,60]` → `[14,20,40]`

### 快速调参流程

```bash
# 1. 试一个更柔和的组合
npx tsx scripts/generate-depth-css.ts --custom 55,0.45,32

# 2. 把输出的 CSS 复制到 main.css 对应主题的 --depth-* 变量

# 3. 刷新浏览器看效果 (HMR 自动更新)
```
