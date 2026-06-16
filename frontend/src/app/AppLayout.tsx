/**
 * AppLayout - 主布局
 *
 * V3 §4.3.1 (main) 路由组对应物。
 * 用 Vite + react-router-dom 替代 Next.js App Router，
 * 因此 layout 是显式 React 组件而非 file-system 约定。
 *
 * 真正的页面填充在 Phase 5 完成。
 */

import { Routes, Route, Navigate } from 'react-router-dom';

export function AppLayout() {
  return (
    <div style={{ padding: 24, fontFamily: 'sans-serif' }}>
      <h1>lianghua V3 frontend</h1>
      <p>脚手架已就位（routes 实际内容在 Phase 5 填充）。</p>
      <Routes>
        <Route path="/" element={<Navigate to="/backtest" replace />} />
        <Route path="*" element={<div>Not Found (V3 scaffold)</div>} />
      </Routes>
    </div>
  );
}

export default AppLayout;
