/**
 * OverlayManager — 叠加线管理（MA/BOLL/因子值时序等）
 *
 * 依据 docs/K线中枢/K线面板优化设计文档-v3.0.md §3.4.1
 *
 * 职责：
 *   - 管理主图上的 overlay line series（MA/BOLL/因子值）
 *   - 增量更新（add/remove/update 单条线）
 *   - 切换图表类型时清理旧 overlay
 */
import { LineSeries, type IChartApi, type ISeriesApi, type SeriesType, type Time } from 'lightweight-charts';

import { toLwcTime } from '../../utils/toLwcTime';

export interface OverlayLineData {
  name: string;
  color: string;
  lineWidth?: number;
  data: Array<{ time: string | number; value: number }>;
}

export class OverlayManager {
  private chart: IChartApi | null = null;
  private lines = new Map<string, ISeriesApi<'Line'>>();

  attach(chart: IChartApi): void {
    this.chart = chart;
  }

  /** 根据 series 实例反查指标名称 */
  getSeriesName(series: ISeriesApi<SeriesType>): string | undefined {
    for (const [name, s] of this.lines.entries()) {
      if (s === series) return name;
    }
    return undefined;
  }

  setLines(lines: OverlayLineData[]): void {
    if (!this.chart) return;
    // 增量更新：移除不再存在的线
    const newNames = new Set(lines.map((l) => l.name));
    for (const [name, series] of this.lines.entries()) {
      if (!newNames.has(name)) {
        try {
          this.chart.removeSeries(series);
        } catch {
          // series 已被 chart.remove() 清理
        }
        this.lines.delete(name);
      }
    }
    // 新增或更新
    for (const line of lines) {
      let series = this.lines.get(line.name);
      if (!series) {
        series = this.chart.addSeries(LineSeries, {
          color: line.color,
          lineWidth: (line.lineWidth ?? 1) as 1,
        });
        this.lines.set(line.name, series);
      } else {
        series.applyOptions({
          color: line.color,
          lineWidth: (line.lineWidth ?? 1) as 1,
        });
      }
      series.setData(line.data.map((p) => ({ time: toLwcTime(p.time) as Time, value: p.value })));
    }
  }

  detach(): void {
    if (this.chart) {
      for (const series of this.lines.values()) {
        try {
          this.chart.removeSeries(series);
        } catch {
          // chart 已销毁
        }
      }
    }
    this.lines.clear();
    this.chart = null;
  }
}
