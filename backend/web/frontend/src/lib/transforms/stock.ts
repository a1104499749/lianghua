/**
 * Stock data transforms
 *
 * 数据转换工具：从 FastAPI 响应格式转换为前端 StockInfo 格式。
 * 这是真实的业务逻辑（非 axios 包装），由 service 层调用。
 */
import type { StockInfo } from '@/types/stock';
import type { MarketType } from '@/types/common';

/** 从股票代码提取市场类型（"SH.600905" → "SH"） */
export function extractMarket(code: string): MarketType {
  const prefix = code.split('.')[0]?.toUpperCase();
  if (prefix === 'SH' || prefix === 'SZ' || prefix === 'HK' || prefix === 'US') {
    return prefix;
  }
  return 'SH';
}

/** 后端 stocks 响应: {stocks: {name: {a_share, hk}}} → StockInfo[] */
export function transformStocks(data: unknown): StockInfo[] {
  const resp = data as { stocks?: Record<string, { a_share: string; hk: string | null }> };
  if (!resp || !resp.stocks || typeof resp.stocks !== 'object') {
    console.warn('[transforms] getStocks: unexpected response format, returning []');
    return [];
  }
  const result: StockInfo[] = [];
  for (const [name, info] of Object.entries(resp.stocks)) {
    if (info.a_share) {
      result.push({
        code: info.a_share,
        name,
        market: extractMarket(info.a_share),
      });
    }
    if (info.hk) {
      result.push({
        code: info.hk,
        name,
        market: extractMarket(info.hk),
      });
    }
  }
  return result;
}

/** 后端 search 响应: [{code, name}] → StockInfo[] */
export function transformSearchResults(data: unknown): StockInfo[] {
  const results = data as Array<{ code: string; name: string }>;
  if (!Array.isArray(results)) {
    console.warn('[transforms] searchStocks: unexpected response format, returning []');
    return [];
  }
  return results.map((item) => ({
    code: item.code,
    name: item.name,
    market: extractMarket(item.code),
  }));
}
