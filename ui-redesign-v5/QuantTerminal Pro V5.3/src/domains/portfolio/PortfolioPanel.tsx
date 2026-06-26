import React, { useState } from 'react'
import { portfolioDataMock } from '../../mock/data'

type TabType = 'holdings' | 'records' | 'pnl'

export const PortfolioPanel: React.FC = () => {
  const [activeTab, setActiveTab] = useState<TabType>('holdings')
  const { overview, holdings, tradeRecords, pnlStats, stockContribution } = portfolioDataMock

  const renderHoldingsTab = () => (
    <div className="pf-tab-content" id="pftab-holdings">
      {/* 资产概览 */}
      <div className="dp-section">
        <div className="dp-sectitle">资产概览</div>
        <div className="dp-mgrid">
          <div className="dp-metric">
            <div className="dp-mlabel">总资产</div>
            <div className="dp-mvalue">¥{overview.totalAssets.toLocaleString()}</div>
          </div>
          <div className="dp-metric">
            <div className="dp-mlabel">今日盈亏</div>
            <div className="dp-mvalue text-quantum-green">+¥{overview.todayPnL.toLocaleString()}</div>
          </div>
          <div className="dp-metric">
            <div className="dp-mlabel">持仓市值</div>
            <div className="dp-mvalue">¥{overview.positionValue.toLocaleString()}</div>
          </div>
          <div className="dp-metric">
            <div className="dp-mlabel">可用现金</div>
            <div className="dp-mvalue">¥{overview.cash.toLocaleString()}</div>
          </div>
        </div>
      </div>

      {/* 当前持仓 */}
      <div className="dp-section">
        <div className="dp-sectitle">当前持仓</div>
        <div className="dp-table">
          {holdings.map((holding, idx) => (
            <div className="dp-row" key={idx}>
              <span className="dp-rlabel">{holding.stock}</span>
              <span className="dp-rvalue">{holding.quantity}股</span>
              <span className={`dp-rvalue ${holding.direction === 'up' ? 'dp-rval-up' : 'dp-rval-down'}`}>
                {holding.direction === 'up' ? '+' : ''}{holding.changePercent}%
              </span>
            </div>
          ))}
        </div>
      </div>

      {/* 快速下单 */}
      <div className="dp-section">
        <div className="dp-sectitle">快速下单</div>
        <div className="dp-form-row">
          <span className="dp-form-label">代码</span>
          <input className="dp-input" type="text" placeholder="输入股票代码" />
        </div>
        <div className="dp-form-row">
          <span className="dp-form-label">数量</span>
          <input className="dp-input" type="number" placeholder="100" />
        </div>
        <div className="dp-form-row">
          <span className="dp-form-label"></span>
          <button className="btn-trade-buy">买入</button>
          <button className="btn-trade-sell">卖出</button>
        </div>
      </div>
    </div>
  )

  const renderRecordsTab = () => (
    <div className="pf-tab-content" id="pftab-records" style={{ display: activeTab === 'records' ? 'flex' : 'none' }}>
      {/* 筛选条件 */}
      <div className="dp-section">
        <div className="dp-sectitle">筛选条件</div>
        <div className="pf-filter-bar">
          <button className="pf-filter-btn active">全部</button>
          <button className="pf-filter-btn">股票</button>
          <button className="pf-filter-btn">ETF</button>
          <button className="pf-filter-btn">仅买入</button>
          <button className="pf-filter-btn">仅卖出</button>
        </div>
      </div>

      {/* 交易记录 */}
      <div className="dp-section">
        <div className="dp-sectitle">交易记录</div>
        <div className="dp-table" id="tradeRecordList">
          {/* 表头 */}
          <div className="pf-trade-record pf-trade-record-header">
            <span className="pf-tr-date">日期</span>
            <span className="pf-tr-stock">股票</span>
            <span className="pf-tr-dir">方向</span>
            <span className="pf-tr-qty">数量</span>
            <span className="pf-tr-price">价格</span>
            <span className="pf-tr-pnl">盈亏</span>
          </div>
          {/* 数据行 */}
          {tradeRecords.map((record, idx) => (
            <div className="pf-trade-record" key={idx}>
              <span className="pf-tr-date">{record.date}</span>
              <span className="pf-tr-stock">{record.stock}</span>
              <span className={`pf-tr-dir ${record.direction === '买' ? 'buy' : 'sell'}`}>{record.direction}</span>
              <span className="pf-tr-qty">{record.quantity}</span>
              <span className="pf-tr-price">{record.price}</span>
              <span className={`pf-tr-pnl ${record.pnl ? (record.pnl > 0 ? 'up' : 'down') : ''}`}>
                {record.pnl !== null ? (record.pnl > 0 ? '+' : '') + record.pnl : '—'}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  )

  const renderPnlTab = () => (
    <div className="pf-tab-content" id="pftab-pnl" style={{ display: activeTab === 'pnl' ? 'flex' : 'none' }}>
      {/* 统计周期 */}
      <div className="dp-section">
        <div className="dp-sectitle">统计周期</div>
        <div className="pf-pnl-period-row">
          <button className="pf-pnl-period-btn">当日</button>
          <button className="pf-pnl-period-btn active">本月</button>
          <button className="pf-pnl-period-btn">近三月</button>
          <button className="pf-pnl-period-btn">今年</button>
        </div>
      </div>

      {/* 盈亏总览 */}
      <div className="dp-section">
        <div className="dp-sectitle">盈亏总览</div>
        <div className="pf-pnl-summary">
          <div className="pf-pnl-card">
            <div className="pf-pnl-card-label">累计盈亏</div>
            <div className="pf-pnl-card-value up">+¥{pnlStats.totalPnL.toLocaleString()}</div>
          </div>
          <div className="pf-pnl-card">
            <div className="pf-pnl-card-label">收益率</div>
            <div className="pf-pnl-card-value up">+{pnlStats.returnRate}%</div>
          </div>
          <div className="pf-pnl-card">
            <div className="pf-pnl-card-label">跑赢上证</div>
            <div className="pf-pnl-card-value up">+{pnlStats.outperformMarket}%</div>
          </div>
        </div>
      </div>

      {/* 个股盈亏贡献 */}
      <div className="dp-section">
        <div className="dp-sectitle">个股盈亏贡献</div>
        <div className="dp-table">
          <div className="pf-trade-record pf-trade-record-header">
            <span className="pf-tr-stock pf-tr-stock--auto">股票</span>
            <span className="pf-tr-qty">盈亏额</span>
            <span className="pf-tr-price">收益率</span>
            <span className="pf-tr-pnl">占比</span>
          </div>
          {stockContribution.map((stock, idx) => (
            <div className="pf-trade-record" key={idx}>
              <span className="pf-tr-stock">{stock.stock}</span>
              <span className={`pf-tr-qty ${stock.pnl > 0 ? 'up' : 'down'}`}>
                {stock.pnl > 0 ? '+' : ''}{stock.pnl.toLocaleString()}
              </span>
              <span className={`pf-tr-price ${stock.returnRate > 0 ? 'up' : 'down'}`}>
                {stock.returnRate > 0 ? '+' : ''}{stock.returnRate}%
              </span>
              <span className={`pf-tr-pnl ${stock.contribution > 0 ? 'up' : 'down'}`}>
                {stock.contribution > 0 ? '+' : ''}{stock.contribution}%
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  )

  return (
    <div className="dpa-panel" id="panel-portfolio">
      {/* 面板头部 */}
      <div className="dp-header">
        <div className="dp-hl">
          <div className="dp-hicon dp-hicon--cyan">💼</div>
          <span className="dp-htitle">投资组合</span>
          <span className="dp-hbadge">实时</span>
        </div>
        <button className="dp-haction">+</button>
      </div>

      {/* Tab 切换 */}
      <div className="pf-tab-bar">
        <button 
          className={`pf-tab ${activeTab === 'holdings' ? 'active' : ''}`}
          onClick={() => setActiveTab('holdings')}
        >
          持仓明细
        </button>
        <button 
          className={`pf-tab ${activeTab === 'records' ? 'active' : ''}`}
          onClick={() => setActiveTab('records')}
        >
          交易记录
        </button>
        <button 
          className={`pf-tab ${activeTab === 'pnl' ? 'active' : ''}`}
          onClick={() => setActiveTab('pnl')}
        >
          盈亏统计
        </button>
      </div>

      {/* Tab 内容 */}
      {activeTab === 'holdings' && renderHoldingsTab()}
      {activeTab === 'records' && renderRecordsTab()}
      {activeTab === 'pnl' && renderPnlTab()}
    </div>
  )
}

export default PortfolioPanel
