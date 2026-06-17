/**
 * monitor domain public API.
 *
 * Import path: `@domains/monitor`
 *
 * Layers:
 *   - `components/` — FeatureContent / SmartContextPanel
 *   - `hooks/`      — React Query wrappers (useAlertRules / useAlertEvents / ...)
 *   - `services/`   — monitorApi (talks to backend /api/v1/alert)
 *   - `store/`      — useMonitorStore (Zustand UI state)
 *   - `types/`      — Domain types
 */
export * from './components';
export * from './hooks';
export * from './services';
export * from './store';
export * from './types';
