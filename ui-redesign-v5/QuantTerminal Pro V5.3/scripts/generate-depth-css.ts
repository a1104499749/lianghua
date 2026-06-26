/**
 * ============================================================
 * generate-depth-css.ts — 深度渐变 CSS 生成脚本
 * ============================================================
 *
 * 用法:
 *   npx tsx scripts/generate-depth-css.ts              # 打印所有预设
 *   npx tsx scripts/generate-depth-css.ts --theme v5     # 只看 V5 预设
 *   npx tsx scripts/generate-depth-css.ts --theme v4     # 只看 V4 预设
 *   npx tsx scripts/generate-depth-css.ts --custom 45,0.65,20  # 自定义参数
 *
 * 参数格式: --custom <distance>,<intensity>,<falloff>
 *   distance:   10-90 (中心亮区半径)
 *   intensity:  0-1   (对比强度)
 *   falloff:    5-50  (过渡带宽)
 *
 * 输出: 可直接复制到 main.css 的 CSS 规则
 * ============================================================
 */

import {
  DEPTH_PRESETS_V5,
  DEPTH_PRESETS_V4,
  generateDepthCSSRule,
  type DepthConfig,
} from '../src/shared/utils/depthGradient.ts'

const args = process.argv.slice(2)
const themeFlag = args.find((a) => a === '--theme' || a === '-t')
const customFlag = args.find((a) => a === '--custom' || a === '-c')
const themeValue = args[args.indexOf(themeFlag ?? '') + 1]
const customValue = args[args.indexOf(customFlag ?? '') + 1]

function printHeader(title: string) {
  console.log('\n╔' + '═'.repeat(62) + '╗')
  console.log(`║ ${title.padEnd(60)}║`)
  console.log('╚' + '═'.repeat(62) + '╝\n')
}

function printPreset(preset: { name: string; description: string; config: DepthConfig }, selector: string) {
  const rule = generateDepthCSSRule(selector, preset.config)
  const cfg = preset.config
  console.log(`/* ${preset.name}: ${preset.description} */`)
  console.log(`/* distance=${cfg.distance}% | intensity=${cfg.intensity} | falloff=${cfg.falloff}% */`)
  console.log(rule)
  console.log()
}

// ---- Mode 1: 自定义参数 ----
if (customValue) {
  printHeader('Custom Depth Gradient')
  const [dStr, iStr, fStr] = customValue.split(',')
  const d = Math.max(10, Math.min(90, parseInt(dStr) || 45))
  const i = Math.max(0, Math.min(1, parseFloat(iStr) || 0.6))
  const f = Math.max(5, Math.min(50, parseInt(fStr) || 20))

  // 默认 V5 配色
  const customConfig: DepthConfig = {
    baseColor: '#0f0f16',
    centerBoost: [18, 18, 28],
    edgeDarken: [6, 6, 10],
    distance: d,
    intensity: i,
    falloff: f,
  }

  const rule = generateDepthCSSRule('.depth-panel-custom', customConfig)
  console.log(`/* Custom: distance=${d}% | intensity=${i.toFixed(2)} | falloff=${f}% */`)
  console.log(rule)
  process.exit(0)
}

// ---- Mode 2: 按主题输出预设 ----

if (!themeValue || themeValue === 'v5') {
  printHeader('V5 黑曜橙 — Depth Gradient Presets')

  Object.entries(DEPTH_PRESETS_V5).forEach(([key, preset], idx) => {
    const selector = `.depth-v5-${key}`
    printPreset(preset, selector)
  })
}

if (!themeValue || themeValue === 'v4') {
  printHeader('V4 量子蓝 — Depth Gradient Presets')

  Object.entries(DEPTH_PRESETS_V4).forEach(([key, preset]) => {
    const selector = `.depth-v4-${key.replace(/([A-Z])/g, '-$1').toLowerCase()}`
    printPreset(preset, selector)
  })
}

// ---- 用法提示 ----
printHeader('Usage')
console.log(`
  npx tsx scripts/generate-depth-css.ts                    # All presets
  npx tsx scripts/generate-depth-css.ts --theme v5          # V5 only
  npx tsx scripts/generate-depth-css.ts --theme v4          # V4 only
  npx tsx scripts/generate-depth-css.ts --custom 35,0.8,15  # Custom params

  Parameters:
    distance  10-90   Center bright area radius (smaller = tighter)
    intensity 0-1     Contrast between center & edge
    falloff   5-50    Transition zone width (smaller = sharper)
`.trim() + '\n')
