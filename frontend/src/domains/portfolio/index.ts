/**
 * portfolio domain public API.
 *
 * Import path: `@domains/portfolio`
 *
 * Layers:
 *   - `components/` — HoldingsPanel / PortfolioGroupDialog / SmartContextPanel / StockSnapshot / TradesPanel
 *   - `hooks/`      — React Query wrappers (usePositions / usePortfolioStatus / ...)
 *   - `types/`      — Position / Order / Trade / PortfolioStatus / ... (orval 单一真相源)
 *   - `store/`      — usePortfolioGroupStore (Zustand UI state, 多组合分组)
 *
 * v3.9: 移除手写 services/portfolioApi.ts，API 调用走 orval 生成函数（P0-10）。
 */
export * from './components';
export * from './hooks';
export * from './store';
