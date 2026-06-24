/**
 * TopBar — Quant Terminal Pro 顶部栏
 *
 * 依据 06 文档 §4.2：56px 高，Logo + 8 领域导航 + 用户区
 */

import { QuantumText } from '@shared/components/quantum/QuantumText';
import { Badge } from '@shared/components/ui';
import { DOMAIN_NAV } from '@shared/config/domainNav';
import { useAppStore } from '@shared/store/useAppStore';
import { cn } from '@shared/utils/cn';
import { Activity, Bell } from 'lucide-react';
import { Link, useLocation } from 'react-router-dom';

export function TopBar() {
  const wsStatus = useAppStore((s) => s.wsStatus);
  const unreadCount = useAppStore((s) => s.unreadCount());
  const location = useLocation();
  const currentDomain = location.pathname.split('/').filter(Boolean)[0] || 'market-data';

  return (
    <header
      className={cn(
        'sticky top-0 z-30 flex h-topbar items-center justify-between border-b border-border',
        'bg-deep-space/90 px-4 backdrop-blur-md',
        'shadow-[0_2px_8px_rgba(0,102,255,0.05)]',
      )}
    >
      {/* Logo + Brand */}
      <Link to="/market-data" className="flex items-center gap-2.5">
        <div className="relative h-8 w-8">
          <div className="absolute inset-0 rounded-md bg-gradient-quantum opacity-80" />
          <div className="absolute inset-0 flex items-center justify-center font-display text-sm font-bold text-white">
            λ
          </div>
        </div>
        <div className="flex flex-col leading-none">
          <QuantumText as="span" className="font-display text-base font-bold">
            QuantTerminal
          </QuantumText>
          <span className="text-[10px] uppercase tracking-widest text-text-secondary">lianghua</span>
        </div>
      </Link>

      {/* 8 领域导航 */}
      <nav className="hidden items-center gap-0.5 md:flex">
        {DOMAIN_NAV.map((d) => {
          const active = currentDomain === d.id;
          const Icon = d.icon;
          return (
            <Link
              key={d.id}
              to={`/${d.id}`}
              className={cn(
                'group flex h-8 items-center gap-1 rounded-md px-2 text-xs font-medium transition-all',
                active
                  ? 'bg-quantum-blue/15 text-quantum-blue-light glow-blue'
                  : 'text-text-secondary hover:bg-white/5 hover:text-text-primary',
              )}
              title={d.label}
            >
              <Icon className="h-3.5 w-3.5" />
              <span className="hidden lg:inline">{d.label}</span>
            </Link>
          );
        })}
      </nav>

      {/* 用户区：连接状态 + 通知 */}
      <div className="flex items-center gap-3">
        <div className="flex items-center gap-1.5 text-xs text-text-secondary">
          <Activity
            className={cn(
              'h-3.5 w-3.5',
              wsStatus === 'connected' && 'text-quantum-growth',
              wsStatus === 'connecting' && 'text-yellow-500 animate-pulse',
              wsStatus === 'disconnected' && 'text-quantum-loss',
            )}
          />
          <span className="font-mono">
            {wsStatus === 'connected' ? 'WS 已连接' : wsStatus === 'connecting' ? '连接中' : '离线'}
          </span>
        </div>
        <button
          type="button"
          className="relative rounded-md p-2 text-text-secondary transition-colors hover:bg-white/5 hover:text-text-primary"
          aria-label="通知"
        >
          <Bell className="h-4 w-4" />
          {unreadCount > 0 && (
            <Badge
              variant="destructive"
              className="absolute -right-1 -top-1 h-4 min-w-4 justify-center px-1 py-0 text-[10px]"
            >
              {unreadCount > 99 ? '99+' : unreadCount}
            </Badge>
          )}
        </button>
      </div>
    </header>
  );
}
