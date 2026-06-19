/**
 * CrosshairManager — 十字光标管理（修复 U1 + U11）
 *
 * 依据 docs/K线中枢/K线面板优化设计文档-v3.0.md §3.4.3
 *
 * 职责：
 *   - subscribeCrosshairMove 订阅
 *   - Magnet 模式默认（修复 U1）
 *   - 回调通知 Container 层 OHLC 状态 + 叠加指标数值
 *   - 通过 requestAnimationFrame 节流，避免 React 渲染超过 60fps
 *
 * 智能避让算法（U11）由 Container 层的 UI 组件实现，
 * 本 Manager 只提供原始数据。
 */
import type { IChartApi, ISeriesApi, MouseEventParams, SeriesType } from 'lightweight-charts';

import type { CrosshairUpdate } from '../types';

export type CrosshairHandler = (update: CrosshairUpdate) => void;

export interface CrosshairManagerOptions {
  /** 系列 -> 名称映射（用于返回 MA/BOLL 等叠加指标数值） */
  getSeriesName?: (series: ISeriesApi<SeriesType>) => string | undefined;
}

interface CrosshairSeriesData {
  open?: number;
  high?: number;
  low?: number;
  close?: number;
  volume?: number;
  value?: number;
}

export class CrosshairManager {
  private chart: IChartApi | null = null;
  private handler: CrosshairHandler | null = null;
  private callback: ((param: MouseEventParams) => void) | null = null;
  private rafId: number | null = null;
  private pendingUpdate: CrosshairUpdate | null = null;
  private getSeriesName: CrosshairManagerOptions['getSeriesName'] = undefined;

  attach(chart: IChartApi, handler: CrosshairHandler, options: CrosshairManagerOptions = {}): void {
    this.chart = chart;
    this.handler = handler;
    this.getSeriesName = options.getSeriesName;

    this.callback = (param: MouseEventParams) => {
      if (!this.handler) return;

      const update: CrosshairUpdate = {
        time: (param.time as string | number | null) ?? null,
        price: (param.point?.y ?? null) as number | null,
      };

      if (param.point) {
        update.cursorPoint = { x: param.point.x, y: param.point.y };
      }

      const overlayValues: CrosshairUpdate['overlayValues'] = [];

      if (param.seriesData) {
        for (const [series, data] of param.seriesData.entries()) {
          const first = data as CrosshairSeriesData | undefined;
          if (!first || typeof first !== 'object') continue;

          const isMainSeries =
            first.open !== undefined ||
            first.high !== undefined ||
            first.low !== undefined ||
            first.close !== undefined;

          if (isMainSeries) {
            if (first.open !== undefined) update.open = first.open;
            if (first.high !== undefined) update.high = first.high;
            if (first.low !== undefined) update.low = first.low;
            if (first.close !== undefined) update.close = first.close;
            if (first.volume !== undefined) update.volume = first.volume;
          } else if (first.value !== undefined) {
            overlayValues.push({
              name: this.getSeriesName?.(series) ?? '指标',
              value: first.value,
              color: this.tryGetSeriesColor(series),
            });
          }
        }
      }

      if (overlayValues.length > 0) {
        update.overlayValues = overlayValues;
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

  private tryGetSeriesColor(series: ISeriesApi<SeriesType>): string | undefined {
    try {
      const opts = series.options() as unknown as Record<string, unknown>;
      return typeof opts.color === 'string' ? opts.color : undefined;
    } catch {
      return undefined;
    }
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
    this.getSeriesName = undefined;
  }
}
