/**
 * FeatureContent — market-data 领域 FeatureContent
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §9.1
 *
 * 内容：详细行情数据面板
 *   - 实时行情表（开盘/最高/最低/昨收/成交量/成交额/换手率/市盈率/市值）→ orval snapshot-fallback
 *   - 盘口数据 TOP5（买卖五档）→ orval realtime orderbook
 *   - 技术面信号（MA/MACD/RSI/KDJ/布林带）→ Mock（待 indicator.signals API）
 *   - 资金面（主力净流入/北向资金/融资余额）→ Mock（待 capital.flow API）
 *   - 板块/同行（所属板块/板块涨幅/排名/同行股票）→ Mock（待 sector.info API）
 */

import type { FeatureContentProps } from '@shared/config/featureContentRegistry';
import { useGetSnapshotFallbackApiV1MarketDataSnapshotFallbackGet } from '@infrastructure/api/generated/lianghuaQuantAPI';
import { useRealtimeOrderbookApiV1MarketDataRealtimeOrderbookCodeGet } from '@infrastructure/api/generated/lianghuaQuantAPI';
import { Skeleton } from '@shared/components/ui/Skeleton';
import { cn } from '@shared/utils/cn';

/** 快照行数据（从 snapshot-fallback API 返回） */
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

/** 盘口数据（从 realtime orderbook API 返回） */
interface OrderBookData {
  code?: string;
  bid?: { price: number; volume: number }[];
  ask?: { price: number; volume: number }[];
}

/**
 * 技术面信号（Mock，待后端 indicator.signals 接入后替换）
 */
const TECH_SIGNALS = [
  { name: 'MA5↑ MA10↑ MA20↑', desc: '多头排列', bullish: true },
  { name: 'MACD 金叉区域', desc: '看多', bullish: true },
  { name: 'RSI 58', desc: '中性偏强', bullish: true },
  { name: 'KDJ J值上穿K', desc: '金叉', bullish: true },
  { name: '布林带 中轨附近运行', desc: '中性', bullish: null as boolean | null },
];

/**
 * 资金面（Mock，待后端 capital.flow 接入后替换）
 */
const CAPITAL_FLOW = [
  { label: '主力净流入', value: '+2.3亿', bullish: true },
  { label: '北向资金', value: '持续增持 (+0.5%)', bullish: true },
  { label: '融资余额', value: '52.3亿 (↑1.2%)', bullish: true },
];

/**
 * 板块/同行（Mock，待后端 sector.info 接入后替换）
 */
const SECTOR_INFO = {
  name: '新能源汽车',
  change: 1.23,
  rank: '5/128',
  peers: [
    { name: '宁德时代', change: 1.5 },
    { name: '长城汽车', change: -0.8 },
    { name: '广汽集团', change: 0.3 },
  ],
};

