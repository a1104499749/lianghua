import React from 'react'
import { useAppContext } from '../AppContext'
import './DomainNav.css'

const domains = [
  { id: 'market-data' as const, icon: '📊', label: '市场' },
  { id: 'factor' as const, icon: '🔬', label: '因子' },
  { id: 'strategy' as const, icon: '⚙️', label: '策略' },
  { id: 'backtest' as const, icon: '🧪', label: '回测' },
  { id: 'portfolio' as const, icon: '💼', label: '组合' },
  { id: 'monitor' as const, icon: '🚨', label: '监控' },
  { id: 'report' as const, icon: '📄', label: '报告' },
  { id: 'risk' as const, icon: '🛡️', label: '风控' },
]

const DomainNav: React.FC = () => {
  const { activeDomain, setActiveDomain } = useAppContext()

  return (
    <nav className="domain-nav-strip" id="domainNavStrip">
      {domains.map((domain) => (
        <button
          key={domain.id}
          className={`dns-btn ${activeDomain === domain.id ? 'active' : ''}`}
          data-domain={domain.id}
          title={domain.label}
          onClick={() => setActiveDomain(domain.id)}
        >
          <span className="dns-icon">{domain.icon}</span>
          <span className="dns-label">{domain.label}</span>
        </button>
      ))}
      <div className="dns-sep"></div>
      <button className="dns-btn dns-btn--refresh" title="刷新" onClick={() => window.location.reload()}>
        <span className="dns-icon">↻</span>
        <span className="dns-label">刷新</span>
      </button>
    </nav>
  )
}

export default DomainNav
