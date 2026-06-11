/**
 * Stock selection & watchlist store (Zustand + persist + devtools).
 * Persists user's current stock/period selection and watchlist to localStorage.
 * Also manages delete confirmation dialog state.
 */

import { create } from 'zustand';
import { devtools, persist } from 'zustand/middleware';
import type { KLinePeriod, ChartTypeVariant } from '@/types/common';
import type { StockInfo } from '@/types/stock';
import type { OverlayStockState } from '@/types/kline';

interface StockState {
  /** Currently selected stock code (e.g. "SH.600519") */
  currentStock: string;
  /** Currently selected K-line period */
  currentPeriod: KLinePeriod;
  /** User watchlist */
  watchlist: StockInfo[];

  /** Current chart display type */
  chartType: ChartTypeVariant;
  /** Overlay stock configurations */
  overlayStocks: OverlayStockState[];

  /** Delete stock confirmation dialog state */
  deleteStockDialogOpen: boolean;
  /** Stock being considered for deletion */
  deletingStock: StockInfo | null;

  // Actions
  setCurrentStock: (code: string) => void;
  setCurrentPeriod: (period: KLinePeriod) => void;
  addToWatchlist: (stock: StockInfo) => void;
  removeFromWatchlist: (code: string) => void;
  isInWatchlist: (code: string) => boolean;

  setChartType: (type: ChartTypeVariant) => void;
  addOverlayStock: (stock: OverlayStockState) => void;
  removeOverlayStock: (code: string) => void;
  updateOverlayMode: (code: string, mode: OverlayStockState['mode']) => void;
  clearOverlayStocks: () => void;

  /** Open or close the delete stock confirmation dialog */
  setDeleteStockDialog: (open: boolean, stock?: StockInfo) => void;
}

export const useStockStore = create<StockState>()(
  devtools(
    persist(
      (set, get) => ({
        currentStock: '',
        currentPeriod: 'day',
        watchlist: [],

        chartType: 'candlestick',
        overlayStocks: [],

        deleteStockDialogOpen: false,
        deletingStock: null,

        setCurrentStock: (code) =>
          set({ currentStock: code }, false, 'setCurrentStock'),

        setCurrentPeriod: (period) =>
          set({ currentPeriod: period }, false, 'setCurrentPeriod'),

        addToWatchlist: (stock) =>
          set(
            (state) => {
              // Prevent duplicates
              if (state.watchlist.some((s) => s.code === stock.code)) {
                return state;
              }
              return { watchlist: [...state.watchlist, stock] };
            },
            false,
            'addToWatchlist',
          ),

        removeFromWatchlist: (code) =>
          set(
            (state) => ({
              watchlist: state.watchlist.filter((s) => s.code !== code),
            }),
            false,
            'removeFromWatchlist',
          ),

        isInWatchlist: (code) => get().watchlist.some((s) => s.code === code),

        setChartType: (type) =>
          set({ chartType: type }, false, 'setChartType'),

        addOverlayStock: (stock) =>
          set(
            (state) => {
              // Prevent duplicates
              if (state.overlayStocks.some((s) => s.code === stock.code)) {
                return state;
              }
              return { overlayStocks: [...state.overlayStocks, stock] };
            },
            false,
            'addOverlayStock',
          ),

        removeOverlayStock: (code) =>
          set(
            (state) => ({
              overlayStocks: state.overlayStocks.filter((s) => s.code !== code),
            }),
            false,
            'removeOverlayStock',
          ),

        updateOverlayMode: (code, mode) =>
          set(
            (state) => ({
              overlayStocks: state.overlayStocks.map((s) =>
                s.code === code ? { ...s, mode } : s,
              ),
            }),
            false,
            'updateOverlayMode',
          ),

        clearOverlayStocks: () =>
          set({ overlayStocks: [] }, false, 'clearOverlayStocks'),

        setDeleteStockDialog: (open, stock) =>
          set(
            {
              deleteStockDialogOpen: open,
              deletingStock: open ? (stock ?? null) : null,
            },
            false,
            'setDeleteStockDialog',
          ),
      }),
      {
        name: 'StockStore',
        partialize: (state) => ({
          currentStock: state.currentStock,
          currentPeriod: state.currentPeriod,
          watchlist: state.watchlist,
          chartType: state.chartType,
        }),
      },
    ),
    { name: 'StockStore' },
  ),
);
