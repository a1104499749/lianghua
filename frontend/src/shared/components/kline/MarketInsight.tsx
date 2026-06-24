/**
 * MarketInsight — 市场消息面（CenterPanel 顶部）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §5.1
 *
 * 内容：
 *   - 标题行 + 偏好/自选按钮
 *   - 市场摘要（大盘指数 + 涨跌 + 北向资金）
 *   - 滚动快讯（最新 3-5 条）
 *
 * 自适应尺寸：h:auto, max:200px, overflow-y:auto
 */

import { useGetSnapshotFallbackApiV1MarketDataSnapshotFallbackGet } from '@infrastructure/api/generated/lianghuaQuantAPI';
import { useGlobalStore } from '@shared/store/useGlobalStore';
import { cn } from '@shared/utils/cn';
import { Bell, ChevronDown, ChevronUp, Plus, TrendingDown, TrendingUp } from 'lucide-react';
import type React from 'react';
import { useState } from 'react';

/** 指数代码 → 显示名映射 */
const INDEX_CODES: { code: string; name: string }[] = [
  { code: 'SH.000001', name: '上证指数' },
  { code: 'SZ.399001', name: '深证成指' },
  { code: 'SZ.399006', name: '创业板指' },
];
const INDEX_CODE_STR = INDEX_CODES.map((i) => i.code).join(',');

/** 快照行数据 */
interface SnapshotRow {
  code?: string;
  name?: string;
  last_price?: number;
  change_rate?: number;
}

/**
 * 快讯数据（Mock，待后端 news.feed 接入后替换）
 */
const NEWS_TICKER = [
  { time: '14:32', text: '央行：保持流动性合理充裕，加大金融对实体经济支持力度' },
  { time: '14:28', text: '半导体板块异动拉升，北方华创涨超 5%' },
  { time: '14:25', text: '宁德时代发布全新固态电池技术，能量密度提升 40%' },
];

export interface MarketInsightProps {
  className?: string;
}

export const MarketInsight: React.FC<MarketInsightProps> = ({ className }) => {
  const expanded = useGlobalStore((s) => s.marketInsightExpanded);
  const toggle = useGlobalStore((s) => s.toggleMarketInsight);
  const [showPreferences, setShowPreferences] = useState(false);

  // 实时指数快照（futu 不可用时回退到 K 线缓存）
  const snapshotQuery = useGetSnapshotFallbackApiV1MarketDataSnapshotFallbackGet(
    { codes: INDEX_CODE_STR },
    { query: { refetchInterval: 10000, retry: 1 } },
  );
  const rows = (snapshotQuery.data as { rows?: SnapshotRow[] } | undefined)?.rows ?? [];
  // 按 INDEX_CODES 顺序对齐快照数据
  const marketSummary = INDEX_CODES.map((idx) => {
    const row = rows.find((r) => r.code === idx.code);
    return {
      name: idx.name,
      value: row?.last_price ?? 0,
      change: row?.change_rate ?? 0,
    };
  });

  return (
    <div
      className={cn(
        'flex h-auto w-full flex-col overflow-hidden rounded-md border border-border bg-deep-space-2/40',
        expanded && 'max-h-[200px]',
        className,
      )}
    >
      {/* 标题行 */}
      <div className="flex shrink-0 items-center justify-between gap-2 border-b border-border px-3 py-2">
        <div className="flex items-center gap-2">
          <Bell className="h-3.5 w-3.5 text-quantum-blue-light" />
          <span className="font-display text-sm font-semibold">Market Insight</span>
          <span className="hidden text-[10px] text-text-secondary md:inline">快速理解市场在发生什么</span>
        </div>
        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={() => setShowPreferences(!showPreferences)}
            className="flex h-auto items-center gap-1 rounded px-2 py-1 text-[10px] text-text-secondary transition-colors hover:bg-white/5 hover:text-text-primary"
          >
            偏好
          </button>
          <button
            type="button"
            className="flex h-auto items-center gap-1 rounded px-2 py-1 text-[10px] text-text-secondary transition-colors hover:bg-white/5 hover:text-text-primary"
          >
            <Plus className="h-3 w-3" />
            自选
          </button>
          <button
            type="button"
            onClick={toggle}
            className="flex h-auto items-center rounded p-1 text-text-secondary transition-colors hover:bg-white/5 hover:text-text-primary"
            aria-label={expanded ? '折叠' : '展开'}
          >
            {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          </button>
        </div>
      </div>

      {expanded && (
        <>
          {/* 市场摘要 */}
          <div className="flex shrink-0 flex-wrap items-center gap-3 border-b border-border px-3 py-1.5 font-mono text-xs">
            {marketSummary.map((item) => {
              const isUp = item.change >= 0;
              return (
                <div key={item.name} className="flex items-center gap-1.5">
                  <span className="text-text-secondary">{item.name}</span>
                  <span className="tabular-nums text-text-primary">
                    {item.value > 0 ? item.value.toFixed(2) : '--'}
                  </span>
                  <span className={cn('flex items-center gap-0.5 tabular-nums', isUp ? 'color-up' : 'color-down')}>
                    {isUp ? <TrendingUp className="h-3 w-3" /> : <TrendingDown className="h-3 w-3" />}
                    {item.value > 0 ? `${isUp ? '+' : ''}${item.change.toFixed(2)}%` : ''}
                  </span>
                </div>
              );
            })}
          </div>

          {/* 滚动快讯 */}
          <div className="flex-1 overflow-y-auto scrollbar-thin">
            <ul className="divide-y divide-border/40">
              {NEWS_TICKER.map((news, i) => (
                <li key={i} className="flex items-start gap-2 px-3 py-1.5 text-xs">
                  <span className="shrink-0 font-mono text-[10px] text-text-secondary">{news.time}</span>
                  <span className="text-text-primary">{news.text}</span>
                </li>
              ))}
            </ul>
          </div>
        </>
      )}
    </div>
  );
};

export default MarketInsight;
