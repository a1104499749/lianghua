/**
 * TopBar — 顶部栏组件
 * 功能: Logo / 系统状态指示灯 / 主题切换 / 通知入口
 *
 * @api GET  /api/v1/system/status     — 系统状态 (连接状态、数据延迟等)
 * @api WS   system_status             — 系统状态实时推送
 * @api GET  /api/v1/notifications      — 通知列表
 * @api WS   notification_event         — 实时通知事件
 */
import React from 'react'
import { useAppContext } from '../AppContext'

export const TopBar: React.FC = () => {
  const { theme, toggleTheme, setSearchOpen } = useAppContext()

  return (
    <header className="topbar">
      {/* 左侧: Logo + 版本 */}
      <div className="topbar-left">
        <div className="logo-icon">Q</div>
        <span className="logo-title">Lianghua</span>
        <span className="logo-version">V5.3</span>
      </div>

      {/* 中间: 系统状态信息 */}
      <div className="topbar-center">
        <div className="tb-group">
          <span className="tb-label">行情</span>
          <span className="tb-value color-up">+14.95</span>
          <div className="tb-sep" />
          <div className="tb-dot" />
          <span className="tb-label" style={{marginLeft:4}}>实时</span>
        </div>
        <div className="tb-group">
          <span className="tb-label">延迟</span>
          <span className="tb-value">12ms</span>
          <div className="tb-sep" />
          <span className="tb-label">在线</span>
          <span className="tb-value color-down">5/5</span>
        </div>
      </div>

      {/* 右侧: 操作按钮 */}
      <div className="topbar-right">
        {/* 搜索按钮 (Ctrl+K) */}
        <button className="tb-btn" onClick={() => setSearchOpen(true)} title="搜索 (Ctrl+K)">
          ⌘K 搜索
        </button>

        {/* 主题切换按钮 */}
        <button
          className="tb-icon-btn"
          onClick={toggleTheme}
          title={`当前: ${theme === 'v5' ? 'Professional Terminal' : 'Quantum Blue'} (T 键切换)`}
        >
          {theme === 'v5' ? '🌙' : '☀️'}
        </button>

        {/* 通知按钮 */}
        <button className="tb-icon-btn" style={{position:'relative'}} title="通知">
          🔔
          <span className="notif-badge">3</span>
        </button>

        {/* 设置按钮 */}
        <button className="tb-icon-btn" title="设置">
          ⚙️
        </button>
      </div>
    </header>
  )
}
