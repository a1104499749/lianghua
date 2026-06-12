/**
 * Trade records API service.
 * Provides trade listings, summary, holdings, K-line markers, and sync.
 *
 * Backend wraps all responses in { success: true, data: <payload> }.
 * This service unwraps the envelope and normalises field names for the frontend.
 */

import apiClient from './apiClient';
import type {
  TradeRecord,
  TradeDirection,
  TradeCategory,
  TradeFilter,
  TradeSummary,
  TradeMarkersResponse,
  HoldingRecord,
} from '@/types/trade';

/** Response shape for filtered trade queries */
interface TradeFilterResponse {
  trades: TradeRecord[];
  total: number;
  page: number;
  pageSize: number;
  filters?: Record<string, unknown>;
}

/** Infer direction from the Chinese business_type field */
function inferDirection(businessType: string): TradeDirection {
  const bt = businessType ?? '';
  if (bt.includes('买') && !bt.includes('卖')) return 'buy';
  if (bt.includes('卖')) return 'sell';
  return 'other';
}

/** Infer category from the Chinese business_type field */
function inferCategory(businessType: string): TradeCategory {
  const bt = businessType ?? '';
  if (bt.includes('证券买入') || bt.includes('买入')) return 'stock_buy';
  if (bt.includes('证券卖出') || bt.includes('卖出')) return 'stock_sell';
  if (bt.includes('红利') || bt.includes('利息') || bt.includes('股息')) return 'dividend';
  if (bt.includes('红股') || bt.includes('基金红股')) return 'bonus_share';
  if (bt.includes('新股') || bt.includes('申购') || bt.includes('中签')) return 'ipo';
  if (bt.includes('转入') || bt.includes('转出') || bt.includes('银行')) return 'transfer';
  if (bt.includes('手续费') || bt.includes('印花税') || bt.includes('佣金')) return 'fee';
  return 'other';
}

/** Normalise a raw trade row (add direction, ensure numeric fields) */
function normaliseTrade(raw: Record<string, unknown>): TradeRecord {
  const businessType = String(raw.business_type ?? '');
  return {
    id: String(raw.id ?? ''),
    settle_date: String(raw.settle_date ?? ''),
    business_type: businessType,
    code: String(raw.code ?? ''),
    name: String(raw.name ?? ''),
    price: Number(raw.price ?? 0),
    quantity: Number(raw.quantity ?? 0),
    amount: Number(raw.amount ?? 0),
    commission: Number(raw.commission ?? 0),
    source: String(raw.source ?? ''),
    direction: inferDirection(businessType),
    category: inferCategory(businessType),
  };
}

/** Convert YYYY-MM-DD to YYYYMMDD for the backend */
function toDateParam(date?: string): string | undefined {
  if (!date) return undefined;
  return date.replace(/-/g, '');
}

