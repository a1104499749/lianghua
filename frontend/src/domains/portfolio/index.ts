/**
 * portfolio domain public API.
 *
 * Import path: `@domains/portfolio`
 *
 * Layers:
 *   - `components/` — HoldingsPanel / PortfolioGroupDialog / SmartContextPanel / StockSnapshot / TradesPanel
 *   - `hooks/`      — React Query wrappers (usePositions / usePortfolioStatus / ...)
 *   - `services/`   — portfolioApi (talks to backend /api/v1/portfolio)
 *   - `store/`      — usePortfolioGroupStore (Zustand UI state, 多组合分组)
 */
export * from './components';
export * from './hooks';
export * from './services';
export * from './store';
