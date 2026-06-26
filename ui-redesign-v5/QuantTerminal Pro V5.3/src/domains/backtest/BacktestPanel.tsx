import React from 'react'
import { backtestDataMock } from '../../mock/data'

export const BacktestPanel: React.FC = () => {
  const { parameters, metrics, recentTrades } = backtestDataMock

  return (
    <div className="dpa-panel" id="panel-backtest">
      {/* 面板头部 */}
      <div className="dp-header">
        <div className="dp-hl">
          <div className="dp-hicon dp-hicon--orange">🧪</div>
          <span className="dp-htitle">回测引擎</span>
          <span className="dp-hbadge">就绪</span>
        </div>
        <button className="dp-haction">▶ 运行</button>
      </div>

      {/* 回测参数 */}
      <div className="dp-section">
        <div className="dp-sectitle">回测参数</div>
        <div className="dp-form-row">
          <span className="dp-form-label">起始日期</span>
          <input className="dp-input" type="date" defaultValue={parameters.startDate} />
        </div>
        <div className="dp-form-row">
          <span className="dp-form-label">结束日期</span>
          <input className="dp-input" type="date" defaultValue={parameters.endDate} />
        </div>
        <div className="dp-form-row">
          <span className="dp-form-label">初始资金</span>
          <input className="dp-input" type="text" defaultValue={parameters.initialCapital} />
        </div>
        <div className="dp-form-row">
          <span className="dp-form-label">模式</span>
          <input className="dp-input dp-input--muted" type="text" value={parameters.mode} readOnly />
        </div>
      </div>

      {/* 核心指标 */}
      <div className="dp-section">
        <div className="dp-sectitle">核心指标</div>
        <div className="dp-mgrid">
          <div className="dp-metric">
            <div className="dp-mlabel">总收益</div>
            <div className="dp-mvalue text-quantum-green">+{metrics.totalReturn}%</div>
          </div>
          <div className="dp-metric">
            <div className="dp-mlabel">年化收益</div>
            <div className="dp-mvalue text-quantum-green">+{metrics.annualReturn}%</div>
          </div>
          <div className="dp-metric">
            <div className="dp-mlabel">最大回撤</div>
            <div className="dp-mvalue text-destructive">{metrics.maxDrawdown}%</div>
          </div>
          <div className="dp-metric">
            <div className="dp-mlabel">Sharpe</div>
            <div className="dp-mvalue">{metrics.sharpe}</div>
          </div>
          <div className="dp-metric">
            <div className="dp-mlabel">胜率</div>
            <div className="dp-mvalue">{metrics.winRate}%</div>
          </div>
          <div className="dp-metric">
            <div className="dp-mlabel">交易次数</div>
            <div className="dp-mvalue">{metrics.tradeCount}</div>
          </div>
        </div>
      </div>

      {/* 近期交易记录 */}
      <div className="dp-section">
        <div className="dp-sectitle">近期交易记录</div>
        <div className="dp-table">
          {recentTrades.map((trade, idx) => (
            <div className="dp-row" key={idx}>
              <span className="dp-rlabel">{trade.date} {trade.direction}</span>
              <span className="dp-rvalue">{trade.stock} ×{trade.quantity}股</span>
              <span className={`dp-rvalue ${trade.direction === 'BUY' ? 'dp-rval-up' : 'dp-rval-down'}`}>
                @{trade.price}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

export default BacktestPanel
