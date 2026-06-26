/**
 * backtest domain public API.
 *
 * Import path: `@domains/backtest`
 *
 * v3.9: 移除手写 services/ 目录，API 调用统一走 orval hooks（P0-10）。
 *
 * Layers:
 *   - `components/` — FeatureContent / SmartContextPanel
 *   - `hooks/`      — React Query wrappers (useRunBacktest / useBacktestResult / ...)
 *   - `store/`      — useBacktestStore (Zustand UI state)
 *   - `types/`      — Domain types
 */
export * from './components';
export * from './hooks';
export * from './store';
export * from './types';
