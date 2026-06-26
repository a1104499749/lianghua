/**
 * App — 主应用组件
 * 布局: 5-Column CSS Grid
 *   [TopBar (span all)]
 *   [LeftSidebar | DomainNav | DomainPanel | CenterPanel | RightPanel]
 *
 * 功能:
 *   - Ctrl+K 打开搜索对话框
 *   - T 键切换主题
 *   - 点击 DomainNav 切换领域面板
 *
 * 注意: 此项目为离线预览版，所有数据均为 Mock，不连接后端 API
 * API 接口已在各组件代码中以 @api 注释标注
 */
import React, { useEffect } from 'react'
import { TopBar } from './app/layout/TopBar'
import { LeftSidebar } from './app/layout/LeftSidebar'
import { DomainNav } from './app/layout/DomainNav'
import { DomainPanel } from './app/layout/DomainPanel'
import { CenterPanel } from './app/layout/CenterPanel'
import { RightPanel } from './app/layout/RightPanel'
import { SearchDialog } from './shared/components/SearchDialog'
import { AppProvider, useAppContext } from './app/AppContext'

function AppInner() {
  const { searchOpen, setSearchOpen, toggleTheme } = useAppContext()

  // 全局快捷键
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      // Ctrl+K / Cmd+K → 搜索
      if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
        e.preventDefault()
        setSearchOpen(!searchOpen)
      }
      // T 键 → 切换主题（不在输入框中时）
      if (e.key === 't' && !e.ctrlKey && !e.metaKey &&
          !(e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement)) {
        toggleTheme()
      }
    }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [searchOpen, setSearchOpen, toggleTheme])

  return (
    <div className="app-shell">
      <TopBar />
      <LeftSidebar />
      <DomainNav />
      <DomainPanel />
      <CenterPanel />
      <RightPanel />

      {/* 搜索对话框 (Ctrl+K) */}
      {searchOpen && <SearchDialog onClose={() => setSearchOpen(false)} />}
    </div>
  )
}

export default function App() {
  return (
    <AppProvider>
      <AppInner />
    </AppProvider>
  )
}
