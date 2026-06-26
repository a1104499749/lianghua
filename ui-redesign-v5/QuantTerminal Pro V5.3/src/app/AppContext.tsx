/**
 * AppContext — 全局状态管理
 * 功能: 1) 当前激活的领域 (activeDomain)
 *       2) 搜索对话框开关 (searchOpen)
 *       3) 主题切换 (theme: 'v5' | 'v4')
 *
 * 主题说明:
 *   - v5 = Professional Terminal (纯黑/琥珀金, 默认)
 *   - v4 = Quantum Blue (深蓝/蓝紫毛玻璃)
 *
 * @api 此文件不涉及任何 API 调用，仅管理 UI 状态
 */
import React, { createContext, useContext, useState, useCallback, useEffect } from 'react'

type DomainType = 'market' | 'factor' | 'strategy' | 'backtest' | 'portfolio'
type ThemeType = 'v5' | 'v4'

interface AppState {
  activeDomain: DomainType
  searchOpen: boolean
  theme: ThemeType
}

interface AppActions {
  setActiveDomain: (d: DomainType) => void
  setSearchOpen: (open: boolean) => void
  toggleTheme: () => void
}

const AppContext = createContext<(AppState & AppActions) | null>(null)

/** 从 localStorage 恢复主题偏好 */
function getSavedTheme(): ThemeType {
  try { return (localStorage.getItem('qt-theme') as ThemeType) || 'v5' }
  catch { return 'v5' }
}

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<AppState>({
    activeDomain: 'market',
    searchOpen: false,
    theme: getSavedTheme(),
  })

  const setActiveDomain = useCallback((d: DomainType) =>
    setState(s => ({ ...s, activeDomain: d })), [])

  const setSearchOpen = useCallback((open: boolean) =>
    setState(s => ({ ...s, searchOpen: open })), [])

  const toggleTheme = useCallback(() => {
    setState(prev => {
      const next = prev.theme === 'v5' ? 'v4' : 'v5'
      try { localStorage.setItem('qt-theme', next) } catch {}
      return { ...prev, theme: next }
    })
  }, [])

  // 将主题应用到 <html> 的 data-theme 属性
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', state.theme)
  }, [state.theme])

  return (
    <AppContext.Provider value={{ ...state, setActiveDomain, setSearchOpen, toggleTheme }}>
      {children}
    </AppContext.Provider>
  )
}

export function useAppContext() {
  const ctx = useContext(AppContext)
  if (!ctx) throw new Error('useAppContext must be used within AppProvider')
  return ctx
}
