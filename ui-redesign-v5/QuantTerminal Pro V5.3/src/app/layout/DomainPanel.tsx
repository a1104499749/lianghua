import React from 'react'
import { useAppContext } from '../AppContext'
import MarketDataPanel from '../../domains/market-data/MarketDataPanel'
import FactorPanel from '../../domains/factor/FactorPanel'
import StrategyPanel from '../../domains/strategy/StrategyPanel'
import BacktestPanel from '../../domains/backtest/BacktestPanel'
import PortfolioPanel from '../../domains/portfolio/PortfolioPanel'
import './DomainPanel.css'

const DomainPanel: React.FC = () => {
  const { activeDomain } = useAppContext()

  return (
    <section className="domain-panel-area" id="domainPanelArea">
      <div className={`dpa-panel ${activeDomain === 'market-data' ? 'active' : ''}`} id="panel-market-data">
        <MarketDataPanel />
      </div>
      <div className={`dpa-panel ${activeDomain === 'factor' ? 'active' : ''}`} id="panel-factor">
        <FactorPanel />
      </div>
      <div className={`dpa-panel ${activeDomain === 'strategy' ? 'active' : ''}`} id="panel-strategy">
        <StrategyPanel />
      </div>
      <div className={`dpa-panel ${activeDomain === 'backtest' ? 'active' : ''}`} id="panel-backtest">
        <BacktestPanel />
      </div>
      <div className={`dpa-panel ${activeDomain === 'portfolio' ? 'active' : ''}`} id="panel-portfolio">
        <PortfolioPanel />
      </div>
      {/* 其他面板（监控、报告、风控）可以在后续添加 */}
    </section>
  )
}

export default DomainPanel
