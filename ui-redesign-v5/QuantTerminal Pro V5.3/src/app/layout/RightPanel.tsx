import React from 'react'

const RightPanel: React.FC = () => {
  return (
    <div className="right-panel">
      <div className="right-panel-header">
        <h3 style={{fontSize: 'var(--text-md)', fontWeight: 600}}>设置</h3>
      </div>
      
      <div className="right-panel-content">
        <div style={{marginBottom: '20px'}}>
          <div style={{fontSize: 'var(--text-sm)', color: 'var(--text-secondary)', marginBottom: '12px', fontWeight: 500}}>
            主题设置
          </div>
          <div style={{display: 'flex', gap: '8px'}}>
            <button style={{flex: 1, padding: '8px', background: 'var(--surface-2)', border: '1px solid var(--accent)', borderRadius: 'var(--radius-sm)', color: 'var(--accent)', cursor: 'pointer', fontSize: 'var(--text-sm)'}}>
              深色
            </button>
            <button style={{flex: 1, padding: '8px', background: 'transparent', border: '1px solid var(--border-2)', borderRadius: 'var(--radius-sm)', color: 'var(--text-secondary)', cursor: 'pointer', fontSize: 'var(--text-sm)'}}>
              浅色
            </button>
          </div>
        </div>
        
        <div style={{marginBottom: '20px'}}>
          <div style={{fontSize: 'var(--text-sm)', color: 'var(--text-secondary)', marginBottom: '12px', fontWeight: 500}}>
            数据管理
          </div>
          <button style={{width: '100%', padding: '8px 12px', background: 'var(--surface-2)', border: '1px solid var(--border-2)', borderRadius: 'var(--radius-sm)', color: 'var(--text-primary)', cursor: 'pointer', fontSize: 'var(--text-sm)', marginBottom: '8px'}}>
            清除缓存
          </button>
          <button style={{width: '100%', padding: '8px 12px', background: 'var(--surface-2)', border: '1px solid var(--border-2)', borderRadius: 'var(--radius-sm)', color: 'var(--text-primary)', cursor: 'pointer', fontSize: 'var(--text-sm)'}}>
            导出配置
          </button>
        </div>
        
        <div>
          <div style={{fontSize: 'var(--text-sm)', color: 'var(--text-secondary)', marginBottom: '12px', fontWeight: 500}}>
            关于
          </div>
          <div style={{fontSize: 'var(--text-sm)', color: 'var(--text-tertiary)', lineHeight: 1.6}}>
            QuantTerminal Pro V5.3<br />
            离线预览版本<br />
            基于 V5.2 设计系统
          </div>
        </div>
      </div>
    </div>
  )
}

export default RightPanel
