/**
 * useDataLoading 测试
 *
 * 覆盖：
 *   - LoadingStateBus 基本状态设置和获取
 *   - 订阅和通知机制
 *   - 取消订阅
 *   - 多资产整体状态计算（computeOverallStatus）
 *   - useDataLoading hook
 *   - useMultiDataLoading hook
 */

import { renderHook, act } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  LoadingStateBus,
  computeOverallStatus,
  loadingStateBus,
  useDataLoading,
  useMultiDataLoading,
} from '../useDataLoading';

describe('LoadingStateBus', () => {
  let bus: LoadingStateBus;

  beforeEach(() => {
    bus = new LoadingStateBus();
  });

  afterEach(() => {
    bus.clear();
  });

  it('getStatus 返回默认 idle 状态', () => {
    const state = bus.getStatus('asset-1');
    expect(state.status).toBe('idle');
    expect(state.progress).toBe(0);
    expect(state.error).toBeUndefined();
  });

  it('setStatus 设置 loading 状态后可被 getStatus 读取', () => {
    bus.setStatus('asset-1', 'loading', 0.5);
    const state = bus.getStatus('asset-1');
    expect(state.status).toBe('loading');
    expect(state.progress).toBe(0.5);
  });

  it('setStatus 设置 ready 状态时 progress 默认为 1', () => {
    bus.setStatus('asset-1', 'ready');
    const state = bus.getStatus('asset-1');
    expect(state.status).toBe('ready');
    expect(state.progress).toBe(1);
  });

  it('setStatus 设置 error 状态时携带 error 信息', () => {
    bus.setStatus('asset-1', 'error', undefined, 'network error');
    const state = bus.getStatus('asset-1');
    expect(state.status).toBe('error');
    expect(state.error).toBe('network error');
  });

  it('setStatus 相同状态不触发重复通知', () => {
    const callback = vi.fn();
    bus.subscribe('asset-1', callback);
    const callCountBefore = callback.mock.calls.length;

    // 再次设置相同状态
    bus.setStatus('asset-1', 'idle', 0);
    expect(callback.mock.calls.length).toBe(callCountBefore);
  });

  it('subscribe 订阅后立即推送当前状态', () => {
    bus.setStatus('asset-1', 'loading', 0.3);
    const callback = vi.fn();
    bus.subscribe('asset-1', callback);
    expect(callback).toHaveBeenCalledTimes(1);
    expect(callback).toHaveBeenCalledWith(
      expect.objectContaining({ status: 'loading', progress: 0.3 }),
    );
  });

  it('subscribe 订阅后状态变化时触发通知', () => {
    const callback = vi.fn();
    bus.subscribe('asset-1', callback);
    const initialCalls = callback.mock.calls.length;

    bus.setStatus('asset-1', 'loading', 0.5);
    expect(callback.mock.calls.length).toBe(initialCalls + 1);
    expect(callback).toHaveBeenLastCalledWith(
      expect.objectContaining({ status: 'loading', progress: 0.5 }),
    );
  });

  it('subscribe 返回取消订阅函数，调用后不再接收通知', () => {
    const callback = vi.fn();
    const unsubscribe = bus.subscribe('asset-1', callback);
    const callCount = callback.mock.calls.length;

    unsubscribe();
    bus.setStatus('asset-1', 'loading', 0.8);

    expect(callback.mock.calls.length).toBe(callCount);
  });

  it('subscribeAll 订阅所有资产状态变化', () => {
    const callback = vi.fn();
    bus.subscribeAll(callback);
    const initialCalls = callback.mock.calls.length;

    bus.setStatus('asset-1', 'loading');
    bus.setStatus('asset-2', 'ready');

    expect(callback.mock.calls.length).toBe(initialCalls + 2);
    expect(callback).toHaveBeenCalledWith(
      'asset-1',
      expect.objectContaining({ status: 'loading' }),
    );
    expect(callback).toHaveBeenCalledWith(
      'asset-2',
      expect.objectContaining({ status: 'ready' }),
    );
  });

  it('subscribeAll 取消订阅后不再接收通知', () => {
    const callback = vi.fn();
    const unsubscribe = bus.subscribeAll(callback);
    const callCount = callback.mock.calls.length;

    unsubscribe();
    bus.setStatus('asset-1', 'loading');

    expect(callback.mock.calls.length).toBe(callCount);
  });

  it('clear 清空所有状态和监听器', () => {
    const cb1 = vi.fn();
    const cb2 = vi.fn();
    bus.setStatus('asset-1', 'loading');
    bus.subscribe('asset-1', cb1);
    bus.subscribeAll(cb2);

    bus.clear();

    expect(bus.getStatus('asset-1').status).toBe('idle');

    // 清空后设置状态，之前的监听器不应收到通知
    const cb1Count = cb1.mock.calls.length;
    const cb2Count = cb2.mock.calls.length;
    bus.setStatus('asset-1', 'ready');
    expect(cb1.mock.calls.length).toBe(cb1Count);
    expect(cb2.mock.calls.length).toBe(cb2Count);
  });

  it('不同 assetId 状态互不干扰', () => {
    bus.setStatus('asset-1', 'loading', 0.5);
    bus.setStatus('asset-2', 'ready');

    expect(bus.getStatus('asset-1').status).toBe('loading');
    expect(bus.getStatus('asset-2').status).toBe('ready');
  });

  it('error 状态切换到 ready 时清除 error 字段', () => {
    bus.setStatus('asset-1', 'error', undefined, 'fail');
    expect(bus.getStatus('asset-1').error).toBe('fail');

    bus.setStatus('asset-1', 'ready');
    expect(bus.getStatus('asset-1').status).toBe('ready');
    expect(bus.getStatus('asset-1').error).toBeUndefined();
  });
});

