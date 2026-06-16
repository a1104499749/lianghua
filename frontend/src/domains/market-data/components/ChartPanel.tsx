/**
 * ChartPanel — K线图中央面板
 *
 * 依据 docs/ui/06_UI设计方案_Quant_Terminal_Pro.md §5.1
 *   - K线图区域占据 60% 宽度，Lightweight Charts 渲染
 *   - 顶部工具栏：周期切换、图表类型切换、复权切换
 *   - 摘要：起止日期、价格区间、收益率
 *   - 状态栏：当前价/涨跌/成交量
 */

import { QuantumText } from '@shared/components/quantum';
import { Badge, Button, Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@shared/components/ui';
import { cn } from '@shared/utils/cn';
import { formatNumber, formatPercent } from '@shared/utils/format';
import { BarChart3, ChevronDown, RefreshCcw } from 'lucide-react';
import { useMemo, useState } from 'react';

// `formatPercent` is used for backend decimal ratios (e.g. 0.0523) only

import { useKLineSummary } from '../hooks/useKLineSummary';
import type { ChartTypeVariant } from '../types';
import { KLINE_PERIOD_OPTIONS, type KLinePeriod } from '../types/KLinePeriod';
import { KLineChartContainer } from './KLineChartContainer';

interface AdjustOption {
  value: 'NONE' | 'FORWARD' | 'BACKWARD';
  label: string;
}

const ADJUST_OPTIONS: AdjustOption[] = [
  { value: 'NONE', label: '不复权' },
  { value: 'FORWARD', label: '前复权' },
  { value: 'BACKWARD', label: '后复权' },
];

interface ChartTypeOption {
  value: ChartTypeVariant;
  label: string;
}

const CHART_TYPE_OPTIONS: ChartTypeOption[] = [
  { value: 'candlestick', label: '蜡烛' },
  { value: 'line', label: '折线' },
  { value: 'heikin_ashi', label: 'Heikin' },
  { value: 'hollow_candle', label: '空心' },
  { value: 'ohlc_bar', label: 'OHLC' },
  { value: 'area', label: '面积' },
  { value: 'timeshare', label: '分时' },
];

export interface ChartPanelProps {
  code: string;
  className?: string;
}

export function ChartPanel({ code, className }: ChartPanelProps) {
  const [period, setPeriod] = useState<KLinePeriod>('K_DAY');
  const [chartType, setChartType] = useState<ChartTypeVariant>('candlestick');
  const [adjust, setAdjust] = useState<'NONE' | 'FORWARD' | 'BACKWARD'>('NONE');
  const [count, setCount] = useState(240);
  const [quoteRefreshAt, setQuoteRefreshAt] = useState(Date.now());

  const summary = useKLineSummary(code, period);

  const liveQuote = useMemo(() => {
    // 简单基于 code 的伪最新价（待后端 quote 接入后改为 WS）
    let h = 0;
    for (let i = 0; i < code.length; i++) h = (h * 31 + code.charCodeAt(i)) >>> 0;
    return {
      last: (h % 1000) / 10 + 5,
      change: ((h % 200) - 100) / 100,
      changePct: (((h % 200) - 100) / 100 / ((h % 1000) / 10 + 5)) * 100,
    };
  }, [code, quoteRefreshAt]);

  return (
    <section
      className={cn(
        'flex h-full w-full flex-col overflow-hidden rounded-lg border border-border bg-deep-space-2/60',
        className,
      )}
    >
      {/* Toolbar */}
      <header className="flex shrink-0 flex-wrap items-center gap-2 border-b border-border px-3 py-2">
        <div className="flex items-center gap-1.5">
          <BarChart3 className="h-4 w-4 text-quantum-blue-light" />
          <QuantumText as="span" className="font-display text-sm font-semibold">
            {code}
          </QuantumText>
        </div>

        <div className="ml-2 flex items-center gap-1 rounded-md bg-deep-space/60 p-0.5">
          {KLINE_PERIOD_OPTIONS.map((p) => (
            <button
              key={p.value}
              type="button"
              onClick={() => setPeriod(p.value)}
              className={cn(
                'h-7 rounded-sm px-2 font-mono text-xs transition-all',
                period === p.value
                  ? 'bg-quantum-blue/30 text-quantum-blue-light shadow-glow-blue'
                  : 'text-text-secondary hover:bg-white/5 hover:text-text-primary',
              )}
            >
              {p.label}
            </button>
          ))}
        </div>

        <Select value={chartType} onValueChange={(v) => setChartType(v as ChartTypeVariant)}>
          <SelectTrigger className="h-7 w-[100px] text-xs">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {CHART_TYPE_OPTIONS.map((o) => (
              <SelectItem key={o.value} value={o.value}>
                {o.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>

        <Select value={adjust} onValueChange={(v) => setAdjust(v as AdjustOption['value'])}>
          <SelectTrigger className="h-7 w-[100px] text-xs">
            <SelectValue />
            <ChevronDown className="h-3 w-3 opacity-50" />
          </SelectTrigger>
          <SelectContent>
            {ADJUST_OPTIONS.map((o) => (
              <SelectItem key={o.value} value={o.value}>
                {o.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>

        <Select value={String(count)} onValueChange={(v) => setCount(Number(v))}>
          <SelectTrigger className="h-7 w-[80px] text-xs">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {[60, 120, 240, 500, 1000].map((n) => (
              <SelectItem key={n} value={String(n)}>
                {n}条
              </SelectItem>
            ))}
          </SelectContent>
        </Select>

        <div className="ml-auto flex items-center gap-2">
          <Button
            variant="ghost"
            size="icon"
            className="h-6 w-6"
            onClick={() => setQuoteRefreshAt(Date.now())}
            aria-label="刷新行情"
            title="刷新行情"
          >
            <RefreshCcw className="h-3.5 w-3.5" />
          </Button>
          <Badge variant="outline" className="font-mono text-[10px]">
            {summary.data?.kline_type ?? period}
          </Badge>
        </div>
      </header>

      {/* Quote snapshot bar */}
      <div className="flex shrink-0 flex-wrap items-center gap-4 border-b border-border bg-deep-space/40 px-3 py-1.5 font-mono text-xs">
        <span className="text-text-secondary">最新</span>
        <span
          className={cn('text-base font-semibold tabular-nums', liveQuote.changePct >= 0 ? 'color-up' : 'color-down')}
        >
          {formatNumber(liveQuote.last, 2)}
        </span>
        <span className={cn('tabular-nums', liveQuote.changePct >= 0 ? 'color-up' : 'color-down')}>
          {liveQuote.change >= 0 ? '+' : ''}
          {formatNumber(liveQuote.change, 2)}
        </span>
        <span className={cn('tabular-nums', liveQuote.changePct >= 0 ? 'color-up' : 'color-down')}>
          {liveQuote.changePct >= 0 ? '+' : ''}
          {formatNumber(liveQuote.changePct, 2)}%
        </span>

        <span className="ml-3 text-text-secondary">区间</span>
        {summary.data ? (
          <span className="tabular-nums text-text-primary">
            {summary.data.start ?? '-'} → {summary.data.end ?? '-'}
          </span>
        ) : (
          <span className="text-text-secondary">--</span>
        )}

        {summary.data?.total_return != null && (
          <>
            <span className="ml-3 text-text-secondary">累计收益</span>
            <span className={cn('tabular-nums', summary.data.total_return >= 0 ? 'color-up' : 'color-down')}>
              {formatPercent(summary.data.total_return, 2)}
            </span>
          </>
        )}
      </div>

      {/* Chart */}
      <div className="relative flex-1 overflow-hidden">
        <KLineChartContainer
          code={code}
          period={period}
          chartType={chartType}
          adjust={adjust}
          count={count}
          height={undefined}
        />
      </div>
    </section>
  );
}

export default ChartPanel;
