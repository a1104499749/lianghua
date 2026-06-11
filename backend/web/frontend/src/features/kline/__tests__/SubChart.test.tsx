import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import React from 'react';
import SubChart from '../SubChart';

// Mock lightweight-charts
vi.mock('lightweight-charts', () => ({
  createChart: vi.fn(() => ({
    remove: vi.fn(),
    timeScale: () => ({
      setVisibleLogicalRange: vi.fn(),
      fitContent: vi.fn(),
    }),
    applyOptions: vi.fn(),
    addSeries: vi.fn(() => ({
      setData: vi.fn(),
      setMarkers: vi.fn(),
    })),
  })),
  CandlestickSeries: {},
  LineSeries: {},
  HistogramSeries: {},
  CrosshairMode: { Normal: 0 },
  LineStyle: { Dashed: 1, Solid: 0 },
  ColorType: { Solid: 0 },
}));

// Mock other dependencies
vi.mock('@/config/constants', () => ({
  COLORS: {
    accentPrimary: '#3b82f6',
    borderColor: '#333',
    bgSecondary: '#1e1e1e',
    textMuted: '#888',
  },
}));

vi.mock('@/stores/useIndicatorStore', () => ({
  useIndicatorStore: vi.fn(() => ({
    subPanelHeights: {},
  })),
}));

vi.mock('@/contexts/ChartSyncContext', () => ({
  useOptionalChartSyncContext: vi.fn(() => null),
}));

vi.mock('@/utils/timeFormat', () => ({
  toLwcTime: vi.fn((timeKey: string) => {
    if (timeKey.length === 10) return timeKey;
    return Math.floor(new Date(timeKey).getTime() / 1000);
  }),
}));

describe('SubChart', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('should render empty state when no results', () => {
    render(<SubChart results={[]} />);
    
    expect(screen.getByText('选择独立指标（MACD / RSI / KDJ 等）')).toBeInTheDocument();
  });

  it('should render indicator panels when results provided', () => {
    const mockResults = [
      {
        id: 'macd',
        name: 'MACD',
        histogram: {
          id: 'macd-histogram',
          data: [
            { time_key: '2024-02-26', value: 0.5 },
            { time_key: '2024-02-27', value: 0.8 },
          ],
        },
        series: [
          {
            id: 'macd-line',
            data: [
              { time_key: '2024-02-26', value: 0.5 },
              { time_key: '2024-02-27', value: 0.8 },
            ],
            color: '#F59E0B',
          },
        ],
      },
    ];

    render(<SubChart results={mockResults} />);
    
    // Should render the container
    const container = document.querySelector('[class*="MuiBox"]');
    expect(container).toBeInTheDocument();
  });

  it('should handle result with only series (no histogram)', () => {
    const mockResults = [
      {
        id: 'rsi',
        name: 'RSI',
        histogram: null,
        series: [
          {
            id: 'rsi-line',
            data: [
              { time_key: '2024-02-26', value: 50 },
              { time_key: '2024-02-27', value: 55 },
            ],
            color: '#3B82F6',
          },
        ],
      },
    ];

    render(<SubChart results={mockResults} />);
    
    const container = document.querySelector('[class*="MuiBox"]');
    expect(container).toBeInTheDocument();
  });

  it('should handle result with only histogram (no series)', () => {
    const mockResults = [
      {
        id: 'macd',
        name: 'MACD',
        histogram: {
          id: 'macd-histogram',
          data: [
            { time_key: '2024-02-26', value: 0.5 },
            { time_key: '2024-02-27', value: 0.8 },
          ],
        },
        series: [],
      },
    ];

    render(<SubChart results={mockResults} />);
    
    const container = document.querySelector('[class*="MuiBox"]');
    expect(container).toBeInTheDocument();
  });
});