describe('computeOverallStatus', () => {
  it('空数组返回 ready', () => {
    const result = computeOverallStatus([]);
    expect(result.status).toBe('ready');
    expect(result.progress).toBe(1);
  });

  it('全部 ready → overall ready', () => {
    const result = computeOverallStatus([
      { status: 'ready', progress: 1 },
      { status: 'ready', progress: 1 },
    ]);
    expect(result.status).toBe('ready');
    expect(result.progress).toBe(1);
  });

  it('只要有一个 loading → overall loading', () => {
    const result = computeOverallStatus([
      { status: 'ready', progress: 1 },
      { status: 'loading', progress: 0.5 },
      { status: 'ready', progress: 1 },
    ]);
    expect(result.status).toBe('loading');
  });

  it('只要有一个 error → overall error（优先级最高）', () => {
    const result = computeOverallStatus([
      { status: 'loading', progress: 0.5 },
      { status: 'error', progress: 0, error: 'fail' },
      { status: 'ready', progress: 1 },
    ]);
    expect(result.status).toBe('error');
    expect(result.error).toBe('fail');
  });

  it('全部 idle → overall idle', () => {
    const result = computeOverallStatus([
      { status: 'idle', progress: 0 },
      { status: 'idle', progress: 0 },
    ]);
    expect(result.status).toBe('idle');
  });

  it('idle + ready → overall idle（idle 优先级高于 ready）', () => {
    const result = computeOverallStatus([
      { status: 'idle', progress: 0 },
      { status: 'ready', progress: 1 },
    ]);
    expect(result.status).toBe('idle');
  });

  it('进度为所有资产进度的平均值', () => {
    const result = computeOverallStatus([
      { status: 'loading', progress: 0.2 },
      { status: 'loading', progress: 0.6 },
      { status: 'loading', progress: 1.0 },
    ]);
    expect(result.progress).toBeCloseTo(0.6);
  });
});

