/**
 * report domain public API.
 *
 * Import path: `@domains/report`
 *
 * Layers:
 *   - `components/` — FeatureContent / SmartContextPanel
 *   - `hooks/`      — React Query wrappers (useReports / usePnLReport / ...)
 *   - `services/`   — reportApi (talks to backend /api/v1/report)
 *   - `store/`      — useReportStore (Zustand UI state)
 *   - `types/`      — Domain types
 */
export * from './components';
export * from './hooks';
export * from './services';
export * from './store';
export * from './types';
