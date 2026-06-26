/**
 * DepthSettingsPanel — 边缘暗角深度调节面板
 *
 * 放置在 RightPanel 顶部，提供三个滑块实时调节边缘暗角效果:
 *   - Edge Range   (边缘暗区厚度 0-40%)
 *   - Edge Intensity (边缘对比度 0-1)
 *   - Edge Softness (过渡柔和度 0-1)
 *
 * 调节时通过 CSS 变量覆盖全局生效，即时预览。
 */
import React, { useState, useCallback, useEffect } from 'react'
import { useAppContext } from '../../app/AppContext'
import {
  createRuntimeConfig,
  generateVignetteCSS,
  VIGNETTE_PRESETS_V5,
  VIGNETTE_PRESETS_V4,
  type VignetteConfig,
} from '../utils/depthGradient'

/** 各级别默认的 baseColor 和 edgeDarken（按主题） */
const THEME_BASES: Record<string, { baseColor: string; edgeDarken: [number, number, number] }> = {
  v5: { baseColor: '#0a0a0f', edgeDarken: [14, 14, 22] },
  v4: { baseColor: '#0d1526', edgeDarken: [16, 20, 36] },
}

interface DepthParams {
  edgeRange: number
  edgeIntensity: number
  edgeSoftness: number
}

const DEFAULT_PARAMS: DepthParams = {
  edgeRange: 18,
  edgeIntensity: 0.4,
  edgeSoftness: 0.55,
}

