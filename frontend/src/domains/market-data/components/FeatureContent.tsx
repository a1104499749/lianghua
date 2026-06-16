/**
 * FeatureContent — market-data 领域 FeatureContent
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §9.1
 *
 * 内容：详细行情数据面板
 *   - 实时行情表（开盘/最高/最低/昨收/成交量/成交额/换手率/市盈率/市值）
 *   - 盘口数据 TOP5（买卖五档）
 *   - 技术面信号（MA/MACD/RSI/KDJ/布林带）
 *   - 资金面（主力净流入/北向资金/融资余额）
 *   - 板块/同行（所属板块/板块涨幅/排名/同行股票）
 */

import type { FeatureContentProps } from '@shared/config/featureContentRegistry';
import { cn } from '@shared/utils/cn';
import { useMemo } from 'react';

/**
 * 模拟行情数据（待后端 quote.detail 接入后替换为 React Query）
 */
interface QuoteDetail {
  open: number;
  high: number;
  low: number;
  preClose: number;
  volume: number;
  amount: number;
  turnoverRate: number;
  peRatio: number;
  marketCap: number;
  floatMarketCap: number;
}

interface OrderBookItem {
  price: number;
  volume: number;
}

function mockQuoteDetail(symbol: string): QuoteDetail {
  let h = 0;
  for (let i = 0; i < symbol.length; i++) h = (h * 31 + symbol.charCodeAt(i)) >>> 0;
  const base = (h % 1000) / 10 + 5;
  return {
    open: base * 0.99,
    high: base * 1.03,
    low: base * 0.97,
    preClose: base,
    volume: (h % 100000) + 10000,
    amount: ((h % 100000) + 10000) * base,
    turnoverRate: ((h % 100) / 100) * 5,
    peRatio: (h % 500) / 10 + 5,
    marketCap: (h % 10000) * 100000000,
    floatMarketCap: (h % 8000) * 100000000,
  };
}

function mockOrderBook(symbol: string): { asks: OrderBookItem[]; bids: OrderBookItem[] } {
  let h = 0;
  for (let i = 0; i < symbol.length; i++) h = (h * 31 + symbol.charCodeAt(i)) >>> 0;
  const base = (h % 1000) / 10 + 5;
  const asks: OrderBookItem[] = [];
  const bids: OrderBookItem[] = [];
  for (let i = 0; i < 5; i++) {
    asks.push({ price: base + 0.05 * (i + 1), volume: (h % 1000) * (i + 1) });
    bids.push({ price: base - 0.05 * (i + 1), volume: (h % 800) * (i + 1) });
  }
  return { asks, bids };
}

const TECH_SIGNALS = [
  { name: 'MA5↑ MA10↑ MA20↑', desc: '多头排列', bullish: true },
  { name: 'MACD 金叉区域', desc: '看多', bullish: true },
  { name: 'RSI 58', desc: '中性偏强', bullish: true },
  { name: 'KDJ J值上穿K', desc: '金叉', bullish: true },
  { name: '布林带 中轨附近运行', desc: '中性', bullish: null },
];

const CAPITAL_FLOW = [
  { label: '主力净流入', value: '+2.3亿', bullish: true },
  { label: '北向资金', value: '持续增持 (+0.5%)', bullish: true },
  { label: '融资余额', value: '52.3亿 (↑1.2%)', bullish: true },
];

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
  const quote = useMemo(() => mockQuoteDetail(symbol), [symbol]);
  const orderBook = useMemo(() => mockOrderBook(symbol), [symbol]);

  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="grid grid-cols-1 gap-2 md:grid-cols-2 lg:grid-cols-3">
        {/* 实时行情表 */}
        <section className="rounded-md border border-border bg-deep-space/40 p-2">
          <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">实时行情</h3>
          <dl className="grid grid-cols-2 gap-x-2 gap-y-1 font-mono text-[10px]">
            <DataRow label="开盘" value={quote.open.toFixed(2)} />
            <DataRow label="最高" value={quote.high.toFixed(2)} bullish />
            <DataRow label="最低" value={quote.low.toFixed(2)} bearish />
            <DataRow label="昨收" value={quote.preClose.toFixed(2)} />
            <DataRow label="成交量" value={`${(quote.volume / 10000).toFixed(1)}万`} />
            <DataRow label="成交额" value={`${(quote.amount / 100000000).toFixed(1)}亿`} />
            <DataRow label="换手率" value={`${quote.turnoverRate.toFixed(2)}%`} />
            <DataRow label="市盈率" value={quote.peRatio.toFixed(1)} />
            <DataRow label="市值" value={`${(quote.marketCap / 100000000).toFixed(0)}亿`} />
            <DataRow label="流通值" value={`${(quote.floatMarketCap / 100000000).toFixed(0)}亿`} />
          </dl>
        </section>

        {/* 盘口数据 TOP5 */}
        <section className="rounded-md border border-border bg-deep-space/40 p-2">
          <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">盘口 TOP5</h3>
          <div className="flex flex-col gap-0.5 font-mono text-[10px]">
            {orderBook.asks
              .slice()
              .reverse()
              .map((item, i) => (
                <OrderBookRow key={`ask-${i}`} label={`卖${5 - i}`} price={item.price} volume={item.volume} bearish />
              ))}
            <div className="my-0.5 border-t border-border" />
            {orderBook.bids.map((item, i) => (
              <OrderBookRow key={`bid-${i}`} label={`买${i + 1}`} price={item.price} volume={item.volume} bullish />
            ))}
          </div>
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
