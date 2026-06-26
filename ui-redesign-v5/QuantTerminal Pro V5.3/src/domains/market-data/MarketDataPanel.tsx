import React from 'react'
import { marketDataMock } from '../../mock/data'

export const MarketDataPanel: React.FC = () => {
  const { indices, stockSnapshot, sectorHeatmap, marketSummary } = marketDataMock

  return (
    <>
      {/* 面板头部 */}
      <div className="dp-header">
        <div className="dp-hl">
          <div className="dp-hicon dp-hicon--blue">📊</div>
          <span className="dp-htitle">市场数据</span>
          <span className="dp-hbadge">实时</span>
        </div>
        <button className="dp-haction">⋯</button>
      </div>

      {/* 主要指数 */}
      <div className="dp-section">
        <div className="dp-sectitle">主要指数</div>
        <div className="dp-table">
          {indices.map((index, idx) => (
            <div className="dp-row" key={idx}>
              <span className="dp-rlabel">{index.name}</span>
              <span className={`dp-rvalue ${index.direction === 'up' ? 'dp-rval-up' : 'dp-rval-down'}`}>
                {index.price} {index.direction === 'up' ? '+' : ''}{index.changePercent}%
              </span>
            </div>
          ))}
        </div>
      </div>

      {/* 个股快照 */}
      <div className="dp-section">
        <div className="dp-sectitle">个股快照 — {stockSnapshot.name}</div>
        <div className="dp-mgrid">
          <div className="dp-metric">
            <div className="dp-mlabel">最新价</div>
            <div className={`dp-mvalue text-${stockSnapshot.direction}`}>{stockSnapshot.price}</div>
          </div>
          <div className="dp-metric">
            <div className="dp-mlabel">涨跌幅</div>
            <div className={`dp-mvalue text-${stockSnapshot.direction}`}>+{stockSnapshot.changePercent}%</div>
          </div>
          <div className="dp-metric">
            <div className="dp-mlabel">成交量</div>
            <div className="dp-mvalue">{stockSnapshot.volume}</div>
          </div>
          <div className="dp-metric">
            <div className="dp-mlabel">成交额</div>
            <div className="dp-mvalue">{stockSnapshot.amount}</div>
          </div>
          <div className="dp-metric">
            <div className="dp-mlabel">换手率</div>
            <div className="dp-mvalue">{stockSnapshot.turnover}</div>
          </div>
          <div className="dp-metric">
            <div className="dp-mlabel">PE(TTM)</div>
            <div className="dp-mvalue">{stockSnapshot.pe}</div>
          </div>
        </div>
      </div>

      {/* 板块热度 */}
      <div className="dp-section">
        <div className="dp-sectitle">板块热度 TOP5</div>
        <div className="dp-table">
          {sectorHeatmap.map((sector, idx) => (
            <div className="dp-row" key={idx}>
              <span className="dp-rlabel">{sector.name}</span>
              <span className={`dp-rvalue ${sector.direction === 'up' ? 'dp-rval-up' : 'dp-rval-down'}`}>
                {sector.direction === 'up' ? '+' : ''}{sector.changePercent}%
              </span>
              {sector.tag && (
                <span className={`dp-tag ${sector.tag === '领涨' ? 'dt-blue' : 'dt-red'}`}>
                  {sector.tag}
                </span>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* 市场概览 */}
      <div className="dp-section">
        <div className="dp-sectitle">市场概览</div>
        <div className="dp-mgrid">
          <div className="dp-metric">
            <div className="dp-mlabel">上涨</div>
            <div className="dp-mvalue up">{marketSummary.up}</div>
          </div>
          <div className="dp-metric">
            <div className="dp-mlabel">下跌</div>
            <div className="dp-mvalue down">{marketSummary.down}</div>
          </div>
          <div className="dp-metric">
            <div className="dp-mlabel">平盘</div>
            <div className="dp-mvalue">{marketSummary.flat}</div>
          </div>
          <div className="dp-metric">
            <div className="dp-mlabel">成交额</div>
            <div className="dp-mvalue">{marketSummary.volume}</div>
          </div>
        </div>
      </div>
    </>
  )
}

export default MarketDataPanel
