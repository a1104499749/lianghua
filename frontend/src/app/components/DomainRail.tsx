/**
 * DomainRail — V5 垂直领域导航条（48px 宽）
 *
 * 1:1 复刻自 V5 HTML 的 .domain-nav-strip
 *
 * 8 个领域垂直排列，分两组：
 *   研究类：market-data / factor / strategy / backtest
 *   交易类：portfolio / monitor / report / risk
 *
 * 点击切换 URL 路由（单一数据源 = URL → useGlobalStore.currentDomain）
 */
import { DOMAIN_NAV } from '@shared/config/domainNav';
import { useGlobalStore } from '@shared/store/useGlobalStore';
import { cn } from '@shared/utils/cn';
import { RefreshCw } from 'lucide-react';
import type React from 'react';
import { useNavigate } from 'react-router-dom';

export interface DomainRailProps {
  className?: string;
}

/** 研究类领域（前 4 个） */
const RESEARCH_DOMAINS = DOMAIN_NAV.slice(0, 4);
/** 交易/风控类领域（后 4 个） */
const TRADE_DOMAINS = DOMAIN_NAV.slice(4);

export const DomainRail: React.FC<DomainRailProps> = ({ className }) => {
  const currentDomain = useGlobalStore((s) => s.currentDomain);
  const navigate = useNavigate();

  const handleDomainClick = (domainId: string) => {
    navigate(`/${domainId}`);
  };

  const renderDomainButton = (item: (typeof DOMAIN_NAV)[number]) => {
    const Icon = item.icon;
    const active = currentDomain === item.id;
    return (
      <button
        key={item.id}
        type="button"
        title={`${item.label} — ${item.valueProp}`}
        onClick={() => handleDomainClick(item.id)}
        className={cn(
          'group relative flex w-full flex-col items-center gap-0.5 border-l-2 py-2 transition-all',
          active
            ? 'border-l-accent bg-accent/10 text-accent'
            : 'border-l-transparent text-text-tertiary hover:bg-surface-3 hover:text-text-primary',
        )}
      >
        <Icon className="h-4 w-4 shrink-0" />
        <span className="text-[8.5px] font-medium leading-tight">{item.label}</span>
      </button>
    );
  };

  return (
    <nav
      className={cn(
        'flex h-full w-domain-nav flex-col items-stretch border-r border-border bg-surface',
        className,
      )}
      aria-label="领域导航"
    >
      {/* 研究类 */}
      <div className="flex flex-col">{RESEARCH_DOMAINS.map(renderDomainButton)}</div>

      {/* 分隔线 */}
      <div className="mx-auto my-1 h-px w-6 bg-border" />

      {/* 交易/风控类 */}
      <div className="flex flex-col">{TRADE_DOMAINS.map(renderDomainButton)}</div>

      {/* 底部刷新 */}
      <div className="mt-auto">
        <div className="mx-auto mb-1 h-px w-6 bg-border" />
        <button
          type="button"
          title="刷新页面"
          onClick={() => window.location.reload()}
          className="flex w-full flex-col items-center gap-0.5 py-2 text-text-tertiary transition-all hover:bg-surface-3 hover:text-text-primary"
        >
          <RefreshCw className="h-4 w-4" />
          <span className="text-[8.5px] font-medium">刷新</span>
        </button>
      </div>
    </nav>
  );
};

export default DomainRail;
