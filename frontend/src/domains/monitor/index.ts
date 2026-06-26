/**
 * monitor domain public API.
 *
 * Import path: `@domains/monitor`
 *
 * Layers:
 *   - `components/` — FeatureContent / SmartContextPanel
 *   - `hooks/`      — React Query wrappers (useAlertRules / useAlertEvents / ...)
 *   - `store/`      — useMonitorStore (Zustand UI state)
 *   - `types/`      — Domain types
 *
 * v3.9: 手写 services/monitorApi.ts 已移除，hooks 直接调用 orval 生成函数。
 */
export * from './components';
export * from './hooks';
export * from './store';
export * from './types';
