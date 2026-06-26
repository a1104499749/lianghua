/**
 * V3 entry — wires up the foundational infrastructure.
 *
 * 顺序：
 *   1. React Query Provider
 *   2. TooltipProvider（shadcn 全局）
 *   3. BrowserRouter + 8 领域路由（URL 状态同步）
 *   4. Quantum Background（全局背景）
 *
 * V3 路由策略（无向后兼容）：
 *   - 8 领域路由全部指向 AppLayout（单一布局组件）
 *   - 不使用 lazy Page 组件（V3 不需要页面级组件）
 *   - URL 路径作为 currentDomain 的单一数据源
 *   - AppLayout 通过 useLocation 解析 URL → useGlobalStore.currentDomain
 *   - CenterPanel/RightPanel 通过注册表按 currentDomain 渲染内容
 *
 * 依据：
 *   - docs/API架构升级/前端DDD架构与各领域设计-v2.md §2
 *   - docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §4.1
 *   - docs/ui/07_渲染架构设计_Quant_Terminal_Pro.md §2
 */

import { AppLayout } from '@app/AppLayout';
import { BackendGate } from '@app/BackendGate';
import { ErrorBoundary } from '@app/ErrorBoundary';
import { queryClient } from '@infrastructure/cache/queryClient';
import { QuantumBackground } from '@shared/components/quantum';
import { ThemeProvider } from '@shared/components/quantum/ThemeProvider';
import { ToastContainer, TooltipProvider } from '@shared/components/ui';
// 关键：导入 shadcn/ui + Quant Terminal Pro 设计 Token
// 没有这一行，Tailwind @tailwind 指令不被 Vite 处理，页面会渲染成"无样式裸 HTML"。
// 依据：docs/ui/06_UI设计方案_Quant_Terminal_Pro.md §3 + docs/ui/07_渲染架构设计_Quant_Terminal_Pro.md §1.2
import '@shared/styles/theme.css';
import { installClickLogger } from '@shared/utils/clickLogger';
import { QueryClientProvider } from '@tanstack/react-query';
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';

// 启动全局 button/link 点击日志（开发模式）
installClickLogger();

// ── 股票代码单一数据源重构：一次性 localStorage 清理 ──
// 删除旧 store 中的 selectedCode / filterCode 残留字段
// 依据：docs/股票代码单一数据源重构文档(8→1).md 第五章 §5.5
const MIGRATION_KEY = 'lianghua:stock-code-refactor-v1';
if (typeof window !== 'undefined' && !localStorage.getItem(MIGRATION_KEY)) {
  const STORE_KEYS = [
    'backtest-ui.v1',
    'factor-ui.v1',
    'monitor-ui.v1',
    'risk-ui.v1',
    'strategy-ui.v1',
    'watchlist.v1',
  ];
  for (const key of STORE_KEYS) {
    const raw = localStorage.getItem(key);
    if (!raw) continue;
    try {
      const parsed = JSON.parse(raw);
      if (parsed?.state && typeof parsed.state === 'object') {
        let changed = false;
        if ('selectedCode' in parsed.state) {
          delete parsed.state.selectedCode;
          changed = true;
        }
        if ('filterCode' in parsed.state) {
          delete parsed.state.filterCode;
          changed = true;
        }
        if (changed) {
          localStorage.setItem(key, JSON.stringify(parsed));
        }
      }
    } catch {
      // 忽略解析失败
    }
  }
  localStorage.setItem(MIGRATION_KEY, '1');
}

const rootEl = document.getElementById('root');
if (rootEl) {
  createRoot(rootEl).render(
    <StrictMode>
      <ErrorBoundary>
        <QueryClientProvider client={queryClient}>
          <BackendGate>
            <ThemeProvider>
              <TooltipProvider delayDuration={200}>
                <BrowserRouter
                  basename="/react/"
                  future={{
                    v7_startTransition: true,
                    v7_relativeSplatPath: true,
                  }}
                >
                  <QuantumBackground opacity={0.25} />
                  <ToastContainer />
                  <Routes>
                    {/* 8 领域路由全部指向 AppLayout（URL 作为 currentDomain 单一数据源） */}
                    <Route element={<AppLayout />}>
                      <Route index element={<Navigate to="/market-data" replace />} />
                      <Route path="market-data" element={null} />
                      <Route path="factor" element={null} />
                      <Route path="strategy" element={null} />
                      <Route path="backtest" element={null} />
                      <Route path="portfolio" element={null} />
                      <Route path="monitor" element={null} />
                      <Route path="report" element={null} />
                      <Route path="risk" element={null} />
                      <Route path="*" element={<Navigate to="/market-data" replace />} />
                    </Route>
                  </Routes>
                </BrowserRouter>
              </TooltipProvider>
            </ThemeProvider>
          </BackendGate>
        </QueryClientProvider>
      </ErrorBoundary>
    </StrictMode>,
  );
}
