import React from 'react'

const CenterPanel: React.FC = () => {
  return (
    <div className="center-panel">
      <div className="center-header">
        <div style={{display: 'flex', alignItems: 'center', gap: '12px'}}>
          <span style={{fontSize: 'var(--text-md)', fontWeight: 600}}>SZ.000725 京东方A</span>
          <span style={{fontSize: 'var(--text-sm)', fontFamily: 'var(--font-mono)', color: 'var(--market-up)'}}>7.07 +4.43%</span>
        </div>
        <div style={{display: 'flex', gap: '8px'}}>
          <button style={{padding: '4px 12px', background: 'transparent', border: '1px solid var(--border-2)', borderRadius: 'var(--radius-sm)', color: 'var(--text-secondary)', cursor: 'pointer', fontSize: 'var(--text-sm)'}}>
            日线
          </button>
          <button style={{padding: '4px 12px', background: 'transparent', border: '1px solid var(--border-2)', borderRadius: 'var(--radius-sm)', color: 'var(--text-secondary)', cursor: 'pointer', fontSize: 'var(--text-sm)'}}>
            周线
          </button>
          <button style={{padding: '4px 12px', background: 'transparent', border: '1px solid var(--border-2)', borderRadius: 'var(--radius-sm)', color: 'var(--text-secondary)', cursor: 'pointer', fontSize: 'var(--text-sm)'}}>
            月线
          </button>
        </div>
      </div>
      
      <div className="center-content" style={{display: 'flex', alignItems: 'center', justifyContent: 'center'}}>
        <div style={{textAlign: 'center', color: 'var(--text-tertiary)'}}>
          <div style={{fontSize: '48px', marginBottom: '16px'}}>📈</div>
          <div style={{fontSize: 'var(--text-lg)', marginBottom: '8px'}}>K线图表区域</div>
          <div style={{fontSize: 'var(--text-sm)'}}>Phase 2 将集成 Lightweight Charts</div>
        </div>
      </div>
    </div>
  )
}

export default CenterPanel
