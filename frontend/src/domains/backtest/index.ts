/**
 * backtest domain public API.
 *
 * Import path: `@domains/backtest`
 *
 * Layers:
 *   - `components/` — FeatureContent / SmartContextPanel
 *   - `hooks/`      — React Query wrappers (useRunBacktest / useBacktestResult / ...)
 *   - `services/`   — backtestApi (talks to backend /api/v1/backtest)
 *   - `store/`      — useBacktestStore (Zustand UI state)
 *   - `types/`      — Domain types
 */
export * from './components';
export * from './hooks';
export * from './services';
export * from './store';
export * from './types';
