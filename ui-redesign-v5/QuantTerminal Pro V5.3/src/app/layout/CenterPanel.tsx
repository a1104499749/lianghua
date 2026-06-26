/**
 * CenterPanel — 中心面板 (K线图表主区域)
 * 功能: 显示选中股票的 K 线图、行情信息、工具栏
 *
 * @api POST /api/v1/market/kline       — 获取K线数据 (参数: code, period, adjustType)
 * @api POST /api/v1/market/snapshot    — 获取快照数据 (最新价/涨跌/成交量等)
 * @api POST /api/v1/market/indicators  — 计算技术指标 (MA/MACD/RSI/BOLL/KDJ)
 * @api WS   kline_update               — K线增量更新 (新K线/修正)
 * @api WS   tick_quote                 — 逐笔成交推送
 *
 * TODO: 集成 lightweight-charts 5.0 显示真实K线图
 * 当前: 使用 Mock 数据的占位符展示
 */
import React, { useState } from 'react'

const PERIODS = ['1MIN', '5MIN', '15MIN', '30MIN', 'DAY', 'WEEK', 'MON']
const INDICATORS = ['MA', 'EMA', 'BOLL', 'MACD', 'RSI', 'KDJ', 'VOL']

// Mock 快照数据 (实际应从 @api POST /api/v1/market/snapshot 获取)
const SNAPSHOT = {
  name: '京东方A',
  code: 'SZ.000725',
  price: 7.07,
  change: +0.30,
  changePercent: +4.43,
  open: 6.80,
  high: 7.12,
  low: 6.78,
  volume: '186.5万手',
  amount: '13.2亿',
  turnover: '1.84%',
  amplitude: '4.85%',
}

export const CenterPanel: React.FC = () => {
  const [activePeriod, setActivePeriod] = useState('DAY')
  const [activeIndicators, setActiveIndicators] = useState<string[]>(['MA'])

  const toggleIndicator = (ind: string) => {
    setActiveIndicators(prev =>
      prev.includes(ind) ? prev.filter(i => i !== ind) : [...prev, ind]
    )
  }

  return (
    <main className="kline-main">
      {/* 工具栏: 股票信息 + 周期切换 + 指标 */}
      <div className="kl-toolbar">
        <div className="kl-toolbar-group">
          <div className="kl-stock-info">
            <span className="kl-name">{SNAPSHOT.name}</span>
            <span className="kl-code">{SNAPSHOT.code}</span>
            <span className={`kl-price ${SNAPSHOT.change >= 0 ? 'color-up' : 'color-down'}`}>
              {SNAPSHOT.price.toFixed(2)}
            </span>
            <span
              className={`kl-chg ${SNAPSHOT.change >= 0 ? '' : 'color-down'}`}
              style={{
                background: SNAPSHOT.change >= 0 ? 'var(--status-loss-bg)' : 'var(--status-gain-bg)',
                color: SNAPSHOT.change >= 0 ? 'var(--market-up)' : 'var(--market-down)',
              }}
            >
              {SNAPSHOT.change >= 0 ? '+' : ''}{SNAPSHOT.change.toFixed(2)} ({SNAPSHOT.changePercent >= 0 ? '+' : ''}{SNAPSHOT.changePercent.toFixed(2)}%)
            </span>
          </div>
        </div>

        {/* 时间周期切换 */}
        <div className="kl-toolbar-group">
          <div className="kl-periods">
            {PERIODS.map(p => (
              <button
                key={p}
                className={`kl-period-btn ${activePeriod === p ? 'active' : ''}`}
                onClick={() => setActivePeriod(p)}
              >{p}</button>
            ))}
          </div>
        </div>

        {/* 指标按钮 */}
        <div className="kl-toolbar-group">
          <div className="kl-indicators">
            {INDICATORS.map(ind => (
              <button
                key={ind}
                className={`kl-ind-btn ${activeIndicators.includes(ind) ? 'active' : ''}`}
                onClick={() => toggleIndicator(ind)}
              >{ind}</button>
            ))}
          </div>
        </div>
      </div>

      {/* 图表区域 */}
      {/* TODO: 替换为 lightweight-charts 5.0 实际图表组件 */}
      {/* @see src/domains/market-data/KLineChart.tsx */}
      <div className="kl-chart-wrap">
        <div className="kl-placeholder">
          <div className="kl-placeholder-icon">📊</div>
          <div className="kl-placeholder-text">K线图表区域</div>
          <div style={{fontSize:10, opacity:0.5}}>
            轻量级图表组件待集成 (lightweight-charts 5.0)<br/>
            当前使用占位符 · 数据来源: Mock
          </div>
        </div>
      </div>
    </main>
  )
}
