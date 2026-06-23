/**
 * tailwind.config.ts — Quant Terminal Pro 设计 Token
 *
 * 依据：docs/ui/06_UI设计方案_Quant_Terminal_Pro.md §3
 *   - 主色 Quantum Blue (#0066FF → #00D4FF)
 *   - 辅色 Quantum Purple (#6B00FF → #D400FF)
 *   - 中性深空背景 (#0A0E27 → #1A1F3A)
 *   - 渐变、光晕、动画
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
        border: 'hsl(var(--border))',
        input: 'hsl(var(--input))',
        ring: 'hsl(var(--ring))',
        background: 'hsl(var(--background))',
        foreground: 'hsl(var(--foreground))',
        primary: {
          DEFAULT: 'hsl(var(--primary))',
          foreground: 'hsl(var(--primary-foreground))',
        },
        secondary: {
          DEFAULT: 'hsl(var(--secondary))',
          foreground: 'hsl(var(--secondary-foreground))',
        },
        destructive: {
          DEFAULT: 'hsl(var(--destructive))',
          foreground: 'hsl(var(--destructive-foreground))',
        },
        muted: {
          DEFAULT: 'hsl(var(--muted))',
          foreground: 'hsl(var(--muted-foreground))',
        },
        accent: {
          DEFAULT: 'hsl(var(--accent))',
          foreground: 'hsl(var(--accent-foreground))',
        },
        popover: {
          DEFAULT: 'hsl(var(--popover))',
          foreground: 'hsl(var(--popover-foreground))',
        },
        card: {
          DEFAULT: 'hsl(var(--card))',
          foreground: 'hsl(var(--card-foreground))',
        },
        // Quant Terminal Pro 专属扩展
        quantum: {
          blue: '#0066FF',
          'blue-light': '#00D4FF',
          cyan: '#00D4FF', // = blue-light，strategy 领域主题色
          purple: '#6B00FF',
          'purple-light': '#D400FF',
          pink: '#D400FF', // = purple-light，report 领域主题色
          orange: '#FF8C00', // monitor 领域主题色、告警
          green: '#00C853', // = growth，portfolio 领域主题色
          growth: '#00C853',
          loss: '#FF5252',
        },
        // A股涨跌色（红涨绿跌，HK/US 由 MarketRegistry 配置反转）
        up: '#f85149',
        down: '#3fb950',
        deep: {
          space: '#0A0E27',
          'space-2': '#1A1F3A',
          surface: '#1E2340',
          border: '#2A2F4A',
        },
        text: {
          primary: '#E8EAFF',
          secondary: '#8B92B0',
          tertiary: '#6B7299', // 占位/禁用文字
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
        'gradient-primary': 'linear-gradient(135deg, #0066FF 0%, #00D4FF 100%)',
        'gradient-secondary': 'linear-gradient(135deg, #6B00FF 0%, #D400FF 100%)',
        'gradient-quantum': 'linear-gradient(135deg, #0066FF 0%, #6B00FF 50%, #D400FF 100%)',
        'gradient-dark': 'linear-gradient(180deg, #1E2340 0%, #0A0E27 100%)',
      },
      boxShadow: {
        'glow-blue': '0 0 20px rgba(0, 102, 255, 0.3), 0 0 40px rgba(0, 102, 255, 0.1)',
        'glow-purple': '0 0 20px rgba(107, 0, 255, 0.3), 0 0 40px rgba(107, 0, 255, 0.1)',
        'glow-green': '0 0 20px rgba(0, 200, 83, 0.3), 0 0 40px rgba(0, 200, 83, 0.1)',
        'glow-red': '0 0 20px rgba(255, 82, 82, 0.3), 0 0 40px rgba(255, 82, 82, 0.1)',
        card: '0 4px 24px rgba(0, 102, 255, 0.08)',
        hover: '0 8px 32px rgba(0, 102, 255, 0.15), 0 0 20px rgba(0, 102, 255, 0.1)',
        modal: '0 16px 48px rgba(0, 102, 255, 0.2), 0 0 40px rgba(0, 102, 255, 0.15)',
      },
      keyframes: {
        'gradient-shift': {
          '0%, 100%': { backgroundPosition: '0% 50%' },
          '50%': { backgroundPosition: '100% 50%' },
        },
        'alert-pulse': {
          '0%, 100%': { boxShadow: '0 0 0 0 rgba(255, 82, 82, 0.4)' },
          '50%': { boxShadow: '0 0 0 10px rgba(255, 82, 82, 0)' },
        },
        'price-flash-up': {
          '0%': { backgroundColor: 'rgba(0, 200, 83, 0.3)' },
          '100%': { backgroundColor: 'transparent' },
        },
        'price-flash-down': {
          '0%': { backgroundColor: 'rgba(255, 82, 82, 0.3)' },
          '100%': { backgroundColor: 'transparent' },
        },
        'glow-pulse': {
          '0%, 100%': { opacity: '0.6' },
          '50%': { opacity: '1' },
        },
        'fade-in': {
          '0%': { opacity: '0', transform: 'translateY(4px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        shimmer: {
          '0%': { backgroundPosition: '-200% 0' },
          '100%': { backgroundPosition: '200% 0' },
        },
      },
      animation: {
        'gradient-shift': 'gradient-shift 3s ease infinite',
        'alert-pulse': 'alert-pulse 1s ease-in-out 3',
        'price-flash-up': 'price-flash-up 0.5s ease-out',
        'price-flash-down': 'price-flash-down 0.5s ease-out',
        'glow-pulse': 'glow-pulse 2s ease-in-out infinite',
        'fade-in': 'fade-in 200ms ease-out',
        shimmer: 'shimmer 1.5s ease-in-out infinite',
      },
      spacing: {
        topbar: '56px',
        statusbar: '32px',
        sidebar: '64px',
        'sidebar-expanded': '240px',
        rightpanel: '320px',
      },
    },
  },
  plugins: [animate, forms, typography],
};

export default config;
