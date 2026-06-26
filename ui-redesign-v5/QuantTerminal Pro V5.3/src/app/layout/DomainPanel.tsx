/**
 * DomainPanel — 领域面板容器
 * 功能: 根据 activeDomain 渲染对应的面板组件
 *
 * 面板与 API 映射:
 *   market    → MarketDataPanel  @api /api/v1/market/*, WS: kline_update, tick_quote
 *   factor    → FactorPanel      @api /api/v1/factors/*, WS: factor_result
 *   strategy  → StrategyPanel    @api /api/v1/strategies/*, WS: signal_event
 *   backtest  → BacktestPanel    @api /api/v1/backtest/*,  WS: backtest_progress
 *   portfolio → PortfolioPanel   @api /api/v1/portfolio/*, WS: position_update
 */
import React from 'react'
import { useAppContext } from '../AppContext'
import { MarketDataPanel } from '../../domains/market-data/MarketDataPanel'
import { FactorPanel } from '../../domains/factor/FactorPanel'
import { StrategyPanel } from '../../domains/strategy/StrategyPanel'
import { BacktestPanel } from '../../domains/backtest/BacktestPanel'
import { PortfolioPanel } from '../../domains/portfolio/PortfolioPanel'

const panels = {
  market: MarketDataPanel,
  factor: FactorPanel,
  strategy: StrategyPanel,
  backtest: BacktestPanel,
  portfolio: PortfolioPanel,
}

export const DomainPanel: React.FC = () => {
  const { activeDomain } = useAppContext()
  const Panel = panels[activeDomain]

  return (
    <section className="domain-panel-area">
      <div className="dpa-panel">
        <Panel />
      </div>
    </section>
  )
}
