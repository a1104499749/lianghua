/**
 * ThemeProvider — 三主题切换 Provider（v3-dark / v5-dark / light）
 *
 * 依据：
 *   - docs/V5主题与UI架构深度分析_V5.2.md §6.5（P1：主题切换机制）
 *   - docs/前端UI架构与升级方案优劣势评估.md §3.1（CSS 变量实现主题切换）
 *
 * 设计：
 *   1. 持久化到 localStorage（'lianghua:theme'）
 *   2. 通过 documentElement.dataset.theme 切换主题（v3 / v5 / light）
 *   3. 通过 CustomEvent 'lianghua:theme-change' 通知 Lightweight Charts 等需要手动同步的组件
 *
 * 三种主题：
 *   - v3-dark: V3 蓝调深色主题（TradingView 风格，#0A0E27 深蓝底 + #0066FF 蓝色强调）
 *   - v5-dark: V5 金黑专业终端（#050508 纯黑底 + #D4A017 琥珀强调）【默认】
 *   - light: 浅色主题变体
 *
 * 注意：CSS 变量必须在 theme.css 的 [data-theme="v3"] / [data-theme="v5"] / .light 选择器中定义。
 */
import { useLocalStorage } from '@shared/hooks/useLocalStorage';
import React, { createContext, useCallback, useContext, useEffect, useMemo } from 'react';

export type ThemeMode = 'v3-dark' | 'v5-dark' | 'light';

interface ThemeContextValue {
  /** 当前主题模式 */
  theme: ThemeMode;
  /** 设置主题 */
  setTheme: (theme: ThemeMode) => void;
  /** 切换主题（v3 ↔ v5 循环） */
  toggleTheme: () => void;
}

const ThemeContext = createContext<ThemeContextValue | null>(null);

export interface ThemeProviderProps {
  children: React.ReactNode;
}

/** 主题循环顺序：v3 → v5 → v3 */
const THEME_CYCLE: ThemeMode[] = ['v3-dark', 'v5-dark'];

export const ThemeProvider: React.FC<ThemeProviderProps> = ({ children }) => {
  const [theme, setThemeState] = useLocalStorage<ThemeMode>('lianghua:theme', 'v5-dark');

  // 应用主题到 documentElement，并派发自定义事件
  const applyTheme = useCallback((next: ThemeMode) => {
    if (typeof document === 'undefined') return;
    const root = document.documentElement;

    // 移除旧的主题标记
    root.removeAttribute('data-theme');
    root.classList.remove('dark', 'light', 'theme-v3', 'theme-v5');

    if (next === 'light') {
      root.classList.add('light');
    } else {
      root.classList.add('dark');
      if (next === 'v3-dark') {
        root.setAttribute('data-theme', 'v3');
        root.classList.add('theme-v3');
      } else {
        root.setAttribute('data-theme', 'v5');
        root.classList.add('theme-v5');
      }
    }

    // 派发主题变更事件，Lightweight Charts 等组件可监听此事件重渲染
    window.dispatchEvent(new CustomEvent<ThemeMode>('lianghua:theme-change', { detail: next }));
  }, []);

  // 主题变化时同步 class
  useEffect(() => {
    applyTheme(theme);
  }, [theme, applyTheme]);

  const setTheme = useCallback((next: ThemeMode) => {
    setThemeState(next);
  }, [setThemeState]);

  // 切换主题：v3 ↔ v5 循环（浅色保持不变）
  const toggleTheme = useCallback(() => {
    setThemeState((prev) => {
      if (prev === 'light') return prev; // 浅色不参与循环
      const idx = THEME_CYCLE.indexOf(prev);
      return THEME_CYCLE[(idx + 1) % THEME_CYCLE.length];
    });
  }, [setThemeState]);

  const value = useMemo(() => ({ theme, setTheme, toggleTheme }), [theme, setTheme, toggleTheme]);

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
};

/** useTheme — 获取当前主题与切换方法 */
export function useTheme(): ThemeContextValue {
  const ctx = useContext(ThemeContext);
  if (!ctx) {
    throw new Error('[useTheme] 必须在 <ThemeProvider> 内部使用');
  }
  return ctx;
}

/** 工具函数：判断当前是否为 V3 主题 */
export function useIsV3Theme(): boolean {
  const { theme } = useTheme();
  return theme === 'v3-dark';
}

/** 工具函数：读取 CSS 变量值（供 Lightweight Charts 等需要 hex 颜色的库使用） */
export function readCssVar(varName: string, fallback: string): string {
  if (typeof window === 'undefined') return fallback;
  const value = getComputedStyle(document.documentElement).getPropertyValue(varName).trim();
  if (!value) return fallback;
  // HSL 变量（如 "210 100% 50%"）需要包装为 hsl()
  if (/^\d/.test(value) && value.includes('%')) {
    return `hsl(${value})`;
  }
  return value;
}
