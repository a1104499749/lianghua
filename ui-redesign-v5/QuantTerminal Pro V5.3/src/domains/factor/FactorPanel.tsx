import React from 'react'
import { factorDataMock } from '../../mock/data'

export const FactorPanel: React.FC = () => {
  const { summary, factorGroups, topFactors, correlationMatrix } = factorDataMock

  const getRatingStars = (rating: number) => {
    const stars = ['☆', '★', '★★', '★★★']
    const colors = ['dt-neutral', 'dt-neutral', 'dt-green', 'dt-green']
    return <span className={`dp-tag ${colors[rating]}`}>{stars[rating]}</span>
  }

  return (
    <div className="dpa-panel" id="panel-factor">
      {/* 面板头部 */}
      <div className="dp-header">
        <div className="dp-hl">
          <div className="dp-hicon dp-hicon--purple">🔬</div>
          <span className="dp-htitle">因子研究</span>
          <span className="dp-hbadge">29 因子</span>
        </div>
        <button className="dp-haction">⋯</button>
      </div>

      {/* 综合评价 */}
      <div className="dp-section">
        <div className="dp-sectitle">综合评价</div>
        <div className="dp-mgrid">
          <div className="dp-metric">
            <div className="dp-mlabel">IC 均值</div>
            <div className="dp-mvalue text-quantum-blue-light">{summary.icMean}</div>
          </div>
          <div className="dp-metric">
            <div className="dp-mlabel">IR 比率</div>
            <div className="dp-mvalue text-quantum-green">{summary.irRatio}</div>
          </div>
          <div className="dp-metric">
            <div className="dp-mlabel">衰减周期</div>
            <div className="dp-mvalue">{summary.decayPeriod} 天</div>
          </div>
          <div className="dp-metric">
            <div className="dp-mlabel">覆盖率</div>
            <div className="dp-mvalue">{summary.coverage}%</div>
          </div>
        </div>
      </div>

      {/* 因子组 */}
      {factorGroups.map((group, groupIdx) => (
        <div className="dp-section" key={groupIdx}>
          <div className="dp-sectitle">{group.name}</div>
          <div className="dp-table">
            {group.factors.map((factor, idx) => (
              <div className="dp-row" key={idx}>
                <span className="dp-rlabel">{factor.name}</span>
                <span className="dp-rvalue dp-rval-blue">IC={factor.ic}</span>
                {getRatingStars(factor.rating)}
              </div>
            ))}
          </div>
        </div>
      ))}

      {/* TOP5 因子排名 */}
      <div className="dp-section">
        <div className="dp-sectitle">TOP5 因子排名</div>
        <div className="dp-table">
          {topFactors.map((factor, idx) => (
            <div className="dp-row" key={idx}>
              <span className="dp-rlabel">#{factor.rank} {factor.name}</span>
              <span className={`dp-rvalue ${factor.return > 3 ? 'dp-rval-up' : ''}`}>
                +{factor.return}%
              </span>
            </div>
          ))}
        </div>
      </div>

      {/* 相关性矩阵 */}
      <div className="dp-section">
        <div className="dp-sectitle">
          相关性矩阵预览
          <span className="fa-link">点击查看完整矩阵 →</span>
        </div>
        <div className="factor-matrix">
          {/* 表头 */}
          <div className="fm-header">
            <div className="fm-corner"></div>
            {correlationMatrix.factors.map((factor, idx) => (
              <div className="fm-col-label" key={idx}>{factor}</div>
            ))}
          </div>
          {/* 矩阵行 */}
          {correlationMatrix.matrix.map((row, rowIdx) => (
            <div className="fm-row" key={rowIdx}>
              <div className="fm-row-label">{correlationMatrix.factors[rowIdx]}</div>
              {row.map((value, colIdx) => {
                let className = 'fm-neutral'
                if (value > 0.7) className = 'fm-strong-pos'
                else if (value > 0.3) className = 'fm-med-pos'
                else if (value < -0.3) className = 'fm-weak-neg'
                else if (value < 0) className = 'fm-weak-neg'
                
                return (
                  <div 
                    className={`fm-cell ${className}`} 
                    style={{'--v': value} as React.CSSProperties}
                    title={`${correlationMatrix.factors[rowIdx]}↔${correlationMatrix.factors[colIdx]} = ${value}`}
                    key={colIdx}
                  >
                    {value.toFixed(2)}
                  </div>
                )
              })}
            </div>
          ))}
        </div>
        {/* 图例 */}
        <div className="fm-legend">
          <span className="fm-leg-item"><i className="fm-leg-dot fm-strong-pos"></i> 强正相关 (&gt;0.7)</span>
          <span className="fm-leg-item"><i className="fm-leg-dot fm-med-pos"></i> 中等 (0.3~0.7)</span>
          <span className="fm-leg-item"><i className="fm-leg-dot fm-weak-neg"></i> 负相关 (&lt;0)</span>
        </div>
      </div>
    </div>
  )
}

export default FactorPanel