export const tradeService = {
  /** Fetch trades with optional filtering and pagination. */
  getTrades: async (filter?: TradeFilter): Promise<TradeFilterResponse> => {
    // Map frontend filter params to backend query params
    const params: Record<string, unknown> = {};
    if (filter?.code) params.code = filter.code;
    if (filter?.start_date) params.start_date = toDateParam(filter.start_date);
    if (filter?.end_date) params.end_date = toDateParam(filter.end_date);
    params.limit = filter?.pageSize ?? 50;

    const raw = await apiClient.get<{ success: boolean; data: { trades: Record<string, unknown>[]; total: number; filters?: Record<string, unknown> } }>('/api/trades', { params });

    // Unwrap envelope
    const payload = raw?.data ?? (raw as unknown as { trades: Record<string, unknown>[]; total: number });
    const trades = Array.isArray(payload.trades) ? payload.trades.map(normaliseTrade) : [];

    // Client-side direction filter (backend doesn't support it)
    let filtered = trades;
    if (filter?.direction) {
      filtered = trades.filter((t) => t.direction === filter.direction);
    }

    return {
      trades: filtered,
      total: filtered.length,
      page: filter?.page ?? 1,
      pageSize: filter?.pageSize ?? 50,
      filters: payload.filters,
    };
  },

  /** Get trade summary statistics. */
  getSummary: async (filter?: TradeFilter): Promise<TradeSummary> => {
    const params: Record<string, unknown> = {};
    if (filter?.start_date) params.start_date = toDateParam(filter.start_date);
    if (filter?.end_date) params.end_date = toDateParam(filter.end_date);

    const raw = await apiClient.get<{ success: boolean; data: Record<string, unknown> }>('/api/trades/summary', { params });

    // Unwrap envelope
    const payload = raw?.data ?? (raw as unknown as Record<string, unknown>);

    // Compute buy_count / sell_count from by_type breakdown
    let buyCount = 0;
    let sellCount = 0;
    const byType = payload.by_type as Array<{ type?: string; business_type?: string; count?: number }> | undefined;
    if (Array.isArray(byType)) {
      for (const item of byType) {
        const typeStr = String(item.type ?? item.business_type ?? '');
        const count = Number(item.count ?? 0);
        if (typeStr.includes('买')) buyCount += count;
        if (typeStr.includes('卖')) sellCount += count;
      }
    }

    return {
      total_count: Number(payload.total_count ?? 0),
      buy_count: buyCount || Number(payload.buy_count ?? 0),
      sell_count: sellCount || Number(payload.sell_count ?? 0),
      date_range: (payload.date_range as { start: string; end: string }) ?? { start: '', end: '' },
      by_stock: Array.isArray(payload.by_stock)
        ? payload.by_stock.map((s: Record<string, unknown>) => ({
            code: String(s.code ?? ''),
            name: String(s.name ?? ''),
            trade_count: Number(s.trade_count ?? 0),
            buy_amount: Number(s.buy_amount ?? 0),
            sell_amount: Number(s.sell_amount ?? 0),
            net_amount: Number(s.net_amount ?? 0),
          }))
        : [],
    };
  },

  /** Get current holdings. */
  getHoldings: async (): Promise<HoldingRecord[]> => {
    const raw = await apiClient.get<{ success: boolean; data: { holdings: Record<string, unknown>[]; total_value: number; count: number } }>('/api/trades/holdings');

    // Unwrap envelope
    const payload = raw?.data ?? (raw as unknown as { holdings?: Record<string, unknown>[] });
    const holdings = Array.isArray(payload) ? payload : (payload.holdings ?? []);

    return holdings
      .filter((h) => {
        // Skip header row that has '证券代码' as code value
        const code = String(h.code ?? '');
        return code && !code.includes('证券');
      })
      .map((h) => {
        const quantity = Number(h.balance ?? h.quantity ?? 0);
        const avgCost = Number(h.cost_price ?? h.avg_cost ?? 0);
        const currentPrice = Number(h.latest_price ?? h.current_price ?? 0);
        const marketValue = Number(h.market_value ?? 0);
        const unrealizedPnl = Number(h.profit_loss ?? h.unrealized_pnl ?? 0);
        // Compute PnL percentage from available data if not directly provided
        let unrealizedPnlPct = Number(h.unrealized_pnl_pct ?? 0);
        if (!unrealizedPnlPct && avgCost > 0 && currentPrice > 0) {
          unrealizedPnlPct = ((currentPrice - avgCost) / avgCost) * 100;
        }
        return {
          code: String(h.code ?? ''),
          name: String(h.name ?? ''),
          quantity,
          avg_cost: avgCost,
          current_price: currentPrice,
          market_value: marketValue,
          unrealized_pnl: unrealizedPnl,
          unrealized_pnl_pct: Math.round(unrealizedPnlPct * 100) / 100,
        };
      });
  },

  /** Get K-line trade markers for chart overlay. */
  getKLineMarkers: async (code: string): Promise<TradeMarkersResponse> => {
    // Backend route is /api/trades/kline_markers/<code>
    const raw = await apiClient.get<{ success: boolean; data: TradeMarkersResponse }>('/api/trades/kline_markers/' + code);
    const payload = raw?.data ?? (raw as unknown as TradeMarkersResponse);
    return {
      code: payload.code ?? code,
      markers: Array.isArray(payload.markers) ? payload.markers : [],
    };
  },

  /** Sync trades from data files to SQLite. */
  syncTrades: async (): Promise<{ message: string }> => {
    const raw = await apiClient.post<{ success: boolean; message?: string; data?: Record<string, unknown> }>('/api/trades/sync');
    return { message: (raw as { message?: string })?.message ?? '同步完成' };
  },
};

export default tradeService;
