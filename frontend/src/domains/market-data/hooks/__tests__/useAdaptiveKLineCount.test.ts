import { renderHook, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { useAdaptiveKLineCount } from '../useAdaptiveKLineCount';

describe('useAdaptiveKLineCount', () => {
  const observe = vi.fn();
  const disconnect = vi.fn();
  const instances: MockResizeObserver[] = [];

  class MockResizeObserver {
    observe = observe;
    unobserve = vi.fn();
    disconnect = disconnect;
    callback: ResizeObserverCallback;

    constructor(callback: ResizeObserverCallback) {
      this.callback = callback;
      instances.push(this);
    }

    trigger(entry: Partial<ResizeObserverEntry>) {
      this.callback([entry as ResizeObserverEntry], this as unknown as ResizeObserver);
    }
  }

  beforeEach(() => {
    instances.length = 0;
    vi.stubGlobal('ResizeObserver', MockResizeObserver);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('根据容器宽度和周期计算 count', () => {
    const el = document.createElement('div');
    Object.defineProperty(el, 'clientWidth', { value: 800, configurable: true });
    const ref = { current: el };

    const { result } = renderHook(() => useAdaptiveKLineCount(ref, 'K_DAY'));
    // 800 / 8 * 2 = 200，再被 K_DAY 下界 200 裁剪
    expect(result.current).toBe(200);
  });

  it('分钟线受不同下界限制', () => {
    const el = document.createElement('div');
    Object.defineProperty(el, 'clientWidth', { value: 800, configurable: true });
    const ref = { current: el };

    const { result } = renderHook(() => useAdaptiveKLineCount(ref, 'K_1M'));
    // 800 / 8 * 2 = 200，被 K_1M 下界 500 提升
    expect(result.current).toBe(500);
  });

  it('ResizeObserver 变化时更新 count', async () => {
    const el = document.createElement('div');
    Object.defineProperty(el, 'clientWidth', { value: 2000, configurable: true });
    const ref = { current: el };

    const { result } = renderHook(() => useAdaptiveKLineCount(ref, 'K_DAY'));
    // 初始 2000 / 8 * 2 = 500
    expect(result.current).toBe(500);

    const instance = instances[0];
    Object.defineProperty(el, 'clientWidth', { value: 4000, configurable: true });
    instance.trigger({ target: el, contentRect: { width: 4000 } as DOMRectReadOnly });

    // 4000 / 8 * 2 = 1000，被 K_DAY 上界 2000 裁剪
    await waitFor(() => expect(result.current).toBe(1000));
  });
});