describe('useDataLoading hook', () => {
  beforeEach(() => {
    loadingStateBus.clear();
  });

  afterEach(() => {
    loadingStateBus.clear();
  });

  it('初始返回 idle 状态', () => {
    const { result } = renderHook(() => useDataLoading('test-asset'));
    expect(result.current.status).toBe('idle');
    expect(result.current.progress).toBe(0);
  });

  it('状态变化时触发重渲染', () => {
    const { result } = renderHook(() => useDataLoading('test-asset'));

    act(() => {
      loadingStateBus.setStatus('test-asset', 'loading', 0.5);
    });

    expect(result.current.status).toBe('loading');
    expect(result.current.progress).toBe(0.5);
  });

  it('订阅不同 assetId 互不干扰', () => {
    const { result: r1 } = renderHook(() => useDataLoading('asset-a'));
    const { result: r2 } = renderHook(() => useDataLoading('asset-b'));

    act(() => {
      loadingStateBus.setStatus('asset-a', 'loading', 0.3);
      loadingStateBus.setStatus('asset-b', 'ready');
    });

    expect(r1.current.status).toBe('loading');
    expect(r2.current.status).toBe('ready');
  });

  it('卸载后取消订阅（不泄漏）', () => {
    const { unmount } = renderHook(() => useDataLoading('test-asset'));
    unmount();

    // 卸载后设置状态不应有异常
    act(() => {
      loadingStateBus.setStatus('test-asset', 'loading');
    });

    expect(loadingStateBus.getStatus('test-asset').status).toBe('loading');
  });

  it('assetId 变化时重新订阅新的资产', () => {
    const { result, rerender } = renderHook(
      ({ assetId }) => useDataLoading(assetId),
      { initialProps: { assetId: 'asset-1' } },
    );

    act(() => {
      loadingStateBus.setStatus('asset-1', 'loading', 0.5);
    });
    expect(result.current.status).toBe('loading');

    rerender({ assetId: 'asset-2' });

    // 切换到新资产，新资产初始是 idle
    expect(result.current.status).toBe('idle');

    act(() => {
      loadingStateBus.setStatus('asset-2', 'ready');
    });
    expect(result.current.status).toBe('ready');

    // 旧资产状态变化不影响
    act(() => {
      loadingStateBus.setStatus('asset-1', 'error', undefined, 'old');
    });
    expect(result.current.status).toBe('ready');
  });
});

describe('useMultiDataLoading hook', () => {
  beforeEach(() => {
    loadingStateBus.clear();
  });

  afterEach(() => {
    loadingStateBus.clear();
  });

  it('初始状态所有资产都是 idle，overallStatus 为 idle', () => {
    const { result } = renderHook(() =>
      useMultiDataLoading(['a1', 'a2', 'a3']),
    );
    expect(result.current.overallStatus).toBe('idle');
    expect(result.current.overallProgress).toBe(0);
    expect(Object.keys(result.current.states)).toHaveLength(3);
  });

  it('部分资产 loading 时 overallStatus 为 loading', () => {
    const { result } = renderHook(() =>
      useMultiDataLoading(['a1', 'a2']),
    );

    act(() => {
      loadingStateBus.setStatus('a1', 'loading', 0.5);
    });

    expect(result.current.overallStatus).toBe('loading');
    expect(result.current.states.a1.status).toBe('loading');
    expect(result.current.states.a2.status).toBe('idle');
  });

  it('全部 ready 时 overallStatus 为 ready', () => {
    const { result } = renderHook(() =>
      useMultiDataLoading(['a1', 'a2']),
    );

    act(() => {
      loadingStateBus.setStatus('a1', 'ready');
      loadingStateBus.setStatus('a2', 'ready');
    });

    expect(result.current.overallStatus).toBe('ready');
    expect(result.current.overallProgress).toBe(1);
  });

  it('有 error 时 overallStatus 为 error', () => {
    const { result } = renderHook(() =>
      useMultiDataLoading(['a1', 'a2']),
    );

    act(() => {
      loadingStateBus.setStatus('a1', 'loading', 0.5);
      loadingStateBus.setStatus('a2', 'error', undefined, 'fail');
    });

    expect(result.current.overallStatus).toBe('error');
    expect(result.current.states.a2.error).toBe('fail');
  });

  it('assetIds 变化时重新订阅', () => {
    const { result, rerender } = renderHook(
      ({ ids }) => useMultiDataLoading(ids),
      { initialProps: { ids: ['a1'] as string[] } },
    );

    act(() => {
      loadingStateBus.setStatus('a1', 'ready');
    });
    expect(result.current.overallStatus).toBe('ready');

    rerender({ ids: ['a2', 'a3'] });

    // 新资产初始是 idle
    expect(result.current.overallStatus).toBe('idle');
    expect(result.current.states.a1).toBeUndefined();
    expect(result.current.states.a2).toBeDefined();
    expect(result.current.states.a3).toBeDefined();
  });

  it('进度为所有资产的平均值', () => {
    const { result } = renderHook(() =>
      useMultiDataLoading(['a1', 'a2']),
    );

    act(() => {
      loadingStateBus.setStatus('a1', 'loading', 0.2);
      loadingStateBus.setStatus('a2', 'loading', 0.8);
    });

    expect(result.current.overallProgress).toBeCloseTo(0.5);
  });

  it('空数组返回 ready', () => {
    const { result } = renderHook(() => useMultiDataLoading([]));
    expect(result.current.overallStatus).toBe('ready');
    expect(result.current.overallProgress).toBe(1);
  });
});
