/**
 * StatusBar — 底部状态栏（市场状态 + 系统进度 + 用户通知 + 数据健康度）
 *
 * 显示：
 *   - 左：市场状态 / 当前时间 / 版本 / WS状态 / 数据健康度
 *   - 中：系统进度（K线加载、因子计算等）
 *   - 右：通知入口与未读数
 *
 * v1.0 增强：
 *   - 点击"系统进度"或通知铃铛 → 弹出"因子计算详情面板"
 *   - 点击健康度指示器 → 弹出"数据健康度面板"
 */

import { useGetAlertsApiV1DataHealthAlertsGet, useGetHealthSnapshotApiV1DataHealthHealthGet } from '@infrastructure/api/generated/lianghuaQuantAPI';
import { fetchActiveFactorTasks, useFactorCalcWs } from '@shared/hooks/useFactorCalcWs';
import { DataHealthDashboard } from '@shared/components/data-health';
import { type SystemProgressItem, useAppStore } from '@shared/store/useAppStore';
import { cn } from '@shared/utils/cn';
import { Activity, Bell, CheckCheck, CircleDot, HeartPulse, Loader2, Maximize2, TrendingUp, X } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';

/** 健康度快照类型 */
interface HealthSnapshot {
  health_score?: number;
  metrics?: Record<string, { value?: number; threshold?: number; healthy?: boolean }>;
}

/** 健康告警类型 */
interface HealthAlerts {
  alerts?: Array<{ level?: string; message?: string; timestamp?: string }>;
  count?: number;
}

export function StatusBar() {
  const [marketOpen, setMarketOpen] = useState(false);
  const [now, setNow] = useState(() => new Date());
  const [panelOpen, setPanelOpen] = useState(false);
  const [panelTab, setPanelTab] = useState<'progress' | 'notifications' | 'health'>('progress');
  const [dashboardOpen, setDashboardOpen] = useState(false);

  // 启动 WebSocket 订阅
  useFactorCalcWs();

  // 数据健康度（10s轮询）
  const { data: healthSnapshotRaw } = useGetHealthSnapshotApiV1DataHealthHealthGet<Record<string, unknown>>({
    query: { refetchInterval: panelOpen && panelTab === 'health' ? 3000 : 10000, retry: false },
  });
  const { data: healthAlertsRaw } = useGetAlertsApiV1DataHealthAlertsGet<Record<string, unknown>>(
    { limit: 10 },
    { query: { refetchInterval: panelOpen && panelTab === 'health' ? 3000 : 15000, retry: false } },
  );
  const healthSnapshot = healthSnapshotRaw as HealthSnapshot | undefined;
  const healthAlerts = healthAlertsRaw as HealthAlerts | undefined;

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
        'mt-auto shrink-0 relative flex h-statusbar items-center justify-between border-t border-border',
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
        {/* 数据健康度指示器 */}
        <button
          type="button"
          onClick={() => {
            setPanelTab('health');
            setPanelOpen((v) => !v);
          }}
          className={cn(
            'flex items-center gap-1 font-mono text-[10px] transition-colors hover:opacity-80',
            healthSnapshot?.health_score != null && healthSnapshot.health_score >= 90 && 'text-quantum-growth',
            healthSnapshot?.health_score != null &&
              healthSnapshot.health_score >= 70 &&
              healthSnapshot.health_score < 90 && 'text-yellow-500',
            healthSnapshot?.health_score != null && healthSnapshot.health_score < 70 && 'text-quantum-loss',
            healthSnapshot?.health_score == null && 'text-text-tertiary',
          )}
          title="数据基础设施健康度"
        >
          <HeartPulse
            className={cn(
              'h-3 w-3',
              healthSnapshot?.health_score != null && healthSnapshot.health_score < 90 && 'animate-pulse',
            )}
          />
          DH {healthSnapshot?.health_score != null ? Math.round(healthSnapshot.health_score) : '—'}
        </button>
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
                onClick={() => setPanelTab('health')}
                className={cn(
                  'rounded px-2 py-0.5 text-[10px] font-medium',
                  panelTab === 'health'
                    ? 'bg-quantum-blue/20 text-quantum-blue-light'
                    : 'text-text-secondary hover:text-text-primary',
                )}
              >
                健康度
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

            {panelTab === 'health' && (
              <HealthPanel
                snapshot={healthSnapshot}
                alerts={healthAlerts}
                onOpenDashboard={() => {
                  setPanelOpen(false);
                  setDashboardOpen(true);
                }}
              />
            )}
          </div>
        )}
      </div>

      {/* 数据健康度综合仪表盘 */}
      <DataHealthDashboard open={dashboardOpen} onOpenChange={setDashboardOpen} />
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

