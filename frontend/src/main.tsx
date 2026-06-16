/**
 * V3 entry — wires up the foundational infrastructure.
 *
 * 顺序：
 *   1. React Query Provider
 *   2. TooltipProvider（shadcn 全局）
 *   3. BrowserRouter + 8 领域 lazy 路由
 *   4. Quantum Background（全局背景）
 *
 * 路由策略：react-router-dom v6
 *   - 8 领域页面全部 React.lazy 懒加载（性能）
 *   - Suspense fallback 用 QuantumBackground + Skeleton
 *   - 默认重定向到 /market-data
 *
 * 依据：
 *   - docs/API架构升级/前端DDD架构与各领域设计-v1.md §2
 *   - docs/ui/07_渲染架构设计_Quant_Terminal_Pro.md §2
 */

import { AppLayout } from '@app/AppLayout';
import { PageFallback } from '@app/PageFallback';
import { queryClient } from '@infrastructure/cache/queryClient';
import { QuantumBackground } from '@shared/components/quantum';
import { TooltipProvider } from '@shared/components/ui';
import { QueryClientProvider } from '@tanstack/react-query';
import { lazy, StrictMode, Suspense } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';

// 8 领域页面（每领域一个 index.ts 桶出口）
const MarketDataPage = lazy(() => import('@domains/market-data/pages/MarketDataPage'));
const FactorPage = lazy(() => import('@domains/factor/pages/FactorPage'));
const StrategyPage = lazy(() => import('@domains/strategy/pages/StrategyPage'));
const BacktestPage = lazy(() => import('@domains/backtest/pages/BacktestPage'));
const PortfolioPage = lazy(() => import('@domains/portfolio/pages/PortfolioPage'));
const MonitorPage = lazy(() => import('@domains/monitor/pages/MonitorPage'));
const ReportPage = lazy(() => import('@domains/report/pages/ReportPage'));
const RiskPage = lazy(() => import('@domains/risk/pages/RiskPage'));

const rootEl = document.getElementById('root');
if (rootEl) {
  createRoot(rootEl).render(
    <StrictMode>
      <QueryClientProvider client={queryClient}>
        <TooltipProvider delayDuration={200}>
          <BrowserRouter>
            <QuantumBackground opacity={0.25} />
            <Routes>
              <Route path="/" element={<AppLayout />}>
                <Route index element={<Navigate to="/market-data" replace />} />
                <Route
                  path="market-data"
                  element={
                    <Suspense fallback={<PageFallback label="加载市场数据…" />}>
                      <MarketDataPage />
                    </Suspense>
                  }
                />
                <Route
                  path="factor"
                  element={
                    <Suspense fallback={<PageFallback label="加载因子研究…" />}>
                      <FactorPage />
                    </Suspense>
                  }
                />
                <Route
                  path="strategy"
                  element={
                    <Suspense fallback={<PageFallback label="加载策略中心…" />}>
                      <StrategyPage />
                    </Suspense>
                  }
                />
                <Route
                  path="backtest"
                  element={
                    <Suspense fallback={<PageFallback label="加载回测引擎…" />}>
                      <BacktestPage />
                    </Suspense>
                  }
                />
                <Route
                  path="portfolio"
                  element={
                    <Suspense fallback={<PageFallback label="加载组合管理…" />}>
                      <PortfolioPage />
                    </Suspense>
                  }
                />
                <Route
                  path="monitor"
                  element={
                    <Suspense fallback={<PageFallback label="加载监控中心…" />}>
                      <MonitorPage />
                    </Suspense>
                  }
                />
                <Route
                  path="report"
                  element={
                    <Suspense fallback={<PageFallback label="加载报告中心…" />}>
                      <ReportPage />
                    </Suspense>
                  }
                />
                <Route
                  path="risk"
                  element={
                    <Suspense fallback={<PageFallback label="加载风控中心…" />}>
                      <RiskPage />
                    </Suspense>
                  }
                />
                <Route path="*" element={<Navigate to="/market-data" replace />} />
              </Route>
            </Routes>
          </BrowserRouter>
        </TooltipProvider>
      </QueryClientProvider>
    </StrictMode>,
  );
}
