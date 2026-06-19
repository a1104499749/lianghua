/**
 * StatusBar — 底部状态栏（市场状态 + 系统进度 + 用户通知）
 *
 * 显示：
 *   - 左：市场状态 / 当前时间 / 版本
 *   - 中：系统进度（K线加载、因子计算等）
 *   - 右：用户通知入口与未读数
 */

import { useAppStore } from '@shared/store/useAppStore';
import { cn } from '@shared/utils/cn';
import { Bell, CheckCheck, CircleDot, Loader2, X } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';

export function StatusBar() {
  const [marketOpen, setMarketOpen] = useState(false);
  const [now, setNow] = useState(() => new Date());
  const [panelOpen, setPanelOpen] = useState(false);

  const wsStatus = useAppStore((s) => s.wsStatus);
  const systemProgress = useAppStore((s) => s.systemProgress);
  const notifications = useAppStore((s) => s.notifications);
  const unreadCount = useAppStore((s) => s.unreadCount());
  const markNotificationRead = useAppStore((s) => s.markNotificationRead);
  const dismissNotification = useAppStore((s) => s.dismissNotification);
  const clearNotifications = useAppStore((s) => s.clearNotifications);

  useEffect(() => {
    const id = setInterval(() => {
      const n = new Date();
      setNow(n);
      const minutes = n.getHours() * 60 + n.getMinutes();
      const day = n.getDay();
      setMarketOpen(day >= 1 && day <= 5 && minutes >= 9 * 60 + 30 && minutes < 15 * 60);
    }, 1000);
    return () => clearInterval(id);
  }, []);

  const activeProgress = useMemo(
    () => Object.values(systemProgress).filter((p) => p.visible && p.percent < 100),
    [systemProgress],
  );

  return (
    <footer
      className={cn(
        'relative flex h-statusbar items-center justify-between border-t border-border',
        'bg-deep-space/80 px-4 text-xs text-text-secondary backdrop-blur',
      )}
    >
      {/* 左：市场状态 + 时间 + 版本 */}
      <div className="flex items-center gap-4">
        <div className="flex items-center gap-1.5">
          <CircleDot
            className={cn('h-3 w-3', marketOpen ? 'text-quantum-growth animate-glow-pulse' : 'text-text-secondary')}
          />
          <span className="font-mono">{marketOpen ? '市场开盘' : '市场收盘'}</span>
        </div>
        <span className="font-mono">{now.toLocaleTimeString('zh-CN', { hour12: false })}</span>
        <span className="font-mono">v0.1.0</span>
        <span
          className={cn(
            'flex items-center gap-1 font-mono text-[10px]',
            wsStatus === 'connected' && 'text-quantum-growth',
            wsStatus === 'connecting' && 'text-yellow-500',
            wsStatus === 'disconnected' && 'text-quantum-loss',
          )}
        >
          <span
            className={cn(
              'h-1.5 w-1.5 rounded-full',
              wsStatus === 'connected' && 'bg-quantum-growth',
              wsStatus === 'connecting' && 'animate-pulse bg-yellow-500',
              wsStatus === 'disconnected' && 'bg-quantum-loss',
            )}
          />
          {wsStatus === 'connected' ? 'WS' : wsStatus === 'connecting' ? 'WS…' : '离线'}
        </span>
      </div>

      {/* 中：系统进度 */}
      <div className="flex flex-1 items-center justify-center gap-3 overflow-hidden px-4">
        {activeProgress.length === 0 ? (
          <span className="text-[10px] text-text-tertiary">系统空闲</span>
        ) : (
          activeProgress.map((p) => (
            <div key={p.id} className="flex min-w-0 max-w-xs items-center gap-1.5">
              <Loader2 className="h-3 w-3 shrink-0 animate-spin text-quantum-blue-light" />
              <span className="truncate font-mono text-[10px] text-text-secondary">{p.message}</span>
              <div className="h-1.5 w-16 shrink-0 overflow-hidden rounded-full bg-border">
                <div
                  className="h-full rounded-full bg-quantum-blue-light transition-all"
                  style={{ width: `${p.percent}%` }}
                />
              </div>
              <span className="shrink-0 font-mono text-[10px] tabular-nums">{p.percent.toFixed(0)}%</span>
            </div>
          ))
        )}
      </div>

      {/* 右：通知入口 */}
      <div className="relative flex items-center">
        <button
          type="button"
          onClick={() => setPanelOpen((v) => !v)}
          className={cn(
            'relative flex h-6 items-center gap-1 rounded px-2 text-[10px] transition-colors',
            panelOpen || unreadCount > 0 ? 'bg-quantum-blue/15 text-quantum-blue-light' : 'hover:bg-white/5',
          )}
        >
          <Bell className="h-3 w-3" />
          <span className="font-mono">{unreadCount}</span>
        </button>

        {panelOpen && (
          <div className="absolute bottom-7 right-0 z-50 w-80 overflow-hidden rounded-md border border-border bg-deep-space-2/95 shadow-lg backdrop-blur">
            <div className="flex items-center justify-between border-b border-border px-3 py-2">
              <span className="text-xs font-semibold text-text-primary">通知中心</span>
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  onClick={() => {
                    for (const n of notifications) {
                      markNotificationRead(n.id);
                    }
                  }}
                  className="rounded p-1 text-text-secondary hover:bg-white/5 hover:text-text-primary"
                  title="全部已读"
                >
                  <CheckCheck className="h-3 w-3" />
                </button>
                <button
                  type="button"
                  onClick={() => clearNotifications()}
                  className="rounded p-1 text-text-secondary hover:bg-white/5 hover:text-text-primary"
                  title="清空"
                >
                  <X className="h-3 w-3" />
                </button>
              </div>
            </div>
            <div className="max-h-72 overflow-y-auto scrollbar-thin">
              {notifications.length === 0 ? (
                <div className="px-3 py-6 text-center text-xs text-text-secondary">暂无通知</div>
              ) : (
                <ul className="divide-y divide-border/40">
                  {notifications.map((n) => (
                    <li
                      key={n.id}
                      onClick={() => markNotificationRead(n.id)}
                      className={cn(
                        'cursor-pointer px-3 py-2 transition-colors hover:bg-white/5',
                        !n.read && 'bg-quantum-blue/5',
                      )}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span
                          className={cn(
                            'text-[10px] font-medium',
                            n.type === 'error' && 'text-destructive',
                            n.type === 'warning' && 'text-yellow-500',
                            n.type === 'success' && 'text-quantum-growth',
                            n.type === 'info' && 'text-quantum-blue-light',
                          )}
                        >
                          {n.title}
                        </span>
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            dismissNotification(n.id);
                          }}
                          className="rounded p-0.5 text-text-secondary hover:text-destructive"
                        >
                          <X className="h-2.5 w-2.5" />
                        </button>
                      </div>
                      <p className="mt-0.5 text-[10px] text-text-secondary">{n.message}</p>
                      <span className="mt-1 block text-[9px] text-text-tertiary">
                        {new Date(n.timestamp).toLocaleTimeString('zh-CN')}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        )}
      </div>
    </footer>
  );
}
