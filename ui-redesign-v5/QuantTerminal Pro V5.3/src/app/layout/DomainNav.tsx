/**
 * DomainNav — 领域导航 (垂直图标条)
 * 功能: 切换 5 个领域面板
 *
 * 图标映射:
 *   market    → 市场数据 (K线/行情)
 *   factor    → 因子研究 (因子库/表达式)
 *   strategy  → 策略配置 (参数/信号)
 *   backtest  → 回测分析 (报告/指标)
 *   portfolio → 组合管理 (持仓/风险)
 */
import React from 'react'
import { useAppContext } from '../AppContext'

const DOMAINS = [
  { id: 'market' as const, icon: '📊', label: '行情' },
  { id: 'factor' as const, icon: '🧮', label: '因子' },
  { id: 'strategy' as const, icon: '⚙️', label: '策略' },
  { id: 'backtest' as const, icon: '📈', label: '回测' },
  { id: 'portfolio' as const, icon: '💼', label: '组合' },
]

export const DomainNav: React.FC = () => {
  const { activeDomain, setActiveDomain } = useAppContext()

  return (
    <nav className="domain-nav-strip">
      {DOMAINS.map(d => (
        <button
          key={d.id}
          className={`dns-btn ${activeDomain === d.id ? 'active' : ''}`}
          onClick={() => setActiveDomain(d.id)}
          title={d.label}
        >
          <span className="dns-icon">{d.icon}</span>
          <span className="dns-label">{d.label}</span>
        </button>
      ))}
    </nav>
  )
}
