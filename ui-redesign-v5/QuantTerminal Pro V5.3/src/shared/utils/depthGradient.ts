/**
 * ============================================================
 * Edge Vignette Depth System — 边缘暗角深度系统 v2
 * ============================================================
 *
 * 核心概念: "边缘暗、中心自然" 的暗角效果（类似相机 vignette）。
 *           不再有圆心亮斑！参数全部基于**边缘距离**计算。
 *
 * 视觉模型:
 *   ┌─────────────────────────┐
 *   │ ▓▓▓ 暗区(边缘) ▓▓▓▓▓▓▓▓ │  ← edgeRange 控制这个暗区的厚度
 *   │ ▓░░ 过渡带 ░░░░░░░░░▓ │  ← edgeSoftness 控制过渡柔和度
 *   │ ░                      ░ │
 *   │ ░    自然底色区域       ░ │  ← 中心大部分区域 = 原始背景色，无修饰
 *   │ ░      (无渐变)        ░ │
 *   │ ▓░░ 过渡带 ░░░░░░░░░▓ │
 *   │ ▓▓▓ 暗区(边缘) ▓▓▓▓▓▓▓▓ │
 *   └─────────────────────────┘
 *
 * 三个核心参数（全部以"边缘"为参考点）:
 *   1. edgeRange   (0-40%)  — 暗区从边缘向内延伸的厚度
 *                           越大=暗区越宽, 越小=仅边缘微微变暗
 *   2. edgeIntensity (0-1)  — 边缘 vs 中心的明暗对比强度
 *                           0=无效果, 0.3=微妙, 0.7=明显, 1.0=强烈暗角
 *   3. edgeSoftness (0-1)   — 暗→亮 过渡的柔和度
 *                           0=硬切(突变), 0.5=自然, 1=非常柔
 *
 * 技术栈: 纯 CSS radial-gradient() + React state 实时调节
 * 零额外依赖，浏览器原生渲染
 * ============================================================
 */

// ---- 类型定义 ----

export interface VignetteConfig {
  /** 面板基础底色 (hex) */
  baseColor: string

  /** 边缘暗化的 RGB 减量 [r, g, b] (最大减量, 会乘以 intensity) */
  edgeDarken: [number, number, number]

  /** edgeRange: 暗区从边缘向内延伸的厚度百分比 (0=无, 15=微妙, 30=明显, 40=很强) */
  edgeRange: number // 0-40

  /** edgeIntensity: 边缘暗化强度 (0=无效果, 1=最强) */
  edgeIntensity: number // 0.0-1.0

  /** edgeSoftness: 过渡带柔和度 (0=硬边, 0.5=标准, 1=超柔) */
  edgeSoftness: number // 0.0-1.0
}

export interface VignettePreset {
  name: string
  description: string
  config: VignetteConfig
}

// ============================================================
// 预置配置 — V5 黑曜橙
// ============================================================

export const VIGNETTE_PRESETS_V5 = {
  /** 无/极微 — TopBar、DomainNav 等薄层元素 */
  none: {
    name: '无',
    description: ' 无暗角效果',
    config: {
      baseColor: '#0a0a0f',
      edgeDarken: [0, 0, 0],
      edgeRange: 0,
      edgeIntensity: 0,
      edgeSoftness: 0.5,
    } satisfies VignetteConfig,
  },

  /** 微妙 — 侧边栏、右面板（几乎看不出，但增加层次感） */
  subtle: {
    name: 'V5 微妙',
    description: ' 仅边缘极轻微变暗',
    config: {
      baseColor: '#0a0a0f',
      edgeDarken: [8, 8, 12],
      edgeRange: 12,
      edgeIntensity: 0.25,
      edgeSoftness: 0.6,
    } satisfies VignetteConfig,
  },

  /** 标准 — DomainPanel 等主面板默认 */
  standard: {
    name: 'V5 标准',
    description: ' 边缘有可感知的层次',
    config: {
      baseColor: '#0a0a0f',
      edgeDarken: [14, 14, 22],
      edgeRange: 20,
      edgeIntensity: 0.45,
      edgeSoftness: 0.55,
    } satisfies VignetteConfig,
  },

  /** 明显 — K线图表区等焦点区域 */
  prominent: {
    name: 'V5 明显',
    description: ' 边缘明显变暗，突出中心内容',
    config: {
      baseColor: '#08080c',
      edgeDarken: [20, 20, 32],
      edgeRange: 28,
      edgeIntensity: 0.65,
      edgeSoftness: 0.5,
    } satisfies VignetteConfig,
  },

  /** 强暗角 — 全屏/特殊效果用 */
  strong: {
    name: 'V5 强',
    description: ' 强烈暗角效果',
    config: {
      baseColor: '#060609',
      edgeDarken: [28, 28, 44],
      edgeRange: 35,
      edgeIntensity: 0.85,
      edgeSoftness: 0.4,
    } satisfies VignetteConfig,
  },
}

// ============================================================
// 预置配置 — V4 量子蓝
// ============================================================

