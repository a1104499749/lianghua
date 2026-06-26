/**
 * LeftSidebar — V5 左侧栏（220px 宽，第 1 列）
 *
 * 垂直四段式布局：
 *   ┌─────────────────┐
 *   │ 1. Logo + 操作  │  ← 顶部品牌区
 *   ├─────────────────┤
 *   │ 2. 大盘指数     │  ← 指数卡片
 *   ├─────────────────┤
 *   │ 3. 市场/个股    │  ← 股票列表
 *   │    列表         │
 *   ├─────────────────┤
 *   │ 4. 市场资讯     │  ← 新闻滚动
 *   └─────────────────┘
 *
 * V5 变更：
 *   - 固定宽度 220px（V5 grid 布局）
 *   - 垂直四段式结构
 *   - 大盘指数区新增
 *   - 市场资讯区新增
 */

import { useGlobalStore } from '@shared/store/useGlobalStore';
import { cn } from '@shared/utils/cn';
import {
  BarChart3,
  Newspaper,
  Settings,
  Star,
  Briefcase,
  ChevronDown,
} from 'lucide-react';
import type React from 'react';
import { useState } from 'react';
import { WatchlistPanel } from '@domains/market-data/components/WatchlistPanel';
import { HoldingsPanel } from '@domains/portfolio/components/HoldingsPanel';

export interface LeftSidebarProps {
  className?: string;
}

export const LeftSidebar: React.FC<LeftSidebarProps> = ({ className }) => {
  const activeTab = useGlobalStore((s) => s.watchlistActiveTab);
  const setActiveTab = useGlobalStore((s) => s.setWatchlistActiveTab);
  const [newsExpanded, setNewsExpanded] = useState(true);

  return (
    <aside
      className={cn(
        'flex h-full w-left-sidebar flex-col overflow-hidden border-r border-border bg-surface',
        className,
      )}
    >
      {/* ===== Section 1: 品牌头部（Logo + 标题 + 操作） ===== */}
      <div className="shrink-0 border-b border-border p-2">
        <BrandHeader />
      </div>

      {/* ===== Section 2: 大盘指数卡片 ===== */}
      <div className="shrink-0 border-b border-border p-2">
        <MarketIndexCards />
      </div>

      {/* ===== Section 3: 市场/个股列表（Tab 切换） ===== */}
      <div className="flex min-h-0 flex-1 flex-col overflow-hidden">
        {/* Tab 切换：市场 / 个股 */}
        <div className="flex shrink-0 items-center justify-between border-b border-border px-2 py-1.5">
          <div className="flex items-center gap-1">
            <TabButton
              active={activeTab === 'watchlist'}
              onClick={() => setActiveTab('watchlist')}
              icon={<Star className="h-3 w-3" />}
              label="自选"
            />
            <TabButton
              active={activeTab === 'holdings'}
              onClick={() => setActiveTab('holdings')}
              icon={<Briefcase className="h-3 w-3" />}
              label="持仓"
            />
          </div>
          {/* 设置按钮 */}
          <button
            type="button"
            className="rounded p-1 text-text-secondary hover:bg-surface-3 hover:text-accent transition-colors"
            aria-label="组合设置"
            title="组合设置"
          >
            <Settings className="h-3 w-3" />
          </button>
        </div>

        {/* Tab 内容 */}
        <div className="min-h-0 flex-1 overflow-hidden">
          {activeTab === 'watchlist' ? (
            <WatchlistPanel className="h-full border-0 bg-transparent" />
          ) : (
            <HoldingsPanel className="h-full border-0 bg-transparent" />
          )}
        </div>
      </div>

      {/* ===== Section 4: 市场资讯（可折叠） ===== */}
      <div
        className={cn(
          'flex flex-col border-t border-border',
          newsExpanded ? 'max-h-[35%]' : 'max-h-[28px]',
        )}
      >
        <NewsSectionHeader expanded={newsExpanded} onToggle={() => setNewsExpanded(!newsExpanded)} />
        {newsExpanded && <NewsList />}
      </div>
    </aside>
  );
};