export const DepthSettingsPanel: React.FC = () => {
  const { theme } = useAppContext()
  const [expanded, setExpanded] = useState(false)
  const [params, setParams] = useState<DepthParams>(DEFAULT_PARAMS)

  // 当前主题的基础色
  const base = THEME_BASES[theme] ?? THEME_BASES.v5

  // 生成运行时配置并应用到 :root CSS 变量 (带 -s/-m/-l 后缀以匹配 CSS 渐变引用)
  const applyToDOM = useCallback(
    (p: DepthParams) => {
      const root = document.documentElement
      // 为三个级别分别生成 CSS 变量，按比例缩放
      const levels = [
        { suffix: 's', rangeMult: 0.65, intensityMult: 0.6 },   // subtle: 更弱
        { suffix: 'm', rangeMult: 1.0, intensityMult: 1.0 },     // medium: 用户设定值
        { suffix: 'l', rangeMult: 1.35, intensityMult: 1.3 },    // strong: 更强
      ]
      levels.forEach(({ suffix, rangeMult, intensityMult }) => {
        const config = createRuntimeConfig(
          base.baseColor,
          base.edgeDarken,
          p.edgeRange * rangeMult,
          p.edgeIntensity * intensityMult,
          p.edgeSoftness,
        )
        const vars = generateVignetteCSS(config)
        // 映射通用名 → 带后缀名
        const mapping: Record<string, string> = {
          '--vig-base': `--vig-base-${suffix}`,
          '--vig-edge': `--vig-edge-${suffix}`,
          '--vig-mid-color': `--vig-mid-${suffix}`,
          '--vig-inner': `--vig-inner-${suffix}`,
          '--vig-mid-stop': `--vig-mid-stop-${suffix}`,
          '--vig-outer': `--vig-outer-${suffix}`,
        }
        Object.entries(vars).forEach(([key, val]) => {
          root.style.setProperty(mapping[key] ?? key, val)
        })
      })
    },
    [base],
  )

  // 参数变化时实时应用
  useEffect(() => {
    if (expanded) {
      applyToDOM(params)
    }
    return () => {
      // 折叠时不清理（保留最后设置的值）
    }
  }, [params, expanded, applyToDOM])

  /** 更新单个参数 */
  const update = (key: keyof DepthParams, value: number) => {
    setParams((prev) => ({ ...prev, [key]: value }))
  }

  /** 应用预设 */
  const applyPreset = (preset: VignetteConfig) => {
    setParams({
      edgeRange: preset.edgeRange,
      edgeIntensity: preset.edgeIntensity,
      edgeSoftness: preset.edgeSoftness,
    })
  }

  /** 重置为默认值 */
  const reset = () => {
    setParams(DEFAULT_PARAMS)
    // 清除所有自定义 CSS 变量（三个级别），恢复 CSS 默认值
    const root = document.documentElement
    ;[
      '--vig-base-s', '--vig-edge-s', '--vig-mid-s', '--vig-inner-s', '--vig-mid-stop-s', '--vig-outer-s',
      '--vig-base-m', '--vig-edge-m', '--vig-mid-m', '--vig-inner-m', '--vig-mid-stop-m', '--vig-outer-m',
      '--vig-base-l', '--vig-edge-l', '--vig-mid-l', '--vig-inner-l', '--vig-mid-stop-l', '--vig-outer-l',
    ].forEach((k) => root.style.removeProperty(k))
  }

  const presets = theme === 'v5' ? VIGNETTE_PRESETS_V5 : VIGNETTE_PRESETS_V4

  // 预览用的 vignette 背景
  const previewConfig = createRuntimeConfig(
    base.baseColor,
    base.edgeDarken,
    params.edgeRange,
    params.edgeIntensity,
    params.edgeSoftness,
  )
  const vars = generateVignetteCSS(previewConfig)
  const previewBg = `radial-gradient(circle at center,
    ${vars['--vig-base']} 0%, ${vars['--vig-base']} ${vars['--vig-inner']},
    ${vars['--vig-mid-color']} ${vars['--vig-mid-stop']},
    ${vars['--vig-edge']} ${vars['--vig-outer']},
    ${vars['--vig-edge']} 100%)`

  return (
    <div className="rp-section" style={{ borderBottom: '1px solid var(--border-1)' }}>
      {/* 标题栏 — 点击展开/折叠 */}
      <div
        className="rp-sectitle"
        style={{
          cursor: 'pointer',
          userSelect: 'none',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
        }}
        onClick={() => setExpanded((v) => !v)}
      >
        <span>🎨 深度调节</span>
        <span
          style={{
            fontSize: 10,
            transition: 'transform 200ms',
            transform: expanded ? 'rotate(180deg)' : 'rotate(0deg)',
            display: 'inline-block',
          }}
        >
          ▼
        </span>
      </div>

      {expanded && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10, paddingTop: 4 }}>
          {/* 预览窗 */}
          <div
            style={{
              width: '100%',
              height: 70,
              borderRadius: 'var(--radius-sm)',
              border: '1px solid var(--border-2)',
              overflow: 'hidden',
              position: 'relative',
              background: previewBg,
            }}
          >
            {/* 预览窗内的示意文字 */}
            <div
              style={{
                position: 'absolute',
                inset: 0,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                fontSize: 11,
                color: 'var(--text-tertiary)',
                pointerEvents: 'none',
              }}
            >
              实时预览 · 边缘暗角效果
            </div>
            {/* 边缘标注线 */}
            <svg
              style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', pointerEvents: 'none' }}
            >
              <rect
                x="0"
                y="0"
                width="100%"
                height="100%"
                fill="none"
                stroke="rgba(255,255,255,0.08)"
                strokeWidth={1}
                rx="3"
              />
            </svg>
          </div>

          {/* 预设快捷按钮 */}
          <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap' }}>
            {Object.entries(presets)
              .filter(([k]) => k !== 'none')
              .map(([key, preset]) => (
                <button
                  key={key}
                  onClick={() => applyPreset(preset.config)}
                  className="dp-haction"
                  style={{
                    fontSize: 10,
                    padding: '3px 8px',
                    flex: '1 1 auto',
                    minWidth: 0,
                    background:
                      params.edgeRange === preset.config.edgeRange &&
                      Math.abs(params.edgeIntensity - preset.config.edgeIntensity) < 0.05
                        ? 'var(--accent-bg)'
                        : undefined,
                    color:
                      params.edgeRange === preset.config.edgeRange &&
                      Math.abs(params.edgeIntensity - preset.config.edgeIntensity) < 0.05
                        ? 'var(--accent)'
                        : undefined,
                    borderColor:
                      params.edgeRange === preset.config.edgeRange &&
                      Math.abs(params.edgeIntensity - preset.config.edgeIntensity) < 0.05
                        ? 'var(--accent-border)'
                        : undefined,
                  }}
                >
                  {preset.name}
                </button>
              ))}
            <button onClick={reset} className="dp-haction" style={{ fontSize: 10, padding: '3px 8px' }}>
              重置
            </button>
          </div>

          {/* Edge Range 滑块 */}
          <SliderRow
            label="边缘厚度"
            value={params.edgeRange}
            min={0}
            max={40}
            step={1}
            unit="%"
            desc="越大面积变暗"
            onChange={(v) => update('edgeRange', v)}
          />

          {/* Edge Intensity 滑块 */}
          <SliderRow
            label="对比强度"
            value={params.edgeIntensity}
            min={0}
            max={1}
            step={0.05}
            unit=""
            desc="边缘有多暗"
            onChange={(v) => update('edgeIntensity', v)}
          />

          {/* Edge Softness 滑块 */}
          <SliderRow
            label="过渡柔和"
            value={params.edgeSoftness}
            min={0}
            max={1}
            step={0.05}
            unit=""
            desc="突变↔柔和渐变"
            onChange={(v) => update('edgeSoftness', v)}
          />

          {/* 应用提示 */}
          <div
            style={{
              fontSize: 10,
              color: 'var(--text-tertiary)',
              textAlign: 'center',
              paddingTop: 2,
            }}
          >
            调节自动生效 · 切换主题时自动适配
          </div>
        </div>
      )}
    </div>
  )
}

/* ---- 内部: 滑块行 ---- */
function SliderRow({
  label,
  value,
  min,
  max,
  step,
  unit,
  desc,
  onChange,
}: {
  label: string
  value: number
  min: number
  max: number
  step: number
  unit: string
  desc: string
  onChange: (v: number) => void
}) {
  return (
    <div>
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'baseline',
          marginBottom: 3,
        }}
      >
        <span style={{ fontSize: 11, color: 'var(--text-secondary)' }}>{label}</span>
        <span style={{ fontSize: 11, fontFamily: 'var(--font-mono)', color: 'var(--text-gold)' }}>
          {typeof value === 'number' && step < 1 ? value.toFixed(2) : value}
          {unit}
        </span>
      </div>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(parseFloat(e.target.value))}
        style={{
          width: '100%',
          height: 4,
          appearance: 'none',
          borderRadius: 2,
          outline: 'none',
          background: `linear-gradient(to right, var(--accent) 0%, var(--accent) ${
            ((value - min) / (max - min)) * 100
          }%, var(--border-2) ${((value - min) / (max - min)) * 100}%, var(--border-2) 100%)`,
          cursor: 'pointer',
        }}
      />
      <div style={{ fontSize: 9, color: 'var(--text-disabled)', marginTop: 1 }}>{desc}</div>
    </div>
  )
}
