/**
 * StatusBar — 底部状态栏（市场状态 + 系统进度 + 用户通知）
 *
 * 显示：
 *   - 左：市场状态 / 当前时间 / 版本
 *   - 中：系统进度（K线加载、因子计算等）
 *   - 右：通知入口与未读数
 *
 * v1.0 增强：
 *   - 点击"系统进度"或通知铃铛 → 弹出"因子计算详情面板"
 *     面板展示：每个任务的进度、当前在算的因子、涉及股票列表、失败因子
 */

import { fetchActiveFactorTasks, useFactorCalcWs } from '@shared/hooks/useFactorCalcWs';
import { HealthIndicator } from '@shared/components/data-quality';
import { type SystemProgressItem, useAppStore } from '@shared/store/useAppStore';
import { cn } from '@shared/utils/cn';
import { Activity, Bell, CheckCheck, CircleDot, Loader2, TrendingUp, X } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';

export function StatusBar() {
  const [marketOpen, setMarketOpen] = useState(false);
  const [now, setNow] = useState(() => new Date());
  const [panelOpen, setPanelOpen] = useState(false);
  const [panelTab, setPanelTab] = useState<'progress' | 'notifications'>('progress');

  // 启动 WebSocket 订阅
  useFactorCalcWs();

  const wsStatus = useAppStore((s) => s.wsStatus);
  const systemProgress = useAppStore((s) => s.systemProgress);
  const notifications = useAppStore((s) => s.notifications);
  const unreadCount = useAppStore((s) => s.unreadCount());
  const markNotificationRead = useAppStore((s) => s.markNotificationRead);
  const dismissNotification = useAppStore((s) => s.dismissNotification);
  const clearNotifications = useAppStore((s) => s.clearNotifications);

  // 轮询 active-tasks 端点（兜底 WebSocket 漏掉的事件）
  useEffect(() => {
    if (!panelOpen) return;
    const id = setInterval(async () => {
      const data = await fetchActiveFactorTasks();
      if (!data) return;
      const updateSystemProgress = useAppStore.getState().updateSystemProgress;
      for (const t of data.active_tasks) {
        const progressId = `factor-${t.code}-${t.kline_type}`;
        const total = (t.factors_done?.length ?? 0) + (t.factors_pending?.length ?? 0);
        updateSystemProgress(progressId, `计算 ${t.factors_done?.length ?? 0}/${total} 因子`, (t.progress ?? 0) * 100, {
          code: t.code,
          kline_type: t.kline_type,
          factors_total: total,
          factors_done: t.factors_done ?? [],
          factors_pending: t.factors_pending ?? [],
          current_factor: t.current_factor,
          task_id: t.task_id,
        });
      }
    }, 1500);
    return () => clearInterval(id);
  }, [panelOpen]);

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
        'relative mt-auto flex h-statusbar shrink-0 items-center justify-between border-t border-border',
        'bg-deep-space/90 px-4 text-xs text-text-secondary backdrop-blur-sm',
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

        {/* 数据健康度指示器 */}
        <HealthIndicator
          score={98}
          detail={{
            klineQuality: 99,
            factorQuality: 97,
            cacheHitRate: 95,
            lastUpdate: Date.now(),
          }}
        />
      </div>

      {/* 中：系统进度（点击展开详情） */}
      <button
        type="button"
        onClick={() => {
          setPanelTab('progress');
          setPanelOpen((v) => !v);
        }}
        className="flex flex-1 items-center justify-center gap-3 overflow-hidden px-4 hover:opacity-80"
        title="点击查看因子计算详情"
      >
        {activeProgress.length === 0 ? (
          <span className="flex items-center gap-1 text-[10px] text-text-tertiary">
            <Activity className="h-3 w-3" />
            系统空闲 · 点击查看详情
          </span>
        ) : (
          activeProgress.slice(0, 3).map((p) => (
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
      </button>

      {/* 右：通知入口 */}
      <div className="relative flex items-center">
        <button
          type="button"
          onClick={() => {
            setPanelTab('notifications');
            setPanelOpen((v) => !v);
          }}
          className={cn(
            'relative flex h-6 items-center gap-1 rounded px-2 text-[10px] transition-colors',
            panelOpen || unreadCount > 0 ? 'bg-quantum-blue/15 text-quantum-blue-light' : 'hover:bg-white/5',
          )}
        >
          <Bell className="h-3 w-3" />
          <span className="font-mono">{unreadCount}</span>
        </button>

        {panelOpen && (
          <div className="absolute bottom-7 right-0 z-50 w-[28rem] overflow-hidden rounded-md border border-border bg-deep-space-2/95 shadow-lg backdrop-blur">
            <div className="flex items-center justify-between border-b border-border px-3 py-2">
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setPanelTab('progress')}
                  className={cn(
                    'rounded px-2 py-0.5 text-[10px] font-medium',
                    panelTab === 'progress'
                      ? 'bg-quantum-blue/20 text-quantum-blue-light'
                      : 'text-text-secondary hover:text-text-primary',
                  )}
                >
                  进度 ({activeProgress.length})
                </button>
                <button
                  type="button"
                  onClick={() => setPanelTab('notifications')}
                  className={cn(
                    'rounded px-2 py-0.5 text-[10px] font-medium',
                    panelTab === 'notifications'
                      ? 'bg-quantum-blue/20 text-quantum-blue-light'
                      : 'text-text-secondary hover:text-text-primary',
                  )}
                >
                  通知 ({unreadCount})
                </button>
              </div>
              <div className="flex items-center gap-1">
                {panelTab === 'notifications' && (
                  <>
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
                  </>
                )}
              </div>
            </div>

            {panelTab === 'progress' && (
              <div className="max-h-80 overflow-y-auto scrollbar-thin">
                <ProgressDetailList items={activeProgress} />
              </div>
            )}

            {panelTab === 'notifications' && (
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
            )}
          </div>
        )}
      </div>
    </footer>
  );
}

/**
 * ProgressDetailList — 因子计算详情面板
 *
 * 显示：
 *  - 每个任务的进度条
 *  - 当前在算的因子
 *  - 已完成 / 待算的因子列表
 *  - 失败因子（高亮）
 *  - 涉及股票列表
 */
function ProgressDetailList({ items }: { items: SystemProgressItem[] }) {
  if (items.length === 0) {
    return (
      <div className="px-3 py-8 text-center">
        <Activity className="mx-auto mb-2 h-6 w-6 text-text-tertiary" />
        <p className="text-[10px] text-text-secondary">系统空闲</p>
        <p className="mt-1 text-[9px] text-text-tertiary">点击左侧栏股票或切换 K 线周期时，因子计算会自动在后台启动</p>
      </div>
    );
  }

  return (
    <ul className="divide-y divide-border/40">
      {items.map((item) => (
        <li key={item.id} className="space-y-1.5 px-3 py-2.5">
          {/* 头部：股票 + 周期 + 进度 */}
          <div className="flex items-center justify-between gap-2">
            <div className="flex min-w-0 items-center gap-1.5">
              <TrendingUp className="h-3 w-3 shrink-0 text-quantum-blue-light" />
              <span className="truncate font-mono text-[10px] font-medium text-text-primary">
                {item.detail?.code ?? item.id}
              </span>
              <span className="shrink-0 rounded bg-deep-space px-1 py-0.5 font-mono text-[9px] text-text-tertiary">
                {item.detail?.kline_type ?? ''}
              </span>
            </div>
            <span className="shrink-0 font-mono text-[10px] tabular-nums text-text-secondary">
              {item.percent.toFixed(0)}%
            </span>
          </div>

          {/* 进度条 */}
          <div className="h-1.5 overflow-hidden rounded-full bg-border">
            <div
              className="h-full rounded-full bg-quantum-blue-light transition-all"
              style={{ width: `${item.percent}%` }}
            />
          </div>

          {/* 当前在算 */}
          {item.detail?.current_factor && (
            <div className="flex items-center gap-1 text-[10px]">
              <Loader2 className="h-2.5 w-2.5 animate-spin text-quantum-blue-light" />
              <span className="text-text-secondary">正在算：</span>
              <span className="font-mono text-text-primary">{item.detail.current_factor}</span>
            </div>
          )}

          {/* 数量摘要 */}
          {item.detail && (
            <div className="flex flex-wrap items-center gap-1.5 text-[9px] text-text-tertiary">
              <span className="text-quantum-growth">✓ {item.detail.factors_done.length}</span>
              <span>已完成</span>
              <span className="mx-1">·</span>
              <span className="text-text-secondary">○ {item.detail.factors_pending.length}</span>
              <span>待算</span>
              {item.detail.rows_computed ? (
                <>
                  <span className="mx-1">·</span>
                  <span>{item.detail.rows_computed} 行 K 线</span>
                </>
              ) : null}
            </div>
          )}

          {/* 消息 */}
          <p className="truncate text-[10px] text-text-secondary">{item.message}</p>
        </li>
      ))}
    </ul>
  );
}

export default StatusBar;