/* ============================================================
   子组件：品牌头部（Section 1）
   ============================================================ */
const BrandHeader: React.FC = () => (
  <div className="flex items-center justify-between gap-2">
    {/* 左：Logo + 标题 */}
    <div className="flex items-center gap-2">
      {/* Logo 图标 */}
      <div className="flex h-7 w-7 items-center justify-center rounded-md bg-gradient-to-br from-accent to-accent-light text-white shadow-sm">
        <span className="text-sm font-bold" style={{ fontFamily: 'Orbitron, monospace' }}>λ</span>
      </div>
      {/* 标题 */}
      <div className="flex items-baseline gap-1">
        <span
          className="text-xs font-semibold tracking-wider text-text-primary"
          style={{ fontFamily: 'Orbitron, monospace' }}
        >
          梁华
        </span>
        <span className="rounded bg-surface-2 px-1 py-0.5 font-mono text-[9px] text-text-tertiary">
          量化
        </span>
      </div>
    </div>

    {/* 右：操作按钮组 */}
    <div className="flex items-center gap-1">
      <MiniActionButton icon={<Star className="h-3 w-3" />} label="自选" />
      <MiniActionButton icon={<Briefcase className="h-3 w-3" />} label="持仓" />
      <MiniActionButton icon={<Settings className="h-3 w-3" />} label="" />
    </div>
  </div>
);

/** 小型操作按钮 */
interface MiniActionProps {
  icon: React.ReactNode;
  label?: string;
}
const MiniActionButton: React.FC<MiniActionProps> = ({ icon, label }) => (
  <button
    type="button"
    className="flex h-6 items-center gap-0.5 rounded border border-transparent px-1.5 text-[10px] text-text-tertiary transition-all hover:border-border hover:bg-surface-2 hover:text-text-primary"
  >
    {icon}
    {label && <span>{label}</span>}
  </button>
);

/* ============================================================
   子组件：大盘指数卡片（Section 2）
   ============================================================ */
const MarketIndexCards: React.FC = () => {
  // TODO: 接入真实API GET /market-data/futu/index 或 WebSocket 实时推送
  // 当前使用静态数据展示布局
  const indices = [
    { name: '上证指数', code: 'SH.000001', price: '4125.76', change: '+14.99', pct: '+0.36%', up: true },
    { name: '创业板指', code: 'SZ.399006', price: '4336.74', change: '+85.32', pct: '+2.01%', up: true },
    { name: '科创50', code: 'SH.000688', price: '2072.50', change: '+83.07', pct: '+4.18%', up: true },
    { name: '沪深300', code: 'SH.000300', price: '3892.45', change: '', pct: '+0.82%', up: true },
  ];

  return (
    <div className="space-y-1.5">
      {/* 标题行 */}
      <div className="flex items-center gap-1.5">
        <BarChart3 className="h-3.5 w-3.5 text-accent" />
        <span className="text-[11px] font-semibold text-text-primary">大盘指数</span>
      </div>

      {/* 指数网格（2列） */}
      <div className="grid grid-cols-2 gap-1.5">
        {indices.map((idx) => (
          <div
            key={idx.code}
            className="rounded-sm border border-border bg-surface-1 px-2 py-1.5 transition-colors hover:border-accent/30"
          >
            <div className="flex items-center justify-between">
              <span className="text-[10px] text-text-secondary">{idx.name}</span>
              {idx.up !== undefined && (
                <span className={cn('text-[9px] font-medium', idx.up ? 'color-up' : 'color-down')}>
                  {idx.pct}
                </span>
              )}
            </div>
            <div className={cn('mt-0.5 font-mono text-sm font-bold tabular-nums', idx.up ? 'text-text-primary' : '')}>
              {idx.price}
            </div>
          </div>
        ))}
      </div>

      {/* 统计行 */}
      <div className="flex items-center gap-2 rounded-sm bg-surface-1 px-2 py-1 text-[9px] text-text-tertiary">
        <span>上涨</span>
        <span className="font-mono font-semibold text-text-secondary tabular-nums">3,256</span>
        <span>下跌</span>
        <span className="font-mono font-semibold text-text-secondary tabular-nums">1,623</span>
        <span>平盘</span>
        <span className="font-mono font-semibold text-text-secondary tabular-nums">387</span>
        <span className="ml-auto">成交额</span>
        <span className="font-mono font-semibold text-accent tabular-nums">9,856亿</span>
      </div>
    </div>
  );
};

