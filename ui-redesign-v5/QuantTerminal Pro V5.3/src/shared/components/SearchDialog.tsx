import React, { useState, useEffect } from 'react'
import { stockListMock } from '../../mock/data'

export const SearchDialog: React.FC<{ open: boolean; onClose: () => void }> = ({ open, onClose }) => {
  const [query, setQuery] = useState('')
  const [activeIndex, setActiveIndex] = useState(0)

  // 合并 holdings 和 watchlist 用于搜索
  const allStocks = [...stockListMock.holdings, ...stockListMock.watchlist]
  const filtered = allStocks.filter(
    s => s.name.includes(query) || s.code.includes(query)
  )

  useEffect(() => {
    if (!open) return
    const handler = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
      if (e.key === 'ArrowDown') setActiveIndex(i => Math.min(i + 1, filtered.length - 1))
      if (e.key === 'ArrowUp') setActiveIndex(i => Math.max(i - 1, 0))
      if (e.key === 'Enter' && filtered[activeIndex]) {
        alert(`打开 ${filtered[activeIndex].name} (${filtered[activeIndex].code})`)
        onClose()
      }
    }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [open, filtered, activeIndex, onClose])

  if (!open) return null

  return (
    <div className="search-overlay" onClick={onClose}>
      <div className="search-dialog" onClick={e => e.stopPropagation()}>
        <div className="search-input-wrap">
          <span className="search-icon">🔍</span>
          <input
            autoFocus
            className="search-input"
            placeholder="搜索股票代码、名称..."
            value={query}
            onChange={e => { setQuery(e.target.value); setActiveIndex(0) }}
          />
          <span className="search-shortcut">ESC</span>
        </div>
        <div className="search-results">
          {filtered.length === 0 && <div className="search-empty">无结果</div>}
          {filtered.map((s, i) => (
            <div
              key={s.code}
              className={`search-item ${i === activeIndex ? 'active' : ''}`}
              onClick={() => { alert(`打开 ${s.name}`); onClose() }}
              onMouseEnter={() => setActiveIndex(i)}
            >
              <span className="si-code">{s.code}</span>
              <span className="si-name">{s.name}</span>
              <span className={`si-change ${s.changePercent > 0 ? 'up' : s.changePercent < 0 ? 'down' : ''}`}>
                {s.changePercent > 0 ? '+' : ''}{s.changePercent.toFixed(2)}%
              </span>
            </div>
          ))}
        </div>
        <div className="search-footer">
          <span>↑↓ 导航</span>
          <span>Enter 打开</span>
          <span>Esc 关闭</span>
        </div>
      </div>
    </div>
  )
}
