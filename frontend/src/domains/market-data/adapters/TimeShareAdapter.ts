/**
 * TimeShareAdapter - Intraday time-share area chart. Self-registers.
 * Limited indicator support: overlay_only.
 *
 * V5 分时图特性：
 *   - 面积图（收盘价连线 + 渐变填充）
 *   - 昨收基准线（虚线，灰色）
 *   - 均价线（黄色，通过 overlayLines 传入）
 *   - 红涨绿跌（根据昨收价对比决定填充色）
 *
 * 颜色说明：默认使用中性色，KLineChartEngine Effect #2 会根据主题覆盖
 */
import { type AreaData, AreaSeries, type IChartApi, type ISeriesApi, type Time } from 'lightweight-charts';
import type { KLineDataPoint } from '../types';
import { toLwcTime } from '../utils/toLwcTime';
import type { ChartTypeAdapter, IndicatorCompatibility } from './ChartTypeAdapter';
import { ChartTypeRegistry } from './ChartTypeRegistry';

class TimeShareAdapterImpl implements ChartTypeAdapter<AreaData<Time>> {
  id = 'timeshare' as const;
  label = '分时图';
  indicatorCompatibility: IndicatorCompatibility = 'overlay_only';
  showVolume = true;
  supportsOverlayStocks = false;

  transform(data: KLineDataPoint[]): AreaData<Time>[] {
    return data.map((d) => ({ time: toLwcTime(d.time_key) as Time, value: d.close }));
  }

  createSeries(chart: IChartApi, data: AreaData<Time>[]): ISeriesApi<'Area'> {
    // 默认颜色（Engine 层会根据主题/涨跌覆盖）
    const series = chart.addSeries(AreaSeries, {
      lineColor: 'hsl(38 92% 50%)',        // V5 琥珀色（默认上涨色）
      topColor: 'hsla(38, 92%, 50%, 0.18)',
      bottomColor: 'hsla(38, 92%, 50%, 0.01)',
      lineWidth: 2,
      priceLineVisible: false,            // 隐藏默认价格线，用自定义昨收线
      lastValueVisible: true,
    });
    series.setData(data);
    return series;
  }

  updateSeries(series: ISeriesApi<'Area'>, data: AreaData<Time>[]): void {
    series.setData(data);
  }
}

export const TimeShareAdapter = new TimeShareAdapterImpl();
ChartTypeRegistry.register(TimeShareAdapter);
