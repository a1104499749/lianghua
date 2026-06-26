/**
 * strategy domain public API.
 *
 * Import path: `@domains/strategy`
 *
 * Layers:
 *   - `components/` — FeatureContent / SmartContextPanel / StrategyMonitorPanel
 *   - `hooks/`      — React Query wrappers (useStrategies / useSignals / ...)
 *                    API 调用走 orval 生成产物（@infrastructure/api/generated）
 *   - `services/`   — 仅保留图表 marker provider（FactorMarkerProvider / StrategyMarkerProvider）
 *   - `store/`      — useStrategyStore (Zustand UI state)
 *   - `types/`      — Domain types
 */
export * from './components';
export * from './hooks';
export * from './services';
export * from './store';
export * from './types';
