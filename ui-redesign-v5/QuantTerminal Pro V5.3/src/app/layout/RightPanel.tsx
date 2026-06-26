/**
 * RightPanel — 右侧面板
 * 功能: 主题切换 / 系统健康 / 快捷操作 / 关于信息
 *
 * @api GET  /api/v1/system/health     — 系统健康检查 (各模块状态)
 * @api GET  /api/v1/system/info       — 系统信息 (版本/运行时间等)
 * @api WS   system_health             — 系统健康实时更新
 */
import React from 'react'
import { useAppContext } from '../AppContext'
import { DepthSettingsPanel } from '../../shared/components/DepthSettingsPanel'

export const RightPanel: React.FC = () => {
  const { theme, toggleTheme } = useAppContext()

  return (
    <aside className="right-panel">
      {/* ===== 深度调节面板 (边缘暗角参数) ===== */}
      <DepthSettingsPanel />

      {/* 主题切换 */}
      <div className="rp-section">
        <div className="rp-sectitle">主题风格</div>
        <div className="theme-options">
          <div
            className={`theme-option ${theme === 'v5' ? 'active' : ''}`}
            onClick={toggleTheme}
          >
            <div className="theme-preview theme-preview-v5" />
            <div>
              <div className="theme-name">Professional Terminal</div>
              <div className="theme-desc">纯黑底 · 琥珀金 · 锐利扁平</div>
            </div>
          </div>
          <div
            className={`theme-option ${theme === 'v4' ? 'active' : ''}`}
            onClick={toggleTheme}
          >
            <div className="theme-preview theme-preview-v4" />
            <div>
              <div className="theme-name">Quantum Blue</div>
              <div className="theme-desc">深蓝底 · 蓝紫调 · 毛玻璃</div>
            </div>
          </div>
        </div>
      </div>

      {/* 系统健康 */}
      {/* @api GET /api/v1/system/health — 实际数据来源 */}
      <div className="rp-section">
        <div className="rp-sectitle">系统健康</div>
        <div className="health-grid">
          {[
            { label: 'API 连接', value: '正常', good: true },
            { label: '数据源', value: '富途', good: true },
            { label: '延迟', value: '12ms', good: true },
            { label: '内存', value: '142MB', good: true },
            { label: 'WebSocket', value: '已连', good: true },
            { label: '缓存', value: '98.2%', good: true },
          ].map((h, i) => (
            <div key={i} className="health-item">
              <div className={`hg-dot ${h.good ? 'good' : 'bad'}`} />
              <span className="hg-label">{h.label}</span>
              <span className={`hg-value ${h.good ? 'good' : 'bad'}`}>{h.value}</span>
            </div>
          ))}
        </div>
      </div>

      {/* 快捷操作 */}
      <div className="rp-section">
        <div className="rp-sectitle">快捷操作</div>
        <div style={{display:'flex',flexDirection:'column',gap:6}}>
          <button className="dp-haction" style={{width:'100%',justifyContent:'center'}}>
            📥 导入交割单
          </button>
          <button className="dp-haction" style={{width:'100%',justifyContent:'center'}}>
            🔄 同步持仓
          </button>
          <button className="dp-haction" style={{width:'100%',justifyContent:'center'}}>
            📊 刷新行情
          </button>
        </div>
      </div>

      {/* 关于 */}
      <div className="rp-section" style={{borderBottom:'none'}}>
        <div className="rp-sectitle">关于</div>
        <div style={{fontSize:11,color:'var(--text-secondary)',lineHeight:1.6}}>
          <strong style={{color:'var(--text-primary)'}}>Lianghua QuantTerminal</strong><br/>
          版本: <span className="font-mono">V5.3 Preview</span><br/>
          类型: 离线预览版（Mock 数据）<br/>
          端口: <span className="font-mono color-accent">3003</span>
        </div>
      </div>
    </aside>
  )
}
