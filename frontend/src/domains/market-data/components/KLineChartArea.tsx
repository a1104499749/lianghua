/**
 * KLineChartArea — K 线图表区（RIGHT 58%）
 *
 * 依据 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §9.4
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §5.2.2
 *
 * 职责：
 *   - 渲染 K 线图（Lightweight Charts v5 Canvas）
 *   - 集成 BFF 聚合 markers（通过 KLineChartContainer → MarkerManager）
 *   - 集成 KLineToolbar（指标/周期/工具）
 *   - 集成 MarkerLegend（markers 图例）
 *   - 集成 ResonanceBanner（多周期共振信号，v3.0 §5.2.3）
 *
 * 业务状态从 useKLineDataStore 获取（symbol/period/adjustment/indicators）。
 */

import { MarkerLegend } from '@shared/components/kline';
import { useKLineMarkers } from '@shared/hooks/useKLineMarkers';
import { cn } from '@shared/utils/cn';
import { BarChart3 } from 'lucide-react';
import type React from 'react';
import { useMemo } from 'react';
import { useKLineDataStore } from '../store/useKLineDataStore';
import { KLineChartContainer } from './KLineChartContainer';
import { KLineToolbar } from './KLineToolbar';
import { ResonanceBanner } from './ResonanceBanner';

export interface KLineChartAreaProps {
  /** 股票代码（覆盖 store 中的值） */
  symbol?: string;
  className?: string;
}

export const KLineChartArea: React.FC<KLineChartAreaProps> = ({ symbol, className }) => {
  // 从 useKLineDataStore 获取业务状态
  const storeSymbol = useKLineDataStore((s) => s.currentSymbol);
  const period = useKLineDataStore((s) => s.currentPeriod);
  const adjustment = useKLineDataStore((s) => s.adjustment);
  const count = useKLineDataStore((s) => s.count);
  const indicators = useKLineDataStore((s) => s.indicators);

  const effectiveSymbol = symbol ?? storeSymbol;

  // 获取 BFF 聚合 markers
  const { markers, countsBySource } = useKLineMarkers(effectiveSymbol);

  // 将 KLineMarker 转换为 TradeMarker（KLineChartContainer 接受的格式）
  const tradeMarkers = useMemo(() => {
    return markers.map((m) => ({
      time: m.time,
      side: m.shape === 'arrowUp' ? ('BUY' as const) : ('SELL' as const),
      price: 0,
      quantity: 0,
      note: m.text ?? m.source,
    }));
  }, [markers]);

  // 根据启用的指标生成叠加线（这里简化，实际由后端计算）
  const overlayLines = useMemo(() => {
    return indicators
      .filter((i) => i.enabled && i.type === 'MA')
      .map((i) => ({
        name: `MA${i.params.join(',')}`,
        color: '#3b82f6',
        lineWidth: 1,
        data: [],
      }));
  }, [indicators]);

  return (
    <div
      className={cn(
        'flex h-full w-full min-w-0 flex-col overflow-hidden rounded-md border border-border bg-deep-space-2/40',
        className,
      )}
    >
      {/* 顶部工具栏 */}
      <header className="flex shrink-0 items-center gap-2 border-b border-border px-3 py-1.5">
        <div className="flex items-center gap-1.5">
          <BarChart3 className="h-3.5 w-3.5 text-quantum-blue-light" />
          <span className="font-display text-xs font-semibold">{effectiveSymbol}</span>
        </div>
        <KLineToolbar />
      </header>

      {/* 多周期共振信号横幅（v3.0 §5.2.3） */}
      <ResonanceBanner code={effectiveSymbol} />

      {/* K 线图主体 */}
      <div className="relative min-h-0 flex-1 overflow-hidden">
        <KLineChartContainer
          code={effectiveSymbol}
          period={period}
          chartType="candlestick"
          adjust={adjustment}
          count={count}
          tradeMarkers={tradeMarkers}
          overlayLines={overlayLines}
          height={undefined}
        />
      </div>

      {/* Markers 图例 */}
      <div className="shrink-0 border-t border-border p-1.5">
        <MarkerLegend counts={countsBySource} />
      </div>
    </div>
  );
};

export default KLineChartArea;
