/**
 * factor domain public API.
 *
 * Import path: `@domains/factor`
 *
 * Layers:
 *   - `components/` — FeatureContent / SmartContextPanel
 *   - `hooks/`      — React Query wrappers (useFactorList / useFactorEvaluate / ...)
 *   - `services/`   — factorApi (talks to backend /api/v1/factor)
 *   - `store/`      — useFactorStore (Zustand UI state)
 *   - `types/`      — Domain types
 */
export * from './components';
export * from './hooks';
export * from './services';
export * from './store';
export * from './types';
