/**
 * DomainPanel — V5 领域面板区（300px 宽，第 3 列）
 *
 * 1:1 复刻自 V5 HTML 的 .domain-panel-area
 *
 * 根据当前领域（useGlobalStore.currentDomain）切换面板内容：
 *   - 领域头部（图标 + 标题 + badge）
 *   - SmartContext（领域感知的上下文建议，带 onAction 交互）
 *
 * 面板内容通过 SmartContext 注册表动态切换，与 V5 的 .dpa-panel 切换一致。
 * SmartContext 从 RightPanel 迁移至此（V5 架构：领域信息在左侧，设置在右侧）。
 */
import { getDomainNav } from '@shared/config/domainNav';
import { getSmartContextComponent, type SmartContextProps } from '@shared/config/smartContextRegistry';
import { Skeleton } from '@shared/components/ui/Skeleton';
import { useGlobalStore } from '@shared/store/useGlobalStore';
import { cn } from '@shared/utils/cn';
import type React from 'react';
import { Suspense, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';

export interface DomainPanelProps {
  className?: string;
}

export const DomainPanel: React.FC<DomainPanelProps> = ({ className }) => {
  const currentDomain = useGlobalStore((s) => s.currentDomain);
  const currentSymbol = useGlobalStore((s) => s.currentSymbol);
  const domainNav = getDomainNav(currentDomain);
  const descriptor = getSmartContextComponent(currentDomain);
  const SmartContextComponent = descriptor.component;
  const navigate = useNavigate();

  const handleAction = useCallback(
    (action: string, payload?: unknown) => {
      switch (action) {
        case 'add-to-kline-overlay':
          window.dispatchEvent(new CustomEvent('kline:add-overlay-line', { detail: payload }));
          break;
        case 'navigate-to-domain': {
          const targetDomain = payload as SmartContextProps['domain'];
          navigate(`/${targetDomain}`);
          break;
        }
        case 'open-stock-detail': {
          const { setCurrentSymbol } = useGlobalStore.getState();
          setCurrentSymbol(payload as string);
          break;
        }
      }
    },
    [navigate],
  );

  const Icon = domainNav?.icon;

  return (
    <section
      className={cn(
        'flex h-full w-domain-panel flex-col overflow-hidden border-r border-border bg-surface',
        className,
      )}
      aria-label={`${domainNav?.label ?? '领域'}面板`}
    >
      {/* 领域头部 */}
      <div className="flex shrink-0 items-center justify-between border-b border-border px-3 py-2">
        <div className="flex items-center gap-2">
          {Icon && (
            <div className="flex h-7 w-7 items-center justify-center rounded bg-accent/15 text-accent">
              <Icon className="h-3.5 w-3.5" />
            </div>
          )}
          <div className="flex flex-col">
            <span className="text-xs font-semibold text-text-primary">
              {domainNav?.label ?? currentDomain}
            </span>
            <span className="font-mono text-[9px] text-text-tertiary">
              {descriptor.label}
            </span>
          </div>
        </div>
        <span className="rounded bg-accent/10 px-1.5 py-0.5 font-mono text-[9px] text-accent">
          {currentDomain}
        </span>
      </div>

      {/* 领域内容（SmartContext 动态切换） */}
      <div className="flex-1 overflow-y-auto">
        <Suspense
          fallback={
            <div className="flex flex-col gap-2 p-3">
              <Skeleton className="h-6 w-32 rounded" />
              <Skeleton className="h-20 rounded" />
              <Skeleton className="h-32 rounded" />
              <Skeleton className="h-24 rounded" />
            </div>
          }
        >
          <SmartContextComponent
            domain={currentDomain}
            symbol={currentSymbol}
            onAction={handleAction}
          />
        </Suspense>
      </div>
    </section>
  );
};

export default DomainPanel;
