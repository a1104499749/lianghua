import React from 'react'

const LeftSidebar: React.FC = () => {
  const stockList = [
    { code: 'SH.600519', name: '贵州茅台', price: 1856.00, change: 2.36 },
    { code: 'SZ.000858', name: '五粮液', price: 152.30, change: -1.12 },
    { code: 'SZ.300750', name: '宁德时代', price: 218.50, change: 3.67 },
    { code: 'SH.601318', name: '中国平安', price: 45.20, change: -0.66 },
    { code: 'SZ.002594', name: '比亚迪', price: 267.88, change: 1.45 },
  ]

  return (
    <aside className="left-sidebar">
      <div className="sidebar-header">
        <div className="sb-tabs">
          <button className="sb-tab active">持仓</button>
          <button className="sb-tab">自选</button>
        </div>
        <div style={{display: 'flex', gap: '4px'}}>
          <button style={{width: '24px', height: '24px', border: 'none', background: 'transparent', color: 'var(--text-tertiary)', cursor: 'pointer'}}>⚙</button>
          <button style={{width: '24px', height: '24px', border: 'none', background: 'transparent', color: 'var(--text-tertiary)', cursor: 'pointer'}}>‹</button>
        </div>
      </div>
      
      <div className="sidebar-content">
        {stockList.map((stock, index) => (
          <div key={stock.code} className={`stock-item ${index === 0 ? 'active' : ''}`}>
            <div className="stock-code">{stock.code}</div>
            <div className="stock-name">{stock.name}</div>
            <div className="stock-price" style={{color: stock.change >= 0 ? 'var(--market-up)' : 'var(--market-down)'}}>
              {stock.price.toFixed(2)}
            </div>
            <div className="stock-change" style={{color: stock.change >= 0 ? 'var(--market-up)' : 'var(--market-down)'}}>
              {stock.change > 0 ? '+' : ''}{stock.change.toFixed(2)}%
            </div>
          </div>
        ))}
      </div>
    </aside>
  )
}

export default LeftSidebar