/* ============================================================
   子组件：市场资讯头部（Section 4 Header）
   ============================================================ */
interface NewsHeaderProps {
  expanded: boolean;
  onToggle: () => void;
}
const NewsSectionHeader: React.FC<NewsHeaderProps> = ({ expanded, onToggle }) => (
  <button
    type="button"
    onClick={onToggle}
    className="flex w-full shrink-0 items-center gap-1.5 px-2 py-1.5 text-left transition-colors hover:bg-surface-2"
  >
    <Newspaper className="h-3 w-3 shrink-0 text-text-tertiary" />
    <span className="text-[10px] font-semibold uppercase tracking-wide text-text-secondary">
      市场资讯
    </span>
    <ChevronDown
      className={cn(
        'ml-auto h-3 w-3 shrink-0 text-text-tertiary transition-transform duration-200',
        expanded && 'rotate-180',
      )}
    />
  </button>
);

/* ============================================================
   子组件：市场资讯列表（Section 4 Body）
   ============================================================ */
const NewsList: React.FC = () => {
  // TODO: 接入真实新闻数据源（可选实现）
  // 当前使用模拟数据展示布局
  const newsItems = [
    { time: '09:32', title: '央行宣布降准50个基点，海外奢于刺激政策得面', tag: '市场' },
    { time: '09:28', title: 'A股三大指数集体高开，券金刻板股强势上涨', tag: null },
    { time: '09:15', title: '新能源车上半锂资源强劲，野生动柳涨跌3.2%', tag: null },
    { time: '09:02', title: '国常会获批地企业积极政策效用旧设备', tag: null },
    { time: '08:48', title: '隔夜美股收跌，道琼斯跌120点，纳斯达克跌0.8%', tag: null },
    { time: '08:38', title: '富时中国A50期指夜盘微涨0.15%，外围情绪偏暖', tag: null },
    { time: '08:15', title: '人民币中间价报70892，较上日上调126点', tag: null },
  ];

  return (
    <div className="min-h-0 flex-1 overflow-y-auto px-1 pb-1">
      <ul className="flex flex-col divide-y divide-border/40">
        {newsItems.map((item, i) => (
          <li
            key={i}
            className="flex gap-2 px-1 py-1.5 transition-colors hover:bg-accent/5 cursor-pointer"
          >
            <span className="shrink-0 pt-px font-mono text-[10px] text-accent tabular-nums">
              {item.time}
            </span>
            <span className="flex-1 text-[11px] leading-tight text-text-secondary line-clamp-2">
              {item.title}
            </span>
            {item.tag && (
              <span className="shrink-0 rounded px-1 py-px text-[9px] font-medium bg-accent/15 text-accent border border-accent/25">
                {item.tag}
              </span>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
};

/* ============================================================
   复用组件：Tab 按钮
   ============================================================ */
interface TabButtonProps {
  active: boolean;
  onClick: () => void;
  icon: React.ReactNode;
  label: string;
}

const TabButton: React.FC<TabButtonProps> = ({ active, onClick, icon, label }) => (
  <button
    type="button"
    onClick={onClick}
    className={cn(
      'flex items-center gap-1 rounded-sm px-2 py-1 text-xs font-medium transition-all',
      active
        ? 'bg-accent/15 text-accent border border-accent/25'
        : 'text-text-secondary hover:bg-surface-3 hover:text-text-primary border border-transparent',
    )}
  >
    {icon}
    <span>{label}</span>
  </button>
);

export default LeftSidebar;
