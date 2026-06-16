/**
 * Trade data transforms
 *
 * 交易记录数据转换工具：将后端原始字段映射为前端 TradeRecord。
 * 包含 direction / category 推断、数值归一化、summary/holdings 字段提取。
 */
import type {
  TradeRecord,
  TradeDirection,
  TradeCategory,
  TradeSummary,
  TradeByStock,
  HoldingRecord,
  TradeFilter,
  TradePerformance,
  MonthlyPnlResponse,
} from '@/types/trade';

/** Response shape for filtered trade queries (returned by useTrades) */
export interface TradeFilterResponse {
  trades: TradeRecord[];
  total: number;
  page: number;
  pageSize: number;
  filters?: Record<string, unknown>;
}

/** 从中文 business_type 推断交易方向 */
export function inferDirection(businessType: string): TradeDirection {
  const bt = businessType ?? '';
  if (bt.includes('买') && !bt.includes('卖')) return 'buy';
  if (bt.includes('卖')) return 'sell';
  return 'other';
}

/** 从中文 business_type 推断交易类别 */
export function inferCategory(businessType: string): TradeCategory {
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

/** 规范化原始交易行：补 direction / category，保证数值字段 */
export function normaliseTrade(raw: Record<string, unknown>): TradeRecord {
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

/** YYYY-MM-DD → YYYYMMDD */
export function toDateParam(date?: string): string | undefined {
  if (!date) return undefined;
  return date.replace(/-/g, '');
}

/** 过滤参数序列化：日期格式转换 */
export function buildTradesQueryParams(filter?: TradeFilter): {
  code?: string;
  start_date?: string;
  end_date?: string;
  limit?: number;
} {
  if (!filter) return { limit: 50 };
  const params: ReturnType<typeof buildTradesQueryParams> = { limit: filter.pageSize ?? 50 };
  if (filter.code) params.code = filter.code;
  if (filter.start_date) params.start_date = toDateParam(filter.start_date);
  if (filter.end_date) params.end_date = toDateParam(filter.end_date);
  return params;
}

/** 规范化后端 trade 列表响应为 TradeFilterResponse */
export function transformTrades(
  raw: unknown,
  filter?: TradeFilter,
): TradeFilterResponse {
  const obj = (raw ?? {}) as { trades?: unknown; total?: number; filters?: Record<string, unknown> };
  const rawTrades = Array.isArray(obj.trades) ? (obj.trades as Record<string, unknown>[]) : [];
  const trades = rawTrades.map(normaliseTrade);
  const filtered = filter?.direction
    ? trades.filter((t) => t.direction === filter.direction)
    : trades;
  return {
    trades: filtered,
    total: filtered.length,
    page: filter?.page ?? 1,
    pageSize: filter?.pageSize ?? 50,
    filters: obj.filters,
  };
}

/** 规范化后端 summary 响应 */
export function transformTradeSummary(raw: unknown): TradeSummary {
  const payload = (raw ?? {}) as {
    total_count?: number;
    buy_count?: number;
    sell_count?: number;
    date_range?: { start: string; end: string };
    by_stock?: Array<Record<string, unknown>>;
    by_type?: Array<{ type?: string; business_type?: string; count?: number }>;
  };
  let buyCount = 0;
  let sellCount = 0;
  const byType = Array.isArray(payload.by_type) ? payload.by_type : [];
  for (const item of byType) {
    const typeStr = String(item.type ?? item.business_type ?? '');
    const count = Number(item.count ?? 0);
    if (typeStr.includes('买')) buyCount += count;
    if (typeStr.includes('卖')) sellCount += count;
  }
  const byStock: TradeByStock[] = Array.isArray(payload.by_stock)
    ? payload.by_stock.map((s) => ({
        code: String(s.code ?? ''),
        name: String(s.name ?? ''),
        trade_count: Number(s.trade_count ?? 0),
        buy_amount: Number(s.buy_amount ?? 0),
        sell_amount: Number(s.sell_amount ?? 0),
        net_amount: Number(s.net_amount ?? 0),
      }))
    : [];
  return {
    total_count: Number(payload.total_count ?? 0),
    buy_count: buyCount || Number(payload.buy_count ?? 0),
    sell_count: sellCount || Number(payload.sell_count ?? 0),
    date_range: payload.date_range ?? { start: '', end: '' },
    by_stock: byStock,
  };
}

/** 规范化后端 holdings 响应 */
export function transformHoldings(raw: unknown): HoldingRecord[] {
  const obj = (raw ?? {}) as { holdings?: Array<Record<string, unknown>> };
  const list = Array.isArray(raw) ? (raw as Array<Record<string, unknown>>) : obj.holdings ?? [];
  return list
    .filter((h) => {
      const code = String(h.code ?? '');
      return code && !code.includes('证券');
    })
    .map((h) => {
      const quantity = Number(h.balance ?? h.quantity ?? 0);
      const avgCost = Number(h.cost_price ?? h.avg_cost ?? 0);
      const currentPrice = Number(h.latest_price ?? h.current_price ?? 0);
      const marketValue = Number(h.market_value ?? 0);
      const unrealizedPnl = Number(h.profit_loss ?? h.unrealized_pnl ?? 0);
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
}

/** 规范化业绩 4-Gauge 响应 */
export function transformTradePerformance(raw: unknown): TradePerformance {
  const d = (raw ?? {}) as Record<string, unknown>;
  const thresholds = (d.thresholds as { win_rate?: number; max_drawdown?: number }) ?? {};
  return {
    total_pnl: Number(d.total_pnl ?? 0),
    win_rate: Number(d.win_rate ?? 0),
    max_drawdown_pct: Number(d.max_drawdown_pct ?? 0),
    annual_return_pct: Number(d.annual_return_pct ?? 0),
    total_closed_trades: Number(d.total_closed_trades ?? 0),
    winning_trades: Number(d.winning_trades ?? 0),
    losing_trades: Number(d.losing_trades ?? 0),
    thresholds: {
      win_rate: Number(thresholds.win_rate ?? 0.5),
      max_drawdown: Number(thresholds.max_drawdown ?? 10),
    },
  };
}

/** 规范化月度盈亏响应 */
export function transformMonthlyPnl(raw: unknown): MonthlyPnlResponse {
  const d = (raw ?? {}) as {
    months?: Array<{ year_month?: string; pnl?: number; trade_count?: number }>;
    min_pnl?: number;
    max_pnl?: number;
  };
  const months = Array.isArray(d.months)
    ? d.months.map((m) => ({
        year_month: String(m.year_month ?? ''),
        pnl: Number(m.pnl ?? 0),
        trade_count: Number(m.trade_count ?? 0),
      }))
    : [];
  return {
    months,
    min_pnl: Number(d.min_pnl ?? 0),
    max_pnl: Number(d.max_pnl ?? 0),
  };
}