/**
 * HealthPanel — 数据基础设施健康度面板
 *
 * 展示综合健康评分、关键指标（缓存命中率/质量通过率/任务成功率）、最近告警
 */
function HealthPanel({
  snapshot,
  alerts,
  onOpenDashboard,
}: {
  snapshot?: { health_score?: number; metrics?: Record<string, { value?: number; threshold?: number; healthy?: boolean }> };
  alerts?: { alerts?: Array<{ level?: string; message?: string; timestamp?: string }>; count?: number };
  onOpenDashboard?: () => void;
}) {
  const score = snapshot?.health_score;
  const metrics = snapshot?.metrics ?? {};

  const metricList = [
    { key: 'quality_pass_rate', label: '质量通过率', unit: '%', threshold: 99 },
    { key: 'l1_hit_rate', label: 'L1缓存命中', unit: '%', threshold: 90 },
    { key: 'overall_hit_rate', label: '整体命中', unit: '%', threshold: 95 },
    { key: 'task_success_rate', label: '任务成功', unit: '%', threshold: 99 },
  ];

  return (
    <div className="max-h-80 overflow-y-auto scrollbar-thin">
      {/* 健康度评分 */}
      <div className="border-b border-border/40 px-3 py-3">
        <div className="flex items-center justify-between">
          <span className="text-[10px] font-medium text-text-secondary">综合健康度</span>
          <span
            className={cn(
              'font-mono text-lg font-bold',
              score != null && score >= 90 && 'text-quantum-growth',
              score != null && score >= 70 && score < 90 && 'text-yellow-500',
              score != null && score < 70 && 'text-quantum-loss',
              score == null && 'text-text-tertiary',
            )}
          >
            {score != null ? `${Math.round(score)}` : '—'}
          </span>
        </div>
        {score != null && (
          <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-border">
            <div
              className={cn(
                'h-full rounded-full transition-all',
                score >= 90 && 'bg-quantum-growth',
                score >= 70 && score < 90 && 'bg-yellow-500',
                score < 70 && 'bg-quantum-loss',
              )}
              style={{ width: `${score}%` }}
            />
          </div>
        )}
      </div>

      {/* 关键指标 */}
      <div className="border-b border-border/40 px-3 py-2">
        <div className="mb-2 text-[10px] font-medium text-text-secondary">关键指标</div>
        <div className="grid grid-cols-2 gap-2">
          {metricList.map((m) => {
            const val = metrics[m.key]?.value;
            const healthy = val != null && val >= m.threshold;
            return (
              <div key={m.key} className="flex items-center justify-between rounded bg-deep-space/40 px-2 py-1">
                <span className="text-[9px] text-text-tertiary">{m.label}</span>
                <span
                  className={cn(
                    'font-mono text-[10px]',
                    healthy ? 'text-quantum-growth' : 'text-yellow-500',
                    val == null && 'text-text-tertiary',
                  )}
                >
                  {val != null ? `${val.toFixed(1)}${m.unit}` : '—'}
                </span>
              </div>
            );
          })}
        </div>
      </div>

      {/* 最近告警 */}
      <div className="px-3 py-2">
        <div className="mb-2 text-[10px] font-medium text-text-secondary">
          最近告警 {alerts?.count != null && alerts.count > 0 ? `(${alerts.count})` : ''}
        </div>
        {alerts?.alerts && alerts.alerts.length > 0 ? (
          <ul className="space-y-1">
            {alerts.alerts.slice(0, 5).map((a, i) => (
              <li key={i} className="flex items-start gap-1.5 text-[9px]">
                <span
                  className={cn(
                    'mt-0.5 h-1.5 w-1.5 shrink-0 rounded-full',
                    a.level === 'P0_CRITICAL' && 'bg-quantum-loss',
                    a.level === 'P1_WARNING' && 'bg-yellow-500',
                    a.level === 'P2_INFO' && 'bg-quantum-blue-light',
                  )}
                />
                <span className="text-text-secondary">{a.message}</span>
              </li>
            ))}
          </ul>
        ) : (
          <div className="py-2 text-center text-[9px] text-text-tertiary">无告警</div>
        )}
      </div>

      {/* 查看完整仪表盘 */}
      {onOpenDashboard && (
        <button
          type="button"
          onClick={onOpenDashboard}
          className="flex w-full items-center justify-center gap-1 border-t border-border/40 px-3 py-2 text-[10px] text-quantum-blue-light transition-colors hover:bg-white/5"
        >
          <Maximize2 className="h-3 w-3" />
          查看完整仪表盘
        </button>
      )}
    </div>
  );
}
