import React from 'react'
import { strategyDataMock } from '../../mock/data'

export const StrategyPanel: React.FC = () => {
  const { current, parameters, winRateMatrix, keyMetrics, recentSignals } = strategyDataMock

  return (
    <div className="dpa-panel" id="panel-strategy">
      {/* 面板头部 */}
      <div className="dp-header">
        <div className="dp-hl">
          <div className="dp-hicon dp-hicon--green">⚙️</div>
          <span className="dp-htitle">策略配置</span>
          <span className="dp-hbadge">运行中</span>
        </div>
        <button className="dp-haction">▶</button>
      </div>

      {/* 当前策略 */}
      <div className="dp-section">
        <div className="dp-sectitle">当前策略</div>
        <div className="dp-table">
          <div className="dp-row">
            <span className="dp-rlabel">名称</span>
            <span className="dp-rvalue">{current.name}</span>
          </div>
          <div className="dp-row">
            <span className="dp-rlabel">标的池</span>
            <span className="dp-rvalue">{current.stockPool}</span>
          </div>
          <div className="dp-row">
            <span className="dp-rlabel">状态</span>
            <span className="dp-rvalue dp-rval-blue">● {current.status}</span>
          </div>
        </div>
      </div>

      {/* 参数配置 */}
      <div className="dp-section">
        <div className="dp-sectitle">参数配置</div>
        {parameters.map((param, idx) => (
          <div className="dp-form-row" key={idx}>
            <span className="dp-form-label">{param.label}</span>
            <input 
              className="dp-input" 
              type={param.type === 'range' ? 'range' : 'text'} 
              defaultValue={param.value.toString()} 
              readOnly 
            />
          </div>
        ))}
      </div>

      {/* 胜率矩阵 */}
      <div className="dp-section">
        <div className="dp-sectitle">胜率矩阵</div>
        <div className="wr-matrix">
          {/* 表头 */}
          <div className="wr-cell wr-cell-header">\\</div>
          {winRateMatrix.headers.map((header, idx) => (
            <div className="wr-cell wr-cell-header" key={idx}>{header}</div>
          ))}
          {/* 数据行 */}
          {winRateMatrix.rows.map((row, rowIdx) => (
            <React.Fragment key={rowIdx}>
              <div className="wr-cell wr-cell-header">{row.label}</div>
              {row.values.map((value, colIdx) => (
                <div className="wr-cell" key={colIdx}>
                  <div className={`wr-cell-val ${row.colors[colIdx]}`}>{value}</div>
                </div>
              ))}
            </React.Fragment>
          ))}
        </div>
      </div>

      {/* 关键指标 */}
      <div className="dp-section">
        <div className="dp-sectitle">关键指标</div>
        <div className="dp-mgrid">
          <div className="dp-metric">
            <div className="dp-mlabel">总胜率</div>
            <div className="dp-mvalue text-quantum-green">{keyMetrics.winRate}%</div>
          </div>
          <div className="dp-metric">
            <div className="dp-mlabel">盈亏比</div>
            <div className="dp-mvalue">{keyMetrics.profitLossRatio}</div>
          </div>
          <div className="dp-metric">
            <div className="dp-mlabel">年化收益</div>
            <div className="dp-mvalue text-quantum-green">+{keyMetrics.annualReturn}%</div>
          </div>
          <div className="dp-metric">
            <div className="dp-mlabel">最大回撤</div>
            <div className="dp-mvalue text-destructive">{keyMetrics.maxDrawdown}%</div>
          </div>
        </div>
      </div>

      {/* 最近信号 */}
      <div className="dp-section">
        <div className="dp-sectitle">最近信号</div>
        <div className="signal-list">
          {recentSignals.map((signal, idx) => (
            <div className="sig-item" key={idx}>
              <span className={`sig-dir sig-${signal.direction.toLowerCase()}`}>{signal.direction}</span>
              <span className="sig-info">{signal.stock}</span>
              <span className="sig-time">{signal.time}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

export default StrategyPanel
