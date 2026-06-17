/**
 * MainSeriesManager — 主图 series 管理（Candlestick/Line/Area/...）
 *
 * 依据 docs/K线中枢/K线面板优化设计文档-v3.0.md §3.4.1
 *
 * 职责：
 *   - 通过 ChartTypeAdapter 创建主图 series
 *   - 切换图表类型时复用 chart 实例（只重建 series）
 *   - setData 更新主图数据
 *
 * 不含 markers/volume/overlay 逻辑（由各自 Manager 负责）。
 */
import type { ISeriesApi, SeriesType } from 'lightweight-charts';

import type { ChartTypeAdapter } from '../../adapters/ChartTypeAdapter';
import type { KLineDataPoint } from '../../types';

export class MainSeriesManager {
  private series: ISeriesApi<SeriesType> | null = null;
  private currentAdapter: ChartTypeAdapter | null = null;

  attach(
    chart: Parameters<ChartTypeAdapter['createSeries']>[0],
    adapter: ChartTypeAdapter,
    data: KLineDataPoint[],
  ): ISeriesApi<SeriesType> {
    // 切换图表类型时先移除旧 series
    this.detach();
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

  detach(): void {
    // LWC v5 series 由 chart.remove() 自动清理，这里只清引用
    this.series = null;
    this.currentAdapter = null;
  }
}
