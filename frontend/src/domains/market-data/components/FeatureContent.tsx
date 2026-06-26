/**
 * FeatureContent — market-data 领域 FeatureContent
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §9.1
 *
 * 内容：详细行情数据面板
 *   - 实时行情表（开盘/最高/最低/昨收/成交量/成交额/涨跌幅/涨跌额/更新时间）→ snapshot API
 *
 * v3.9（arch-audit #8）：移除技术面信号/资金面/板块同行三个 Mock 数据 section。
 *   原数据为硬编码 Mock，对应后端 API（indicator.signals / capital.flow / sector.info）尚未实现。
 *   按"不写兼容层"规范移除，待后端 API 就绪后再补回。
 *
 * 注意：盘口五档+分时成交已独立为 OrderBookPanel（V5 布局左侧固定200px面板）
 */

import type { FeatureContentProps } from '@shared/config/featureContentRegistry';
import { useGetSnapshotFallbackApiV1MarketDataSnapshotFallbackGet } from '@infrastructure/api/generated/lianghuaQuantAPI';
import { Skeleton } from '@shared/components/ui/Skeleton';
import { cn } from '@shared/utils/cn';

/** 快照行数据（从 snapshot API 返回） */
interface SnapshotRow {
  code?: string;
  name?: string;
  last_price?: number;
  open?: number;
  high?: number;
  low?: number;
  prev_close?: number;
  volume?: number;
  turnover?: number;
  change_rate?: number;
  change_value?: number;
  update_time?: string;
}

export const FeatureContent: React.FC<FeatureContentProps> = ({ symbol }) => {
  // 实时行情快照（futu 不可用时回退到 K 线缓存最新收盘价）
  const snapshotQuery = useGetSnapshotFallbackApiV1MarketDataSnapshotFallbackGet(
    { codes: symbol },
    { query: { refetchInterval: 5000, retry: 1 } },
  );

  const snapshotRows = (snapshotQuery.data as { rows?: SnapshotRow[] } | undefined)?.rows ?? [];
  const quote: SnapshotRow = snapshotRows[0] ?? {};
  const isLoading = snapshotQuery.isLoading;

  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="grid grid-cols-1 gap-2 md:grid-cols-2 lg:grid-cols-3">
        {/* 实时行情表 */}
        <section className="rounded-md border border-border bg-surface-1/60 p-2">
          <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">实时行情</h3>
          {isLoading ? (
            <div className="flex flex-col gap-1">
              <Skeleton className="h-3 w-full" />
              <Skeleton className="h-3 w-full" />
              <Skeleton className="h-3 w-full" />
            </div>
          ) : (
            <dl className="grid grid-cols-2 gap-x-2 gap-y-1 font-mono text-[10px]">
              <DataRow label="最新" value={fmt(quote.last_price)} bullish={((quote.change_rate ?? 0) >= 0)} />
              <DataRow label="开盘" value={fmt(quote.open)} />
              <DataRow label="最高" value={fmt(quote.high)} bullish />
              <DataRow label="最低" value={fmt(quote.low)} bearish />
              <DataRow label="昨收" value={fmt(quote.prev_close)} />
              <DataRow label="成交量" value={fmtVol(quote.volume)} />
              <DataRow label="成交额" value={fmtAmt(quote.turnover)} />
              <DataRow label="涨跌幅" value={fmtPct(quote.change_rate)} bullish={((quote.change_rate ?? 0) >= 0)} />
              <DataRow label="涨跌额" value={fmt(quote.change_value)} />
              <DataRow label="更新" value={quote.update_time ?? '--'} />
            </dl>
          )}
        </section>
      </div>
    </div>
  );
};

/** 格式化价格 */
function fmt(v?: number): string {
  return v != null && !Number.isNaN(v) ? v.toFixed(2) : '--';
}
/** 格式化成交量（手） */
function fmtVol(v?: number): string {
  if (v == null || Number.isNaN(v)) return '--';
  return v >= 10000 ? `${(v / 10000).toFixed(1)}万` : `${v}`;
}
/** 格式化成交额（元 → 亿） */
function fmtAmt(v?: number): string {
  if (v == null || Number.isNaN(v)) return '--';
  return v >= 1e8 ? `${(v / 1e8).toFixed(1)}亿` : v >= 1e4 ? `${(v / 1e4).toFixed(1)}万` : `${v}`;
}
/** 格式化百分比 */
function fmtPct(v?: number): string {
  if (v == null || Number.isNaN(v)) return '--';
  return `${v >= 0 ? '+' : ''}${v.toFixed(2)}%`;
}

interface DataRowProps {
  label: string;
  value: string;
  bullish?: boolean;
  bearish?: boolean;
}

const DataRow: React.FC<DataRowProps> = ({ label, value, bullish, bearish }) => (
  <div className="flex items-center justify-between">
    <dt className="text-text-secondary">{label}</dt>
    <dd
      className={cn(
        'tabular-nums',
        bullish && 'color-up',
        bearish && 'color-down',
        bullish === undefined && bearish === undefined && 'text-text-primary',
      )}
    >
      {value}
    </dd>
  </div>
);

export default FeatureContent;