export const FeatureContent: React.FC<FeatureContentProps> = ({ symbol }) => {
  // 实时行情快照（futu 不可用时回退到 K 线缓存最新收盘价）
  const snapshotQuery = useGetSnapshotFallbackApiV1MarketDataSnapshotFallbackGet(
    { codes: symbol },
    { query: { refetchInterval: 5000, retry: 1 } },
  );
  // 五档盘口（需先订阅 ORDER_BOOK）
  const orderbookQuery = useRealtimeOrderbookApiV1MarketDataRealtimeOrderbookCodeGet(
    symbol,
    { query: { refetchInterval: 5000, retry: 1 } },
  );

  const snapshotRows = (snapshotQuery.data as { rows?: SnapshotRow[] } | undefined)?.rows ?? [];
  const quote: SnapshotRow = snapshotRows[0] ?? {};
  const orderbook = (orderbookQuery.data as OrderBookData | undefined) ?? {};
  const isLoading = snapshotQuery.isLoading;

  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="grid grid-cols-1 gap-2 md:grid-cols-2 lg:grid-cols-3">
        {/* 实时行情表 */}
        <section className="rounded-md border border-border bg-deep-space/40 p-2">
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

        {/* 盘口数据 TOP5 */}
        <section className="rounded-md border border-border bg-deep-space/40 p-2">
          <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">盘口 TOP5</h3>
          {orderbookQuery.isLoading ? (
            <div className="flex flex-col gap-1">
              <Skeleton className="h-3 w-full" />
              <Skeleton className="h-3 w-full" />
              <Skeleton className="h-3 w-full" />
            </div>
          ) : orderbook.ask?.length || orderbook.bid?.length ? (
            <div className="flex flex-col gap-0.5 font-mono text-[10px]">
              {(orderbook.ask ?? []).slice().reverse().map((item, i) => (
                <OrderBookRow key={`ask-${i}`} label={`卖${(orderbook.ask?.length ?? 0) - i}`} price={item.price} volume={item.volume} bearish />
              ))}
              <div className="my-0.5 border-t border-border" />
              {(orderbook.bid ?? []).map((item, i) => (
                <OrderBookRow key={`bid-${i}`} label={`买${i + 1}`} price={item.price} volume={item.volume} bullish />
              ))}
            </div>
          ) : (
            <p className="text-[10px] text-text-secondary">暂无盘口数据（需订阅 ORDER_BOOK）</p>
          )}
        </section>

        {/* 技术面信号 */}
        <section className="rounded-md border border-border bg-deep-space/40 p-2">
          <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">技术面信号</h3>
          <ul className="flex flex-col gap-0.5 text-[10px]">
            {TECH_SIGNALS.map((signal, i) => (
              <li key={i} className="flex items-center gap-1.5">
                <span
                  className={cn(
                    'h-1.5 w-1.5 rounded-full',
                    signal.bullish === true && 'bg-quantum-growth',
                    signal.bullish === false && 'bg-quantum-loss',
                    signal.bullish === null && 'bg-text-secondary',
                  )}
                />
                <span className="text-text-primary">{signal.name}</span>
                <span className="text-text-secondary">({signal.desc})</span>
              </li>
            ))}
          </ul>
        </section>
      </div>

      <div className="grid grid-cols-1 gap-2 md:grid-cols-2">
        {/* 资金面 */}
        <section className="rounded-md border border-border bg-deep-space/40 p-2">
          <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">资金面</h3>
          <dl className="grid grid-cols-1 gap-y-1 font-mono text-[10px]">
            {CAPITAL_FLOW.map((item) => (
              <div key={item.label} className="flex items-center justify-between">
                <dt className="text-text-secondary">{item.label}</dt>
                <dd className={cn(item.bullish ? 'color-up' : 'color-down')}>{item.value}</dd>
              </div>
            ))}
          </dl>
        </section>

        {/* 板块/同行 */}
        <section className="rounded-md border border-border bg-deep-space/40 p-2">
          <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">板块/同行</h3>
          <dl className="flex flex-col gap-1 font-mono text-[10px]">
            <DataRow label="所属" value={SECTOR_INFO.name} />
            <DataRow
              label="板块涨幅"
              value={`${SECTOR_INFO.change >= 0 ? '+' : ''}${SECTOR_INFO.change.toFixed(2)}%`}
              bullish={SECTOR_INFO.change >= 0}
            />
            <DataRow label="排名" value={SECTOR_INFO.rank} />
            <div className="mt-1 border-t border-border pt-1">
              <dt className="mb-0.5 text-text-secondary">同行：</dt>
              {SECTOR_INFO.peers.map((peer) => (
                <dd key={peer.name} className="flex items-center justify-between">
                  <span className="text-text-primary">{peer.name}</span>
                  <span className={cn(peer.change >= 0 ? 'color-up' : 'color-down')}>
                    {peer.change >= 0 ? '+' : ''}
                    {peer.change.toFixed(1)}%
                  </span>
                </dd>
              ))}
            </div>
          </dl>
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

interface OrderBookRowProps {
  label: string;
  price: number;
  volume: number;
  bullish?: boolean;
  bearish?: boolean;
}

const OrderBookRow: React.FC<OrderBookRowProps> = ({ label, price, volume, bullish, bearish }) => (
  <div className="flex items-center justify-between">
    <span className="text-text-secondary">{label}</span>
    <span className={cn('tabular-nums', bullish && 'color-up', bearish && 'color-down')}>{price.toFixed(2)}</span>
    <span className="tabular-nums text-text-secondary">
      {volume >= 1000 ? `${(volume / 1000).toFixed(1)}k` : volume}手
    </span>
  </div>
);

export default FeatureContent;
