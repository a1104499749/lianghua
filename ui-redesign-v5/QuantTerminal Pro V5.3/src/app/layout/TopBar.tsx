import React from 'react'

const TopBar: React.FC = () => {
  return (
    <header className="topbar">
      <div className="topbar-left">
        <div className="logo-icon">λ</div>
        <span className="logo-title">lianghua</span>
        <span className="logo-version">v5.3</span>
      </div>
      
      <div className="topbar-center">
        <div className="tb-group">
          <div className="tb-dot"></div>
          <span className="tb-label">行情</span>
          <span className="tb-value text-up">运行中</span>
        </div>
        <div className="tb-sep"></div>
        <div className="tb-group">
          <span className="tb-value">14:30:00</span>
        </div>
      </div>
      
      <div className="topbar-right">
        <button style={{padding: '4px 12px', background: 'transparent', border: '1px solid var(--border-2)', borderRadius: 'var(--radius-sm)', color: 'var(--text-secondary)', cursor: 'pointer'}}>
          通知
        </button>
        <button style={{padding: '4px 12px', background: 'transparent', border: '1px solid var(--border-2)', borderRadius: 'var(--radius-sm)', color: 'var(--text-secondary)', cursor: 'pointer'}}>
          设置
        </button>
      </div>
    </header>
  )
}

export default TopBar
