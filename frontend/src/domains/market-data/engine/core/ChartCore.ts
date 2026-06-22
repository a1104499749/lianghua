/**
 * ChartCore — LWC v5 chart 实例管理（创建/配置/销毁）
 *
 * 依据 docs/K线中枢/K线面板优化设计文档-v3.0.md §3.4.1
 *
 * 职责：
 *   - createChart 实例化 + 主题配置
 *   - applyOptions 增量更新
 *   - 销毁时 chart.remove()
 *
 * 不含业务逻辑，纯 LWC API 封装。
 */
import { CrosshairMode, createChart, type IChartApi } from 'lightweight-charts';

export interface ChartCoreOptions {
  width?: number;
  height: number;
  bgColor: string;
  textColor: string;
  gridColor: string;
  crosshairMode?: CrosshairMode;
}

export class ChartCore {
  private chart: IChartApi | null = null;

  attach(container: HTMLDivElement, options: ChartCoreOptions): IChartApi {
    if (this.chart) {
      this.detach();
    }
    this.chart = createChart(container, {
      layout: {
        background: { color: options.bgColor },
        textColor: options.textColor,
      },
      grid: {
        vertLines: { color: options.gridColor },
        horzLines: { color: options.gridColor },
      },
      crosshair: { mode: options.crosshairMode ?? CrosshairMode.Magnet },
      rightPriceScale: { borderColor: options.gridColor },
      timeScale: {
        borderColor: options.gridColor,
        timeVisible: true,
        secondsVisible: false,
        enableConflation: true,
      },
      width: options.width ?? container.clientWidth,
      height: options.height,
    });
    return this.chart;
  }

  get(): IChartApi | null {
    return this.chart;
  }

  applyOptions(options: Parameters<IChartApi['applyOptions']>[0]): void {
    this.chart?.applyOptions(options);
  }

  resize(width: number, height: number): void {
    this.chart?.applyOptions({ width, height });
  }

  detach(): void {
    if (this.chart) {
      this.chart.remove();
      this.chart = null;
    }
  }
}
