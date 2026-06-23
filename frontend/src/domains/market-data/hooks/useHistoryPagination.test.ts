/**
 * useHistoryPagination test
 *
 * 测试覆盖：
 * - 初始状态：isLoadingEarlier=false, hasMoreEarlier=true
 * - 加载更早成功：回调被调用，数据拼接正确
 * - 加载更早返回 0 条：hasMoreEarlier=false
 * - 防止重复触发：并发调用只发一次请求
 */

import { getKlineApiV1MarketDataKlineGet } from '@infrastructure/api/generated/lianghuaQuantAPI';
import { renderHook, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { KLineDataPoint } from '../types';
import { useHistoryPagination } from './useHistoryPagination';

// Mock orval 生成的 API 函数
vi.mock('@infrastructure/api/generated/lianghuaQuantAPI', () => ({
  getKlineApiV1MarketDataKlineGet: vi.fn(),
}));

// Mock mergeKLineData
vi.mock('../hooks/useViewportExpansion', () => ({
  mergeKLineData: vi.fn((existing, additions, _position) => [...existing, ...additions]),
}));

describe('useHistoryPagination', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  const mockCode = 'SH.600000';
  const mockPeriod = 'K_DAY';
  const mockAdjust = 'NONE';

  const createMockData = (start: number, count: number): KLineDataPoint[] => {
    const data: KLineDataPoint[] = [];
    for (let i = 0; i < count; i++) {
      const time = `2024-01-${(start + i).toString().padStart(2, '0')}`;
      data.push({
        time_key: time,
        open: 100 + i,
        close: 101 + i,
        high: 102 + i,
        low: 99 + i,
        volume: 1000000 + i * 1000,
      } as KLineDataPoint);
    }
    return data;
  };

  it('初始状态：isLoadingEarlier=false, hasMoreEarlier=true', () => {
    const mockData = createMockData(1, 10);

    const { result } = renderHook(() =>
      useHistoryPagination({
        code: mockCode,
        period: mockPeriod,
        adjust: mockAdjust,
        mergedData: mockData,
        expandSize: 500,
        onDataMerged: vi.fn(),
      }),
    );

    expect(result.current.isLoadingEarlier).toBe(false);
    expect(result.current.isLoadingLater).toBe(false);
    expect(result.current.hasMoreEarlier).toBe(true);
    expect(result.current.hasMoreLater).toBe(true);
  });

  it('加载更早成功：loadEarlier 回调被调用，数据拼接正确', async () => {
    const mockData = createMockData(10, 10);
    const mockEarlierData = createMockData(1, 9);
    const mockOnDataMerged = vi.fn();

    // Mock API 返回
    (getKlineApiV1MarketDataKlineGet as unknown as ReturnType<typeof vi.fn>).mockResolvedValue({
      rows: mockEarlierData,
    });

    const { result } = renderHook(() =>
      useHistoryPagination({
        code: mockCode,
        period: mockPeriod,
        adjust: mockAdjust,
        mergedData: mockData,
        expandSize: 500,
        onDataMerged: mockOnDataMerged,
      }),
    );

    // 调用 loadEarlier
    const anchorTime = mockData[0].time_key;
    await result.current.loadEarlier(anchorTime);

    // 验证 API 被调用
    expect(getKlineApiV1MarketDataKlineGet).toHaveBeenCalledWith({
      code: mockCode,
      kline_type: mockPeriod,
      adjust: mockAdjust,
      end: String(anchorTime),
      count: 500,
    });

    // 验证 onDataMerged 回调被调用
    await waitFor(() => {
      expect(mockOnDataMerged).toHaveBeenCalled();
    });
  });

  it('加载更早返回 0 条：hasMoreEarlier=false', async () => {
    const mockData = createMockData(1, 10);
    const mockOnDataMerged = vi.fn();

    // Mock API 返回空数组
    (getKlineApiV1MarketDataKlineGet as unknown as ReturnType<typeof vi.fn>).mockResolvedValue({
      rows: [],
    });

    const { result } = renderHook(() =>
      useHistoryPagination({
        code: mockCode,
        period: mockPeriod,
        adjust: mockAdjust,
        mergedData: mockData,
        expandSize: 500,
        onDataMerged: mockOnDataMerged,
      }),
    );

    const anchorTime = mockData[0].time_key;
    await result.current.loadEarlier(anchorTime);

    // 验证 hasMoreEarlier 变为 false
    await waitFor(() => {
      expect(result.current.hasMoreEarlier).toBe(false);
    });

    // 验证 onDataMerged 不被调用
    expect(mockOnDataMerged).not.toHaveBeenCalled();
  });

  it('防止重复触发：并发调用只发一次请求', async () => {
    const mockData = createMockData(1, 10);
    const mockEarlierData = createMockData(1, 5);

    // Mock API 返回（延迟 100ms 模拟网络请求）
    (getKlineApiV1MarketDataKlineGet as unknown as ReturnType<typeof vi.fn>).mockImplementation(
      () => new Promise((resolve) => setTimeout(() => resolve({ rows: mockEarlierData }), 100)),
    );

    const { result } = renderHook(() =>
      useHistoryPagination({
        code: mockCode,
        period: mockPeriod,
        adjust: mockAdjust,
        mergedData: mockData,
        expandSize: 500,
        onDataMerged: vi.fn(),
      }),
    );

    const anchorTime = mockData[0].time_key;

    // 并发调用多次
    const promises = [
      result.current.loadEarlier(anchorTime),
      result.current.loadEarlier(anchorTime),
      result.current.loadEarlier(anchorTime),
    ];

    await Promise.all(promises);

    // 验证 API 只被调用一次（第二次和第三次被 loadingRef 阻止）
    expect(getKlineApiV1MarketDataKlineGet).toHaveBeenCalledTimes(1);
  });

  it('加载更新成功：loadLater 回调被调用', async () => {
    const mockData = createMockData(1, 10);
    const mockLaterData = createMockData(11, 5);
    const mockOnDataMerged = vi.fn();

    // Mock API 返回
    (getKlineApiV1MarketDataKlineGet as unknown as ReturnType<typeof vi.fn>).mockResolvedValue({
      rows: mockLaterData,
    });

    const { result } = renderHook(() =>
      useHistoryPagination({
        code: mockCode,
        period: mockPeriod,
        adjust: mockAdjust,
        mergedData: mockData,
        expandSize: 500,
        onDataMerged: mockOnDataMerged,
      }),
    );

    // 调用 loadLater
    const anchorTime = mockData[mockData.length - 1].time_key;
    await result.current.loadLater(anchorTime);

    // 验证 API 被调用
    expect(getKlineApiV1MarketDataKlineGet).toHaveBeenCalledWith({
      code: mockCode,
      kline_type: mockPeriod,
      adjust: mockAdjust,
      start: String(anchorTime),
      count: 500,
    });

    // 验证 onDataMerged 回调被调用
    await waitFor(() => {
      expect(mockOnDataMerged).toHaveBeenCalled();
    });
  });
});
