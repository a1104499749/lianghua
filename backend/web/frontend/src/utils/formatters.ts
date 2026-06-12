/**
 * Utility functions for formatting and calculations.
 * Includes PnL calculation, price formatting, percentage formatting.
 */

import type { TradeRecord, PnlResult } from '@/types/trade';

/**
 * Format price to 2 decimal places with locale formatting.
 * @param price - The price value
 * @returns Formatted price string (e.g., "1,234.56")
 */
export function formatPrice(price: number): string {
  if (price === 0) return '0.00';
  return price.toLocaleString('en-US', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

/**
 * Format change percentage to 2 decimal places with sign.
 * @param pct - The percentage value
 * @returns Formatted percentage string (e.g., "+5.23%" or "-3.45%")
 */
export function formatChangePct(pct: number): string {
  if (pct === 0) return '0.00%';
  const sign = pct > 0 ? '+' : '';
  return `${sign}${pct.toFixed(2)}%`;
}

/**
 * Calculate unrealized PnL based on average cost.
 * Simple calculation: (currentPrice - avgCost) * quantity
 *
 * @param avgCost - Average cost price
 * @param currentPrice - Current market price
 * @param quantity - Holding quantity
 * @returns PnL amount and percentage
 */
export function calculateUnrealizedPnl(
  avgCost: number,
  currentPrice: number,
  quantity: number
): { pnl: number; pnlPct: number } {
  if (avgCost <= 0 || quantity <= 0) {
    return { pnl: 0, pnlPct: 0 };
  }

  const pnl = (currentPrice - avgCost) * quantity;
  const pnlPct = ((currentPrice - avgCost) / avgCost) * 100;

  return { pnl, pnlPct };
}

/**
 * Calculate current cycle PnL based on trade records.
 *
 * Algorithm: Track "trading cycles" (periods between holdings becoming 0).
 * Only calculate PnL for the current (unclosed) cycle.
 *
 * Steps:
 * 1. Simulate trades chronologically to find current cycle
 * 2. Track buys in current cycle and their weighted average cost
 * 3. Calculate PnL using weighted average cost vs current price
 *
 * @param trades - All trade records for a stock (should be sorted by date ascending)
 * @param currentPrice - Current market price
 * @param currentQuantity - Current holding quantity
 * @returns PnL result with weighted avg cost, PnL amount, and PnL percentage
 */
export function calculateCurrentCyclePnl(
  trades: TradeRecord[],
  currentPrice: number,
  currentQuantity: number
): PnlResult {
  // Edge case: no current holding
  if (currentQuantity <= 0) {
    return { weightedAvgCost: 0, unrealizedPnl: 0, unrealizedPnlPct: 0 };
  }

  // Edge case: no trades
  if (!trades || trades.length === 0) {
    return { weightedAvgCost: 0, unrealizedPnl: 0, unrealizedPnlPct: 0 };
  }

  // Sort trades by date ascending (oldest first)
  const sortedTrades = [...trades].sort((a, b) =>
    a.settle_date.localeCompare(b.settle_date)
  );

  // Simulate trades to find current cycle
  let quantity = 0;           // Total quantity after each trade
  let cycleQ = 0;            // Quantity in current cycle
  let cycleCost = 0;         // Total cost in current cycle

  for (const trade of sortedTrades) {
    if (trade.direction === 'buy') {
      // Buy: add to position
      if (quantity === 0) {
        // New cycle starts - reset cycle tracking
        cycleQ = 0;
        cycleCost = 0;
      }

      quantity += trade.quantity;
      cycleQ += trade.quantity;
      cycleCost += trade.price * trade.quantity;
    } else if (trade.direction === 'sell') {
      // Sell: reduce position
      if (cycleQ > 0) {
        // Reduce cycle cost proportionally
        const avgCost = cycleQ > 0 ? cycleCost / cycleQ : 0;
        const sellCost = Math.min(trade.quantity, cycleQ) * avgCost;
        cycleCost -= sellCost;
        cycleQ -= Math.min(trade.quantity, cycleQ);
      }

      quantity -= trade.quantity;

      // If all sold, cycle ends
      if (quantity === 0) {
        cycleQ = 0;
        cycleCost = 0;
      }
    }
    // Note: ignore 'other' direction trades for PnL calculation
  }

  // After simulation, cycleQ and cycleCost represent current cycle state
  if (cycleQ <= 0) {
    return { weightedAvgCost: 0, unrealizedPnl: 0, unrealizedPnlPct: 0 };
  }

  const weightedAvgCost = cycleCost / cycleQ;
  const unrealizedPnl = (currentPrice - weightedAvgCost) * currentQuantity;
  const unrealizedPnlPct = weightedAvgCost > 0
    ? ((currentPrice - weightedAvgCost) / weightedAvgCost) * 100
    : 0;

  return {
    weightedAvgCost: Math.round(weightedAvgCost * 100) / 100,
    unrealizedPnl: Math.round(unrealizedPnl * 100) / 100,
    unrealizedPnlPct: Math.round(unrealizedPnlPct * 100) / 100,
  };
}

/**
 * Get color for price change (red for up, green for down - China market convention).
 * @param change - The price change amount or percentage
 * @param neutralColor - Color to use when change is 0
 * @returns Color string (hex or CSS color)
 */
export function getChangeColor(
  change: number,
  neutralColor: string = '#9e9e9e'
): string {
  if (change > 0) return '#f44336'; // Red for gain (China convention)
  if (change < 0) return '#4caf50'; // Green for loss (China convention)
  return neutralColor; // Grey for no change
}

/**
 * Format money value with appropriate unit (万, 亿).
 * @param value - The money value
 * @returns Formatted string (e.g., "1.23万" or "4.56亿")
 */
export function formatMoney(value: number): string {
  const absValue = Math.abs(value);
  const sign = value < 0 ? '-' : '';

  if (absValue >= 1e8) {
    return `${sign}${(absValue / 1e8).toFixed(2)}亿`;
  }
  if (absValue >= 1e4) {
    return `${sign}${(absValue / 1e4).toFixed(2)}万`;
  }
  return `${sign}${absValue.toFixed(2)}`;
}

/**
 * Find earliest trade date from trades array.
 * Used for "全部" date button to dynamically calculate start date.
 *
 * @param trades - Trade records array
 * @returns Earliest date string (YYYY-MM-DD) or null if no trades
 */
export function findEarliestTradeDate(trades: TradeRecord[]): string | null {
  if (!trades || trades.length === 0) return null;

  const dates = trades
    .map(t => t.settle_date)
    .filter(d => d && d.length >= 10)
    .map(d => d.substring(0, 10)); // Extract YYYY-MM-DD

  if (dates.length === 0) return null;

  return dates.sort()[0]; // Sorted ascending, first is earliest
}

/**
 * Get date range for quick date buttons.
 *
 * @param range - Quick range label ('1月', '3月', '6月', '1年', '3年', '全部')
 * @param earliestDate - Earliest trade date (for "全部" option)
 * @returns Date range {start, end} in YYYY-MM-DD format
 */
export function getQuickDateRange(
  range: string,
  earliestDate: string | null = null
): { start: string; end: string } {
  const end = new Date();
  const formatDate = (d: Date): string => {
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return `${y}-${m}-${day}`;
  };

  let start: Date;

  switch (range) {
    case '1月':
      start = new Date(end);
      start.setMonth(start.getMonth() - 1);
      break;
    case '3月':
      start = new Date(end);
      start.setMonth(start.getMonth() - 3);
      break;
    case '6月':
      start = new Date(end);
      start.setMonth(start.getMonth() - 6);
      break;
    case '1年':
      start = new Date(end);
      start.setFullYear(start.getFullYear() - 1);
      break;
    case '3年':
      start = new Date(end);
      start.setFullYear(start.getFullYear() - 3);
      break;
    case '全部':
      // Use earliest trade date or fallback to 3 years ago
      if (earliestDate) {
        return { start: earliestDate, end: formatDate(end) };
      }
      start = new Date(end);
      start.setFullYear(start.getFullYear() - 3);
      break;
    default:
      // Default to 1 year
      start = new Date(end);
      start.setFullYear(start.getFullYear() - 1);
  }

  return {
    start: formatDate(start),
    end: formatDate(end),
  };
}
