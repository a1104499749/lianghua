/**
 * useStocks hook - Stock list management with search and selection.
 *
 * 完全 orval 化：
 *   - useApiStocksApiStocksGet 消费 GET /api/stocks + transformStocks
 *   - useSearchStocksApiSearchStocksGet 消费 GET /api/search_stocks + transformSearchResults
 */

import { useState, useCallback } from 'react';
import {
  useApiStocksApiStocksGet,
  useSearchStocksApiSearchStocksGet,
} from '@/api/generated';
import { useDebounce } from '../../hooks/useDebounce';
import { useLocalStorage } from '../../hooks/useLocalStorage';
import type { StockInfo } from '../../types/stock';
import { transformStocks, transformSearchResults } from '@/lib/transforms/stock';

interface UseStocksReturn {
  /** All stocks from API */
  stocks: StockInfo[];
  /** Filtered stocks based on search */
  filteredStocks: StockInfo[];
  /** Whether stocks are loading */
  isLoading: boolean;
  /** Error if stock fetch failed */
  error: Error | null;
  /** Search query text */
  searchQuery: string;
  /** Set search query */
  setSearchQuery: (q: string) => void;
  /** Search results from API */
  searchResults: StockInfo[];
  /** Whether search results are loading */
  isSearching: boolean;
  /** Add a stock to the local watchlist */
  addStock: (stock: StockInfo) => void;
  /** Remove a stock from the local watchlist */
  removeStock: (code: string) => void;
  /** Locally persisted stock list */
  watchlist: StockInfo[];
  /** Refetch stock list */
  refetch: () => void;
}

const DEFAULT_STOCKS: StockInfo[] = [
  { code: 'SH.601138', name: '工业富联', market: 'SH' },
  { code: 'SZ.002594', name: '比亚迪', market: 'SZ' },
  { code: 'SZ.300059', name: '东方财富', market: 'SZ' },
  { code: 'SH.600905', name: '三峡能源', market: 'SH' },
];

/**
 * Hook for managing stock list, search, and watchlist.
 */
export function useStocks(): UseStocksReturn {
  const [watchlist, setWatchlist] = useLocalStorage<StockInfo[]>(
    'lianghua_watchlist',
    DEFAULT_STOCKS,
  );
  const [searchQuery, setSearchQuery] = useState('');
  const debouncedSearch = useDebounce(searchQuery, 300);

  // Fetch all stocks from API (orval hook + transform select)
  const {
    data: apiStocks = [],
    isLoading,
    error,
    refetch,
  } = useApiStocksApiStocksGet({
    query: {
      staleTime: 300_000,
      select: (resp) => transformStocks(resp),
    },
  });

  // Search stocks via API (orval hook + transform select)
  const { data: searchResults = [], isLoading: isSearching } = useSearchStocksApiSearchStocksGet(
    debouncedSearch.length >= 2 ? { q: debouncedSearch } : undefined,
    {
      query: {
        enabled: debouncedSearch.length >= 2,
        staleTime: 60_000,
        select: (resp) => transformSearchResults(resp),
      },
    },
  );

  // Merge API stocks with watchlist; API stocks supplement local list
  const stocks = apiStocks.length > 0 ? apiStocks : watchlist;

  // Filter by search query (client-side for local list)
  const filteredStocks = searchQuery.length === 0
    ? watchlist
    : watchlist.filter(
        (s) =>
          s.code.toLowerCase().includes(searchQuery.toLowerCase()) ||
          s.name.toLowerCase().includes(searchQuery.toLowerCase()),
      );

  const addStock = useCallback(
    (stock: StockInfo) => {
      setWatchlist((prev) => {
        if (prev.some((s) => s.code === stock.code)) return prev;
        return [...prev, stock];
      });
    },
    [setWatchlist],
  );

  const removeStock = useCallback(
    (code: string) => {
      setWatchlist((prev) => prev.filter((s) => s.code !== code));
    },
    [setWatchlist],
  );

  return {
    stocks,
    filteredStocks,
    isLoading,
    error: error as Error | null,
    searchQuery,
    setSearchQuery,
    searchResults,
    isSearching,
    addStock,
    removeStock,
    watchlist,
    refetch,
  };
}
