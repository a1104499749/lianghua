/**
 * App 根组件
 *
 * v1.1 错误处理分层：
 * - 外层 ErrorBoundary：根级别错误兜底，仅通过 NotificationBar 提示 + 渲染一个"已隔离"占位，不白屏。
 * - AppLayout 自身包在第二层 ErrorBoundary 中，捕获布局类错误（如 Header/CenterPanel 崩溃）。
 * - 具体的动态模块（StrategyLab / RiskDashboard / TradeLedger / FinanceBoard）由 FeatureContent 中的 LazyBoundary 隔离。
 */

import { Routes, Route, Navigate } from 'react-router-dom';
import { ErrorBoundary } from '@/components/common/ErrorBoundary';
import AppLayout from '@/components/layout/AppLayout';

function App() {
  return (
    <ErrorBoundary name="App" isolateOnError>
      <Routes>
        <Route
          path="/"
          element={
            <ErrorBoundary name="AppLayout" isolateOnError>
              <AppLayout />
            </ErrorBoundary>
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </ErrorBoundary>
  );
}

export default App;
