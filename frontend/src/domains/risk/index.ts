/**
 * risk domain public API.
 *
 * Import path: `@domains/risk`
 *
 * Layers:
 *   - `components/` — FeatureContent / SmartContextPanel
 *   - `hooks/`      — React Query wrappers (useRiskProfile / useRiskCheck / ...)
 *   - `services/`   — riskApi (talks to backend /api/v1/risk)
 *   - `store/`      — useRiskStore (Zustand UI state)
 *   - `types/`      — Domain types
 */
export * from './components';
export * from './hooks';
export * from './services';
export * from './store';
export * from './types';
