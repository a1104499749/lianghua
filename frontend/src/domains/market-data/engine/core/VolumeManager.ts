/**
 * VolumeManager — 成交量副图 series 管理
 *
 * 依据 docs/K线中枢/K线面板优化设计文档-v3.0.md §3.4.1
 *
 * 职责：
 *   - 创建成交量 HistogramSeries（独立 priceScaleId='volume'）
 *   - 按涨跌着色（close >= open → volumeUp，否则 volumeDown）
 *   - scaleMargins 顶部留 80% 空间给主图
 */
import { HistogramSeries, type IChartApi, type ISeriesApi, type Time } from 'lightweight-charts';
import type { KLineDataPoint } from '../../types';
import { toLwcTime } from '../../utils/toLwcTime';

export interface VolumeColors {
  volumeUp: string;
  volumeDown: string;
}

export class VolumeManager {
  private series: ISeriesApi<'Histogram'> | null = null;
  private chart: IChartApi | null = null;
  /** 最近一次 setData 的数据缓存，用于 setColors 重新着色（主题切换时复用） */
  private lastData: KLineDataPoint[] = [];

  attach(chart: IChartApi, data: KLineDataPoint[], colors: VolumeColors): ISeriesApi<'Histogram'> {
    if (this.series && this.chart === chart) {
      this.setData(data, colors);
      return this.series;
    }
    this.detach();
    this.chart = chart;
    this.series = chart.addSeries(HistogramSeries, {
      priceFormat: { type: 'volume' },
      priceScaleId: 'volume',
      color: colors.volumeUp,
    });
    this.series.priceScale().applyOptions({ scaleMargins: { top: 0.8, bottom: 0 } });
    this.setData(data, colors);
    return this.series;
  }

  setData(data: KLineDataPoint[], colors: VolumeColors): void {
    if (!this.series) return;
    this.lastData = data;
    this.series.setData(
      data.map((d) => ({
        time: toLwcTime(d.time_key) as Time,
        value: d.volume,
        color: d.close >= d.open ? colors.volumeUp : colors.volumeDown,
      })),
    );
  }

  /**
   * 仅更新颜色（不重新设置数据），用于主题切换时复用 lastData 重新着色。
   * 避免触发完整的 setData 重排，性能优于 setData。
   */
  setColors(colors: VolumeColors): void {
    if (!this.series || this.lastData.length === 0) return;
    this.series.setData(
      this.lastData.map((d) => ({
        time: toLwcTime(d.time_key) as Time,
        value: d.volume,
        color: d.close >= d.open ? colors.volumeUp : colors.volumeDown,
      })),
    );
  }

  detach(): void {
    if (this.chart && this.series) {
      try {
        this.chart.removeSeries(this.series);
      } catch {
        /* chart 已销毁 */
      }
    }
    this.series = null;
    this.chart = null;
    this.lastData = [];
  }
}
