/**
 * market-data domain public API.
 *
 * Import path: `@domains/market-data`
 *
 * Three layers, each independently importable:
 *   - `engine/`  — Pure rendering kernel (no business coupling)
 *   - `components/` — V2-store-aware containers (the only place stores live)
 *   - `adapters/` — Chart type abstractions (candlestick/line/...)
 *   - `markets/`  — Per-market config (A-share/HK/US)
 *   - `services/` — API client (talks to backend v2 market_data)
 *   - `hooks/`    — React Query wrappers
 *   - `types/`    — Domain types
 */
export * from './adapters';
export * from './components';
export * from './engine';
export * from './hooks';
export * from './markets';
export * from './services';
export * from './types';
