/**
 * queryKeys — V3 分层 Query Keys
 *
 * 依据 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §5.5
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §4.6
 *
 * 4 条 K 线数据流通道：
 *   - kline.data: K 线 OHLCV 数据
 *   - kline.markers: BFF 聚合 markers（6 领域）
 *   - kline.overlayLines: 因子叠加线
 *   - kline.strategyMonitor: 策略监控数据
 *
 * 各领域独立分层，避免缓存污染。
 */

/**
 * 因子列表筛选条件
 */
export interface FactorListFilters {
  category?: string;
  status?: 'enabled' | 'pending' | 'disabled';
  sortBy?: 'ic' | 'ir' | 'winRate' | 'updatedAt';
}

/**
 * 分层 Query Keys
 */
export const queryKeys = {
  // === K-Line (4 通道，对齐 DDD v2 §4.6) ===
  kline: {
    /** K 线 OHLCV 数据 */
    data: (symbol: string, period: string) => ['kline', 'data', symbol, period] as const,
    /** BFF 聚合 markers */
    markers: (symbol: string, sources: string[]) => ['kline', 'markers', symbol, ...sources] as const,
    /** 叠加线 */
    overlayLines: (symbol: string) => ['kline', 'overlayLines', symbol] as const,
    /** 策略监控数据 */
    strategyMonitor: (strategyId: string) => ['kline', 'strategyMonitor', strategyId] as const,
  },

  // === Quote (行情) ===
  quote: {
    detail: (symbol: string) => ['quote', 'detail', symbol] as const,
    realtime: (symbols: string[]) => ['quote', 'realtime', symbols.join(',')] as const,
    tick: (symbol: string) => ['quote', 'tick', symbol] as const,
    marketSummary: () => ['quote', 'marketSummary'] as const,
  },

  // === Factor (因子) ===
  factor: {
    list: (filters?: FactorListFilters) => ['factor', 'list', filters ?? 'all'] as const,
    detail: (factorId: string, symbol: string) => ['factor', 'detail', factorId, symbol] as const,
    icirStats: (factorId: string) => ['factor', 'icir', factorId] as const,
    correlation: (factorIds: string[]) => ['factor', 'correlation', factorIds.join(',')] as const,
    winRate: (symbol: string) => ['factor', 'winRate', symbol] as const,
  },

  // === Strategy (策略) ===
  strategy: {
    list: () => ['strategy', 'list'] as const,
    detail: (strategyId: string) => ['strategy', 'detail', strategyId] as const,
    signals: (strategyId: string, symbol?: string) => ['strategy', 'signals', strategyId, symbol ?? 'all'] as const,
    performance: (strategyId: string) => ['strategy', 'performance', strategyId] as const,
    keyMetrics: (strategyId: string) => ['strategy', 'keyMetrics', strategyId] as const,
  },

  // === Backtest (回测) ===
  backtest: {
    list: () => ['backtest', 'list'] as const,
    result: (runId: string) => ['backtest', 'result', runId] as const,
    trades: (runId: string) => ['backtest', 'trades', runId] as const,
    monthlyReturns: (runId: string) => ['backtest', 'monthly', runId] as const,
  },

  // === Portfolio (持仓) ===
  portfolio: {
    positions: () => ['portfolio', 'positions'] as const,
    pnl: (symbol?: string) => ['portfolio', 'pnl', symbol ?? 'all'] as const,
    allocation: () => ['portfolio', 'allocation'] as const,
    orders: () => ['portfolio', 'orders'] as const,
  },

  // === Monitor (监控/预警) ===
  monitor: {
    rules: () => ['monitor', 'rules'] as const,
    alerts: (status?: string) => ['monitor', 'alerts', status ?? 'all'] as const,
    history: (ruleId: string) => ['monitor', 'history', ruleId] as const,
  },

  // === Report (报告) ===
  report: {
    templates: () => ['report', 'templates'] as const,
    list: () => ['report', 'list'] as const,
    detail: (reportId: string) => ['report', 'detail', reportId] as const,
  },

  // === Risk (风控) ===
  risk: {
    metrics: () => ['risk', 'metrics'] as const,
    var: () => ['risk', 'var'] as const,
    exposure: () => ['risk', 'exposure'] as const,
    events: () => ['risk', 'events'] as const,
  },

  // === News / Market Insight (新闻/消息面) ===
  news: {
    summary: () => ['news', 'summary'] as const,
    feed: (preferences: string) => ['news', 'feed', preferences] as const,
    ticker: () => ['news', 'ticker'] as const,
  },
} as const;
