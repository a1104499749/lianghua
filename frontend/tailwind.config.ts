/**
 * tailwind.config.ts — Quant Terminal Pro 设计 Token
 *
 * 依据：docs/ui/06_UI设计方案_Quant_Terminal_Pro.md §3
 * V5: 纯黑背景 + 琥珀单色系统，无蓝调，无彩色发光
 *
 * 集成 shadcn/ui 所需的 HSL 变量（在 src/shared/styles/theme.css 定义）。
 */

import forms from '@tailwindcss/forms';
import typography from '@tailwindcss/typography';
import type { Config } from 'tailwindcss';
import animate from 'tailwindcss-animate';

const config: Config = {
  darkMode: ['class'],
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    container: {
      center: true,
      padding: '1rem',
    },
    extend: {
      colors: {
        // ============================================================
        // V5 Design Tokens (source: theme.css CSS variables)
        // ============================================================

        // ---- 背景层 ----
        background: 'hsl(var(--bg-base))',
        'bg-base': 'hsl(var(--bg-base))',
        'bg-surface': 'hsl(var(--bg-surface))',
        'bg-elevated': 'hsl(var(--bg-elevated))',
        'bg-overlay': 'hsl(var(--bg-overlay))',
        'bg-muted': 'hsl(var(--bg-muted))',

        // ---- Surface 子层 ----
        foreground: 'hsl(var(--text-primary))',
        card: { DEFAULT: 'hsl(var(--surface-1))', foreground: 'hsl(var(--text-primary))' },
        popover: { DEFAULT: 'hsl(var(--bg-elevated))', foreground: 'hsl(var(--text-primary))' },
        surface: {
          DEFAULT: 'hsl(var(--surface-1))',
          1: 'hsl(var(--surface-1))',
          2: 'hsl(var(--surface-2))',
          3: 'hsl(var(--surface-3))',
        },

        // ---- 边框 ----
        border: {
          DEFAULT: 'hsl(var(--border-1))',
          1: 'hsl(var(--border-1))',
          2: 'hsl(var(--border-2))',
          3: 'hsl(var(--border-3))',
        },
        input: 'hsl(var(--border-2))',
        ring: 'hsl(var(--accent))',

        // ---- 文字层级 ----
        text: {
          primary: 'hsl(var(--text-primary))',
          secondary: 'hsl(var(--text-secondary))',
          tertiary: 'hsl(var(--text-tertiary))',
          disabled: 'hsl(var(--text-disabled))',
          inverse: 'hsl(var(--text-inverse))',
        },

        // ---- 强调色（琥珀单色系统）----
        primary: { DEFAULT: 'hsl(var(--accent))', foreground: 'hsl(var(--text-inverse))' },
        accent: {
          DEFAULT: 'hsl(var(--accent))',
          foreground: 'hsl(var(--text-inverse))',
          light: 'hsl(var(--accent-light))',
          dim: 'hsl(var(--accent-dim))',
        },

        // ---- 语义色 ----
        secondary: { DEFAULT: 'hsl(var(--surface-2))', foreground: 'hsl(var(--text-primary))' },
        muted: { DEFAULT: 'hsl(var(--bg-muted))', foreground: 'hsl(var(--text-secondary))' },
        destructive: { DEFAULT: 'hsl(var(--color-error))', foreground: 'hsl(var(--text-inverse))' },
        success: 'hsl(var(--color-success))',
        warning: 'hsl(var(--color-warning))',
        error: 'hsl(var(--color-error))',
        info: 'hsl(var(--color-info))',

        // ---- 市场涨跌色（中国惯例：红涨绿跌）----
        up: 'hsl(var(--market-up))',
        down: 'hsl(var(--market-down))',
        flat: 'hsl(var(--market-flat))',

        // ---- 图表色 ----
        'chart-bg': 'hsl(var(--chart-bg))',
        'chart-text': 'hsl(var(--chart-text))',
        'chart-grid': 'hsl(var(--chart-grid))',

        // ---- V4 兼容别名（quantum-* → 各主题独立色系）----
        // V3 主题下为完整多色系；V5 主题下回退到琥珀单色（在 theme.css 中定义）
        quantum: {
          blue: 'hsl(var(--quantum-blue))',
          'blue-light': 'hsl(var(--quantum-blue-light))',
          cyan: 'hsl(var(--quantum-cyan))',
          purple: 'hsl(var(--quantum-purple))',
          'purple-light': 'hsl(var(--quantum-purple-light))',
          pink: 'hsl(var(--quantum-pink))',
          orange: 'hsl(var(--quantum-orange))',
          green: 'hsl(var(--quantum-green))',
          growth: 'hsl(var(--quantum-growth))',
          loss: 'hsl(var(--quantum-loss))',
        },
        deep: {
          space: 'hsl(var(--bg-base))',
          'space-2': 'hsl(var(--bg-surface))',
          surface: 'hsl(var(--surface-1))',
          border: 'hsl(var(--border-1))',
        },
      },
      borderRadius: {
        sm: '4px',
        md: '8px',
        lg: '12px',
        xl: '16px',
      },
      fontFamily: {
        sans: ['"Inter Variable"', 'Inter', 'system-ui', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'monospace'],
        display: ['Orbitron', 'monospace'],
      },
      backgroundImage: {
        // V5: 琥珀单色渐变
        'gradient-primary': 'linear-gradient(135deg, hsl(var(--accent)) 0%, hsl(var(--accent-light)) 100%)',
        'gradient-accent': 'linear-gradient(135deg, hsl(var(--accent-dim)) 0%, hsl(var(--accent)) 100%)',
        'gradient-dark': 'linear-gradient(180deg, hsl(var(--surface-1)) 0%, hsl(var(--bg-base)) 100%)',
      },
      boxShadow: {
        // V5: 扁平无发光，仅微妙阴影
        'subtle': '0 1px 3px rgba(0,0,0,0.3)',
        'elevated': '0 4px 12px rgba(0,0,0,0.4)',
        card: '0 2px 8px rgba(0,0,0,0.2)',
        // V3 多色发光系统（V5 主题下 theme.css 中 .glow-* 类会重置为 box-shadow:none）
        'glow-blue': '0 0 15px rgba(29, 122, 252, 0.35), 0 0 45px rgba(29, 122, 252, 0.15)',
        'glow-purple': '0 0 15px rgba(153, 102, 255, 0.35), 0 0 45px rgba(153, 102, 255, 0.15)',
        'glow-green': '0 0 15px rgba(0, 238, 136, 0.35), 0 0 45px rgba(0, 238, 136, 0.15)',
        'glow-red': '0 0 15px rgba(255, 51, 51, 0.35), 0 0 45px rgba(255, 51, 51, 0.15)',
      },
      keyframes: {
        'gradient-shift': {
          '0%, 100%': { backgroundPosition: '0% 50%' },
          '50%': { backgroundPosition: '100% 50%' },
        },
        'alert-pulse': {
          '0%, 100%': { boxShadow: '0 0 0 0 rgba(255, 68, 68, 0.4)' },
          '50%': { boxShadow: '0 0 0 10px rgba(255, 68, 68, 0)' },
        },
        'price-flash-up': {
          '0%': { backgroundColor: 'rgba(255, 68, 68, 0.3)' },
          '100%': { backgroundColor: 'transparent' },
        },
        'price-flash-down': {
          '0%': { backgroundColor: 'rgba(0, 204, 102, 0.3)' },
          '100%': { backgroundColor: 'transparent' },
        },
        'pulse-dot': {
          '0%, 100%': { opacity: '1' },
          '50%': { opacity: '0.4' },
        },
        shimmer: {
          '0%': { transform: 'translateX(-100%)' },
          '100%': { transform: 'translateX(100%)' },
        },
        marquee: {
          '0%': { transform: 'translateX(0)' },
          '100%': { transform: 'translateX(-50%)' },
        },
      },
      animation: {
        'gradient-shift': 'gradient-shift 3s ease infinite',
        'alert-pulse': 'alert-pulse 1s ease-in-out 3',
        'price-flash-up': 'price-flash-up 0.5s ease-out',
        'price-flash-down': 'price-flash-down 0.5s ease-out',
        'pulse-dot': 'pulse-dot 2s ease-in-out infinite',
        shimmer: 'shimmer 1.5s ease-in-out infinite',
        marquee: 'marquee 30s linear infinite',
      },
      spacing: {
        // V5 布局尺寸（5 列 grid: 220px + 48px + 300px + 1fr + 280px）
        topbar: '44px',
        statusbar: '32px',
        'left-sidebar': '220px',
        'domain-nav': '48px',
        'domain-panel': '300px',
        'right-panel': '280px',
        'orderbook': '200px',
      },
    },
  },
  plugins: [animate, forms, typography],
};

export default config;
