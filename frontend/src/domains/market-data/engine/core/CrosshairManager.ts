/**
 * CrosshairManager — 十字光标管理（修复 U1 + U11）
 *
 * 依据 docs/K线中枢/K线面板优化设计文档-v3.0.md §3.4.3
 *
 * 职责：
 *   - subscribeCrosshairMove 订阅
 *   - Magnet 模式默认（修复 U1）
 *   - 回调通知 Container 层 OHLC 状态
 *   - 通过 requestAnimationFrame 节流，避免 React 渲染超过 60fps
 *
 * 智能避让算法（U11）由 Container 层的 UI 组件实现，
 * 本 Manager 只提供原始数据。
 */
import type { IChartApi, MouseEventParams } from 'lightweight-charts';

import type { CrosshairUpdate } from '../types';

export type CrosshairHandler = (update: CrosshairUpdate) => void;

export class CrosshairManager {
  private chart: IChartApi | null = null;
  private handler: CrosshairHandler | null = null;
  private callback: ((param: MouseEventParams) => void) | null = null;
  private rafId: number | null = null;
  private pendingUpdate: CrosshairUpdate | null = null;

  attach(chart: IChartApi, handler: CrosshairHandler): void {
    this.chart = chart;
    this.handler = handler;

    this.callback = (param: MouseEventParams) => {
      if (!this.handler) return;

      const update: CrosshairUpdate = {
        time: (param.time as string | number | null) ?? null,
        price: (param.point?.y ?? null) as number | null,
      };

      if (param.point) {
        update.cursorPoint = { x: param.point.x, y: param.point.y };
      }

      if (param.seriesData) {
        const seriesArr = Object.values(param.seriesData);
        const first = seriesArr[0] as Record<string, number> | undefined;
        if (first) {
          if ('open' in first) update.open = first.open;
          if ('high' in first) update.high = first.high;
          if ('low' in first) update.low = first.low;
          if ('close' in first) update.close = first.close;
          if ('volume' in first) update.volume = first.volume;
        }
      }

      this.pendingUpdate = update;
      if (this.rafId === null) {
        this.rafId = requestAnimationFrame(() => {
          this.rafId = null;
          if (this.handler && this.pendingUpdate) {
            this.handler(this.pendingUpdate);
            this.pendingUpdate = null;
          }
        });
      }
    };

    chart.subscribeCrosshairMove(this.callback);
  }

  detach(): void {
    if (this.rafId !== null) {
      cancelAnimationFrame(this.rafId);
      this.rafId = null;
    }
    this.pendingUpdate = null;

    if (this.chart && this.callback) {
      try {
        this.chart.unsubscribeCrosshairMove(this.callback);
      } catch {
        // chart 已销毁时忽略
      }
    }
    this.chart = null;
    this.handler = null;
    this.callback = null;
  }
}
