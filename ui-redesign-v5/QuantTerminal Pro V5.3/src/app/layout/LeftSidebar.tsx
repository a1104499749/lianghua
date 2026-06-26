/**
 * LeftSidebar — 左侧栏组件
 * 功能: 股票列表 (持仓 / 自选) + 市场资讯
 *
 * @api GET  /api/v1/portfolio/positions  — 持仓列表 (代码/名称/价格/涨跌幅)
 * @api GET  /api/v1/watchlist           — 自选股列表
 * @api WS   quote_tick                 — 实逐笔行情推送 (更新价格和涨跌)
 * @api GET  /api/v1/market/news         — 市场资讯列表
 */
import React, { useState } from 'react'
import { stockListMock } from '../../mock/data'

export const LeftSidebar: React.FC = () => {
  const [activeTab, setActiveTab] = useState<'holdings' | 'watchlist'>('holdings')
  const [activeStock, setActiveStock] = useState<string | null>('SZ.000725')

  const stocks = activeTab === 'holdings' ? stockListMock.holdings : stockListMock.watchlist

  return (
    <aside className="sidebar">
      {/* Tab 切换: 持仓 / 自选 */}
      <div className="sb-header">
        <div className="sb-tabs">
          <button
            className={`sb-tab ${activeTab === 'holdings' ? 'active' : ''}`}
            onClick={() => setActiveTab('holdings')}
          >持仓</button>
          <button
            className={`sb-tab ${activeTab === 'watchlist' ? 'active' : ''}`}
            onClick={() => setActiveTab('watchlist')}
          >自选</button>
        </div>
        <div className="sb-actions">
          <button className="sb-icon-btn" title="添加">+</button>
        </div>
      </div>

      {/* 股票列表 */}
      <div className="stock-list">
        {stocks.map(s => (
          <div
            key={s.code}
            className={`si-item ${activeStock === s.code ? 'active' : ''}`}
            onClick={() => setActiveStock(s.code)}
          >
            <div
              className="si-color"
              style={{ background: s.changePercent >= 0 ? 'var(--market-up)' : 'var(--market-down)' }}
            />
            <div className="si-info">
              <span className="si-code">{s.code}</span>
              <span className="si-name">{s.name}</span>
            </div>
            <div style={{display:'flex',flexDirection:'column',alignItems:'flex-end',gap:2}}>
              <span className={`si-price ${s.changePercent >= 0 ? 'color-up' : 'color-down'}`}>
                {s.price.toFixed(2)}
              </span>
              <span className={`si-chg ${s.changePercent >= 0 ? 'color-up' : 'color-down'}`}>
                {s.changePercent >= 0 ? '+' : ''}{s.changePercent.toFixed(2)}%
              </span>
            </div>
          </div>
        ))}
      </div>

      {/* 底部: 市场资讯 */}
      {/* @api GET /api/v1/market/news — 市场资讯数据 */}
      <div className="sidebar-news">
        <div className="sn-header">
          <span className="sn-title">市场资讯</span>
        </div>
        <div className="sn-body">
          {(stockListMock.news || []).map((n, i) => (
            <div key={i} className="sn-item">
              <div className="sn-text">{n.text}</div>
              <div className="sn-time">{n.time}</div>
            </div>
          ))}
        </div>
      </div>
    </aside>
  )
}