export const VIGNETTE_PRESETS_V4 = {
  /** 无 */
  none: {
    name: '无',
    description: ' 无暗角',
    config: {
      baseColor: '#0d1526',
      edgeDarken: [0, 0, 0],
      edgeRange: 0,
      edgeIntensity: 0,
      edgeSoftness: 0.5,
    } satisfies VignetteConfig,
  },

  /** 微妙毛玻璃 */
  glassSubtle: {
    name: 'V4 微妙',
    description: ' 配合毛玻璃的微弱暗角',
    config: {
      baseColor: '#0d1526',
      edgeDarken: [10, 14, 24],
      edgeRange: 14,
      edgeIntensity: 0.3,
      edgeSoftness: 0.65,
    } satisfies VignetteConfig,
  },

  /** 标准蓝调暗角 */
  standard: {
    name: 'V4 标准',
    description: ' 标准蓝紫暗角',
    config: {
      baseColor: '#0d1526',
      edgeDarken: [16, 20, 36],
      edgeRange: 22,
      edgeIntensity: 0.5,
      edgeSoftness: 0.55,
    } satisfies VignetteConfig,
  },

  /** 强立体 + 发光 */
  strongGlow: {
    name: 'V4 强立体',
    description: ' 强暗角配合发光阴影',
    config: {
      baseColor: '#0a1020',
      edgeDarken: [24, 28, 52],
      edgeRange: 30,
      edgeIntensity: 0.75,
      edgeSoftness: 0.45,
    } satisfies VignetteConfig,
  },
} as const

// ============================================================
// 工具函数
// ============================================================

function hexToRgb(hex: string): { r: number; g: number; b: number } {
  const clean = hex.replace('#', '')
  return {
    r: parseInt(clean.slice(0, 2), 16),
    g: parseInt(clean.slice(2, 4), 16),
    b: parseInt(clean.slice(4, 6), 16),
  }
}

function rgbToHex(r: number, g: number, b: number): string {
  const clamp = (v: number) => Math.max(0, Math.min(255, Math.round(v)))
  return [r, g, b].map(clamp).map(x => x.toString(16).padStart(2, '0')).join('')
}

/**
 * 生成边缘暗角的 CSS 变量对象
 *
 * 关键算法:
 *   - innerStart  = 100% - range - softness*range  (开始变暗的位置)
 *   - outerStart  = 100% - range                   (到达最大暗度的位置)
 *   - edgeColor   = baseColor - darken * intensity  (最边缘的颜色)
 *   - midColor    = baseColor 和 edgeColor 的中间色 (过渡带中间)
 */
export function generateVignetteCSS(config: VignetteConfig): Record<string, string> {
  const base = hexToRgb(config.baseColor)
  const i = Math.max(0, Math.min(1, config.edgeIntensity))
  const range = Math.max(0, Math.min(40, config.edgeRange))
  const soft = Math.max(0, Math.min(1, config.edgeSoftness))

  // 最边缘颜色 = 基础色 - 暗化量 × 强度
  const edgeR = base.r - config.edgeDarken[0] * i
  const edgeG = base.g - config.edgeDarken[1] * i
  const edgeB = base.b - config.edgeDarken[2] * i

  // 中间过渡色 (base 和 edge 的插值)
  const midR = (base.r + edgeR) / 2
  const midG = (base.g + edgeG) / 2
  const midB = (base.b + edgeB) / 2

  // 计算渐变停止点 (从边缘向内计算)
  // softnessRange = range * softness (过渡带宽度)
  const softPx = range * soft
  const innerStop = Math.max(0, 100 - range - softPx)  // 开始变暗的点
  const midStop = Math.min(98, 100 - range + softPx / 2) // 过渡中点
  const outerStop = Math.min(99, 100 - range / 3)       // 接近全暗

  return {
    '--vig-base': `#${rgbToHex(base.r, base.g, base.b)}`,
    '--vig-edge': `#${rgbToHex(edgeR, edgeG, edgeB)}`,
    '--vig-mid-color': `#${rgbToHex(midR, midG, midB)}`,
    '--vig-inner': `${innerStop}%`,
    '--vig-mid-stop': `${midStop}%`,
    '--vig-outer': `${outerStop}%`,
  }
}

/**
 * 生成完整的 background 值（用于 inline style）
 *
 * 渐变结构 (从中心到边缘):
 *   0% ~ innerStop     → baseColor (不变，中心区域完全干净)
 *   innerStop ~ midStop → base → mid (开始变暗)
 *   midStop ~ outerStop → mid → edge (继续变暗)
 *   outerStop ~ 100%     → edgeColor (最边缘保持最暗)
 */
export function generateVignetteBackground(config: VignetteConfig): string {
  const v = generateVignetteCSS(config)
  return `radial-gradient(circle at center,
    ${v['--vig-base']} 0%,
    ${v['--vig-base']} ${v['--vig-inner']},
    ${v['--vig-mid-color']} ${v['--vig-mid-stop']},
    ${v['--vig-edge']} ${v['--vig-outer']},
    ${v['--vig-edge']} 100%
  )`
}

/** 兼容旧名 */
export interface VignetteBackground extends VignetteConfig {}
export { generateVignetteCSS as generateDepthCSS }
export { generateVignetteBackground as generateDepthBackground }

/**
 * 生成 CSS 规则文本 (调试用)
 */
export function generateVignetteRule(
  selector: string,
  config: VignetteConfig,
  extraProps?: string,
): string {
  const vars = generateVignetteCSS(config)
  const props = Object.entries(vars)
    .map(([k, v]) => `  ${k}: ${v};`)
    .join('\n')

  const bg = `  background: radial-gradient(circle at center,
    var(--vig-base) 0%,
    var(--vig-base) var(--vig-inner),
    var(--vig-mid-color) var(--vig-mid-stop),
    var(--vig-edge) var(--vig-outer),
    var(--vig-edge) 100%
  );`

  return `${selector} {\n${props}\n${bg}${extraProps ? `\n${extraProps}` : ''}\n}`
}

/**
 * 从运行时参数直接生成配置 (给设置面板滑块用)
 */
export function createRuntimeConfig(
  baseColor: string,
  edgeDarken: [number, number, number],
  edgeRange: number,
  edgeIntensity: number,
  edgeSoftness: number,
): VignetteConfig {
  return { baseColor, edgeDarken, edgeRange, edgeIntensity, edgeSoftness }
}
