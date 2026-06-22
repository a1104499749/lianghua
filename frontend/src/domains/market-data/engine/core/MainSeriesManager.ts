/**
 * MainSeriesManager — 主图 series 管理（Candlestick/Line/Area/...）
 *
 * 依据 docs/K线中枢/K线面板优化设计文档-v3.0.md §3.4.1
 *
 * 职责：
 *   - 通过 ChartTypeAdapter 创建主图 series
 *   - 切换图表类型时复用 chart 实例（只重建 series）
 *   - 同一 adapter 仅数据变化时调用 series.setData，避免不必要的 detach/attach
 *
 * 不含 markers/volume/overlay 逻辑（由各自 Manager 负责）。
 */
import type { IChartApi, ISeriesApi, SeriesType } from 'lightweight-charts';

import type { ChartTypeAdapter } from '../../adapters/ChartTypeAdapter';
import type { KLineDataPoint } from '../../types';

export class MainSeriesManager {
  private chart: IChartApi | null = null;
  private series: ISeriesApi<SeriesType> | null = null;
  private currentAdapter: ChartTypeAdapter | null = null;

  attach(
    chart: IChartApi,
    adapter: ChartTypeAdapter,
    data: KLineDataPoint[],
  ): ISeriesApi<SeriesType> {
    // 同一 adapter 仅数据更新：复用 series，避免重建
    if (this.currentAdapter?.id === adapter.id && this.series && this.chart === chart) {
      this.setData(data);
      return this.series;
    }

    this.detach();
    this.chart = chart;
    this.currentAdapter = adapter;
    this.series = adapter.createSeries(chart, adapter.transform(data));
    return this.series;
  }

  get(): ISeriesApi<SeriesType> | null {
    return this.series;
  }

  setData(data: KLineDataPoint[]): void {
    if (!this.series || !this.currentAdapter) return;
    // adapter.transform 返回 unknown[]，LWC setData 接受具体类型
    // 这里用类型断言绕过泛型（运行时数据格式由 adapter 保证）
    const transformed = this.currentAdapter.transform(data) as Parameters<
      typeof this.series.setData
    >[0];
    this.series.setData(transformed);
  }

  updateRealtimeBar(bar: KLineDataPoint): void {
    if (!this.series || !this.currentAdapter) return;
    const transformed = this.currentAdapter.transform([bar])[0] as Parameters<
      typeof this.series.update
    >[0];
    this.series.update(transformed);
  }

  detach(): void {
    if (this.chart && this.series) {
      try {
        this.chart.removeSeries(this.series);
      } catch {
        // chart 已销毁时忽略
      }
    }
    this.chart = null;
    this.series = null;
    this.currentAdapter = null;
  }
}
