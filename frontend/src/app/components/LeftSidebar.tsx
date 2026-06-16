/**
 * LeftSidebar — 左侧栏（三段式，V3 SmartWorkspace）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §4
 *
 * 三段式布局（自适应高度）：
 *   - Section 1: 股票列表（Tab 切换：自选股 / 持仓）+ 组合设置按钮
 *   - Section 2: Quick Actions（快捷操作按钮）
 *   - Section 3: Function Modules（8 领域模块入口）
 *
 * 自适应尺寸：w:auto, min:200px, max:280px
 */

import { WatchlistPanel } from '@domains/market-data/components/WatchlistPanel';
import { HoldingsPanel } from '@domains/portfolio/components/HoldingsPanel';
import { PortfolioGroupDialog } from '@domains/portfolio/components/PortfolioGroupDialog';
import { DOMAIN_NAV } from '@shared/config/domainNav';
import { useGlobalStore } from '@shared/store/useGlobalStore';
import { cn } from '@shared/utils/cn';
import { Briefcase, FlaskConical, LineChart, RefreshCw, Settings, Star } from 'lucide-react';
import { useState } from 'react';
import type React from 'react';
import { useNavigate } from 'react-router-dom';

export interface LeftSidebarProps {
  className?: string;
}

export const LeftSidebar: React.FC<LeftSidebarProps> = ({ className }) => {
  const navigate = useNavigate();
  const currentDomain = useGlobalStore((s) => s.currentDomain);
  const collapsed = useGlobalStore((s) => s.leftSidebarCollapsed);
  const activeTab = useGlobalStore((s) => s.watchlistActiveTab);
  const setActiveTab = useGlobalStore((s) => s.setWatchlistActiveTab);

  const [groupDialogOpen, setGroupDialogOpen] = useState(false);

  if (collapsed) {
    return (
      <aside
        className={cn(
          'flex h-full w-12 flex-col items-center gap-2 overflow-hidden border-r border-border bg-deep-space-2/60 py-2',
          className,
        )}
      >
        <button
          type="button"
          onClick={() => useGlobalStore.getState().setLeftSidebarCollapsed(false)}
          className="rounded p-2 text-text-secondary hover:bg-white/5 hover:text-text-primary"
          aria-label="展开侧栏"
        >
          <LineChart className="h-4 w-4" />
        </button>
      </aside>
    );
  }

  // URL 作为 currentDomain 单一数据源：仅 navigate，AppLayout 通过 useLocation 同步
  const handleModuleClick = (domainId: string) => {
    navigate(`/${domainId}`);
  };

  return (
    <aside
      className={cn(
        'flex h-full w-auto min-w-[200px] max-w-[280px] flex-col gap-2 overflow-hidden border-r border-border bg-deep-space-2/60 p-2',
        className,
      )}
    >
      {/* Section 1: 股票列表（Tab 切换 + 组合设置） */}
      <section className="flex h-auto min-h-0 flex-1 flex-col overflow-hidden rounded-md border border-border bg-deep-space/40">
        {/* Tab Header */}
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
          <div className="flex items-center gap-0.5">
            <button
              type="button"
              onClick={() => setGroupDialogOpen(true)}
              className="rounded p-1 text-text-secondary hover:bg-white/5 hover:text-quantum-blue-light"
              aria-label="组合设置"
              title="组合设置"
            >
              <Settings className="h-3 w-3" />
            </button>
            <button
              type="button"
              onClick={() => useGlobalStore.getState().setLeftSidebarCollapsed(true)}
              className="rounded p-1 text-text-secondary hover:bg-white/5 hover:text-text-primary"
              aria-label="折叠侧栏"
            >
              <LineChart className="h-3 w-3" />
            </button>
          </div>
        </div>

        {/* Tab Content */}
        <div className="min-h-0 flex-1 overflow-hidden">
          {activeTab === 'watchlist' ? (
            <WatchlistPanel className="h-full border-0 bg-transparent" />
          ) : (
            <HoldingsPanel className="h-full border-0 bg-transparent" />
          )}
        </div>
      </section>

      {/* Section 2: Quick Actions */}
      <section className="flex h-auto shrink-0 flex-col gap-1.5 rounded-md border border-border bg-deep-space/40 p-2">
        <span className="font-display text-[10px] font-semibold text-text-secondary">快捷操作</span>
        <div className="grid grid-cols-2 gap-1.5">
          <QuickActionButton
            icon={<LineChart className="h-3.5 w-3.5" />}
            label="K线"
            onClick={() => handleModuleClick('market-data')}
          />
          <QuickActionButton
            icon={<FlaskConical className="h-3.5 w-3.5" />}
            label="因子"
            onClick={() => handleModuleClick('factor')}
          />
          <QuickActionButton
            icon={<Briefcase className="h-3.5 w-3.5" />}
            label="持仓"
            onClick={() => handleModuleClick('portfolio')}
          />
          <QuickActionButton
            icon={<RefreshCw className="h-3.5 w-3.5" />}
            label="刷新"
            onClick={() => window.location.reload()}
          />
        </div>
      </section>

      {/* Section 3: Function Modules */}
      <section className="flex h-auto shrink-0 flex-col gap-1 rounded-md border border-border bg-deep-space/40 p-2">
        <span className="font-display text-[10px] font-semibold text-text-secondary">功能模块</span>
        <ul className="flex flex-col gap-0.5">
          {DOMAIN_NAV.map((d) => {
            const active = currentDomain === d.id;
            const Icon = d.icon;
            return (
              <li key={d.id}>
                <button
                  type="button"
                  onClick={() => handleModuleClick(d.id)}
                  className={cn(
                    'flex h-auto w-full items-center gap-2 rounded px-2 py-1.5 text-xs transition-colors',
                    active
                      ? 'bg-quantum-blue/15 text-quantum-blue-light'
                      : 'text-text-secondary hover:bg-white/5 hover:text-text-primary',
                  )}
                >
                  <Icon className="h-3.5 w-3.5 shrink-0" />
                  <span className="truncate">{d.label}</span>
                  {active && <span className="ml-auto h-1.5 w-1.5 rounded-full bg-quantum-blue-light" />}
                </button>
              </li>
            );
          })}
        </ul>
      </section>

      {/* 组合设置弹窗 */}
      <PortfolioGroupDialog open={groupDialogOpen} onOpenChange={setGroupDialogOpen} />
    </aside>
  );
};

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
      'flex items-center gap-1 rounded px-2 py-1 text-xs transition-colors',
      active
        ? 'bg-quantum-blue/15 text-quantum-blue-light'
        : 'text-text-secondary hover:bg-white/5 hover:text-text-primary',
    )}
  >
    {icon}
    <span>{label}</span>
  </button>
);

interface QuickActionButtonProps {
  icon: React.ReactNode;
  label: string;
  onClick: () => void;
}

const QuickActionButton: React.FC<QuickActionButtonProps> = ({ icon, label, onClick }) => {
  return (
    <button
      type="button"
      onClick={onClick}
      className="flex h-auto items-center justify-center gap-1.5 rounded border border-border bg-deep-space-2/40 px-2 py-1.5 text-xs text-text-secondary transition-colors hover:border-quantum-blue/50 hover:bg-quantum-blue/10 hover:text-quantum-blue-light"
    >
      {icon}
      <span>{label}</span>
    </button>
  );
};

export default LeftSidebar;
