/**
 * TopBar — V5 顶部栏（44px 高，跨所有列）
 *
 * 三段式布局：
 *   ┌──────────────────────────────────────────────────────────────┐
 *   │ [Logo+Brand]  [系统状态]              [通知滚动条]  [操作]    │
 *   └──────────────────────────────────────────────────────────────┘
 *
 * 功能：
 *   - 左侧：Logo + 品牌名 + 版本号
 *   - 中间：行情/WS 连接状态 + 时间 + 内存
 *   - 右侧-1：通知滚动条（marquee）
 *   - 右侧-2：通知按钮 + 未读数
 *
 * V5 特点：
 *   - 高度 44px
 *   - 深色背景（surface）
 *   - 琥珀强调色
 */

import { Badge } from '@shared/components/ui';
import { useAppStore } from '@shared/store/useAppStore';
import { useTheme } from '@shared/components/quantum/ThemeProvider';
import { useNotificationStore } from '@shared/store/useNotificationStore';
import { cn } from '@shared/utils/cn';
import {
  Activity,
  Bell,
  Cpu,
  Clock,
  AlertCircle,
  CheckCircle,
  CheckCheck,
  Loader2,
  Info,
  Sun,
  Wallet,
  TrendingUp,
  X,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import type React from 'react';
import { useState, useEffect, useMemo, useCallback } from 'react';
import { usePositions, usePortfolioStatus } from '@domains/portfolio';
import { SystemProgressDetail } from '@shared/store/useAppStore';

/** 通知面板分类 Tab 类型 */
type NotifFilter = 'all' | 'success' | 'warning' | 'error' | 'info' | 'progress';

export function TopBar() {
  const wsStatus = useAppStore((s) => s.wsStatus);
  const unreadCount = useAppStore((s) => s.unreadCount());
  const notifications = useNotificationStore((s) => s.toasts);
  const { theme, toggleTheme } = useTheme();
  const systemProgress = useAppStore((s) => s.systemProgress);

  // 业务数据（持仓/盈亏）
  const { data: status, isLoading: statusLoading } = usePortfolioStatus();
  const { data: positions, isLoading: posLoading } = usePositions();

  // 格式化金额
  const fmtMoney = useCallback((v?: number) => {
    if (v == null || !Number.isFinite(v)) return '¥0';
    if (Math.abs(v) >= 10000) return `¥${(v / 10000).toFixed(2)}万`;
    return `¥${Math.abs(v).toLocaleString('zh-CN', { maximumFractionDigits: 0 })}`;
  }, []);

  // 构建真实业务数据通知队列
  const businessNotifs = useMemo<Array<{ id?: string; type?: 'progress' | 'success' | 'warning' | 'error' | 'info'; message: string; detail?: string; timestamp?: string }>>(() => {
    const items: Array<{ id?: string; type?: 'progress' | 'success' | 'warning' | 'error' | 'info'; message: string; detail?: string; timestamp?: string }> = [];

    // 1. WS 状态
    items.push({
      id: 'ws',
      type: wsStatus === 'connected' ? 'success' : wsStatus === 'connecting' ? 'progress' : 'error',
      message: wsStatus === 'connected' ? '系统就绪' : wsStatus === 'connecting' ? '连接中...' : '已离线',
    });

    // 2. 持仓数据
    if (positions && positions.length > 0) {
      items.push({
        id: 'positions',
        type: 'info',
        message: `${positions.length}只持仓 ${fmtMoney(status?.market_value)}`,
      });
    }

    // 3. 盈亏数据
    if (status?.total_pnl != null) {
      const isUp = status.total_pnl >= 0;
      items.push({
        id: 'pnl',
        type: isUp ? 'success' : 'error',
        message: `盈亏 ${isUp ? '+' : ''}${fmtMoney(status.total_pnl)}`,
      });
    }

    // 4. 加载状态
    if (statusLoading || posLoading) {
      items.push({ id: 'loading', type: 'progress', message: '加载中...' });
    }

    // 5. 系统进度（因子计算等）
    const activeProg = Object.values(systemProgress).filter((p) => p.visible && p.percent < 100);
    activeProg.slice(0, 2).forEach((p) => {
      items.push({ id: p.id, type: 'progress', message: `${p.message} ${Math.round(p.percent)}%` });
    });

    // 6. 系统通知（toasts）补充在后面
    notifications.slice(0, 2).forEach((n) => {
      items.push({ id: n.id, type: (n.type || 'info') as 'progress' | 'success' | 'warning' | 'error' | 'info', message: n.message.slice(0, 20) });
    });

    return items;
  }, [wsStatus, positions, status, statusLoading, posLoading, systemProgress, notifications, fmtMoney]);

  // 通知面板状态
  const [notifPanelOpen, setNotifPanelOpen] = useState(false);
  const [notifFilter, setNotifFilter] = useState<NotifFilter>('all');

  // 系统通知（合并为通知面板数据源，systemProgress 已在 line 54 声明）
  const systemNotifs = useAppStore((s) => s.notifications);
  const markNotificationRead = useAppStore((s) => s.markNotificationRead);
  const clearNotifications = useAppStore((s) => s.clearNotifications);

  /** 通知面板用的合并列表（notifications + 进行中的进度项） */
  const panelItems = useMemo<Array<{
    id: string;
    type: NotifFilter;
    title: string;
    message: string;
    timestamp: number;
    read: boolean;
    percent?: number;   // 进度类通知有此字段
    detail?: SystemProgressDetail;
  }>>(() => {
    // 1. 普通通知
    const items = systemNotifs.map((n) => ({
      id: n.id,
      type: n.type as NotifFilter,
      title: n.title,
      message: n.message,
      timestamp: n.timestamp,
      read: n.read,
      percent: undefined as number | undefined,
      detail: undefined as SystemProgressDetail | undefined,
    }));

    // 2. 进行中的进度项（合并进通知列表）
    Object.values(systemProgress).forEach((p) => {
      if (!p.visible) return;
      items.push({
        id: `prog_${p.id}`,
        type: p.percent >= 100 ? 'success' : 'progress',
        title: p.message,
        message: `${Math.round(p.percent)}%${p.detail?.code ? ` · ${p.detail.code}` : ''}`,
        timestamp: Date.now(),
        read: p.percent >= 100,  // 完成的自动标为已读
        percent: Math.round(p.percent),
        detail: p.detail,
      });
    });

    // 按时间戳降序
    return items.sort((a, b) => b.timestamp - a.timestamp);
  }, [systemNotifs, systemProgress]);

  // 通知面板：按分类筛选
  const filteredNotifs = useMemo(() => {
    if (notifFilter === 'all') return panelItems;
    return panelItems.filter((n) => n.type === notifFilter);
  }, [panelItems, notifFilter]);

  // 分类统计（含进度项）
  const notifCounts = useMemo(() => {
    const counts: Record<NotifFilter, number> = { all: panelItems.length, success: 0, warning: 0, error: 0, info: 0, progress: 0 };
    panelItems.forEach((n) => { if (n.type in counts) counts[n.type as NotifFilter]++; });
    return counts;
  }, [panelItems]);

  // 当前时间（每秒更新）
  const [now, setNow] = useState(new Date());
  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(timer);
  }, []);

  // 格式化时间 HH:MM:SS
  const timeStr = useMemo(() => {
    return now.toLocaleTimeString('zh-CN', { hour12: false });
  }, [now]);

  // 日期字符串
  const dateStr = useMemo(() => {
    return now.toLocaleDateString('zh-CN', { month: 'short', day: 'numeric' }).replace(/\s/g, '');
  }, [now]);

  return (
    <header
      className={cn(
        'flex h-topbar items-center justify-between gap-3 border-b border-border',
        'bg-surface px-4',
      )}
    >
      {/* ===== 左侧：Logo + 品牌 ===== */}
      <Link to="/market-data" className="flex shrink-0 items-center gap-2.5">
        {/* Logo 图标 */}
        <div className="flex h-7 w-7 items-center justify-center rounded-md bg-gradient-to-br from-accent to-accent-light text-white shadow-sm">
          <span className="text-sm font-bold" style={{ fontFamily: 'Orbitron, monospace' }}>λ</span>
        </div>
        {/* 标题 */}
        <div className="flex items-baseline gap-1.5">
          <span
            className="font-display text-sm font-semibold tracking-wide text-text-primary"
            style={{ fontFamily: 'Orbitron, monospace' }}
          >
            lianghua
          </span>
          <span className="rounded bg-surface-3 px-1.5 py-0.5 font-mono text-[9px] text-text-tertiary">
            v{theme === 'v3-dark' ? '3.x' : '5.0'}
          </span>
        </div>
      </Link>

      {/* ===== 中间：系统状态组 ===== */}
      <div className="flex min-w-0 flex-1 items-center justify-center gap-3">
        {/* 行情连接状态 */}
        <StatusDot
          label="行情"
          statusText={
            wsStatus === 'connected'
              ? '运行中'
              : wsStatus === 'connecting'
                ? '连接中'
                : '离线'
          }
          connected={wsStatus === 'connected'}
          connecting={wsStatus === 'connecting'}
        />

        {/* 分隔线 */}
        <div className="h-4 w-px bg-border" />

        {/* WS 状态 */}
        <div className="flex items-center gap-1.5">
          <Activity className="h-3 w-3 text-text-tertiary" />
          <span className="font-mono text-[11px] text-text-secondary">WebSocket</span>
          <span className={cn(
            'font-mono text-[11px] font-medium',
            wsStatus === 'connected' && 'color-up',
            wsStatus === 'connecting' && 'text-yellow-500',
            wsStatus === 'disconnected' && 'color-down',
          )}>
            {wsStatus === 'connected' ? '已连接' : wsStatus === 'connecting' ? '连接中' : '离线'}
          </span>
        </div>

        {/* 分隔线 */}
        <div className="h-4 w-px bg-border" />

        {/* 时间 */}
        <div className="flex items-center gap-1.5">
          <Clock className="h-3 w-3 text-accent" />
          <span className="font-mono text-[11px] text-text-primary tabular-nums">{timeStr}</span>
          <span className="font-mono text-[10px] text-text-tertiary">{dateStr}</span>
        </div>

        {/* 分隔线 */}
        <div className="h-4 w-px bg-border" />

        {/* 内存 */}
        <div className="flex items-center gap-1.5">
          <Cpu className="h-3 w-3 text-text-tertiary" />
          <span className="font-mono text-[11px] text-text-secondary">Memory</span>
          <span className="font-mono text-[11px] text-text-primary tabular-nums">12.38MB</span>
          <span className="text-[10px] text-text-tertiary">·</span>
          <span className="font-mono text-[11px] text-accent tabular-nums">已压缩</span>
        </div>

        {/* 分隔线 */}
        <div className="h-4 w-px bg-border" />

        {/* 主题切换按钮 */}
        <button
          type="button"
          onClick={toggleTheme}
          className={cn(
            'flex h-auto items-center gap-1 rounded border px-2 py-1 transition-colors',
            'border-border bg-surface-2 text-[10px] text-text-secondary',
            'hover:border-accent/30 hover:bg-surface-3 hover:text-text-primary',
          )}
          title={`当前: ${theme}，点击切换`}
        >
          {theme === 'v3-dark' && (
            <>
              <span className="w-2 h-2 rounded-full bg-blue-500" />
              V3
            </>
          )}
          {theme === 'v5-dark' && (
            <>
              <span className="w-2 h-2 rounded-full bg-yellow-600" />
              V5
            </>
          )}
          {theme === 'light' && (
            <>
              <Sun className="h-2.5 w-2.5" />
              Light
            </>
          )}
        </button>
      </div>

      {/* ===== 右侧：通知滚动条 + 按钮 ===== */}
      <div className="flex shrink-0 items-center gap-2">
        {/* 通知滚动条（接入真实业务数据） */}
        <NotificationMarquee notifications={businessNotifs.slice(0, 6)} />

        {/* 通知按钮（点击弹出面板） */}
        <div className="relative">
          <button
            type="button"
            onClick={() => setNotifPanelOpen((v) => !v)}
            className={cn(
              'relative flex shrink-0 items-center gap-1.5 rounded border border-border bg-surface-2 px-2.5 py-1',
              'font-mono text-[11px] text-text-secondary transition-colors',
              'hover:border-accent/40 hover:bg-accent/10 hover:text-accent',
              notifPanelOpen && 'border-accent/50 bg-accent/10 text-accent',
            )}
            aria-label="通知"
          >
            <Bell className="h-3 w-3" />
            <span>通知</span>
            {unreadCount > 0 && (
              <Badge
                variant="destructive"
                className="flex h-4 min-w-4 items-center justify-center px-1 text-[9px]"
              >
                {unreadCount > 99 ? '99+' : unreadCount}
              </Badge>
            )}
          </button>

          {/* ===== 通知弹出面板 ===== */}
          {notifPanelOpen && (
            <>
              {/* 遮罩：点击外部关闭 */}
              <div className="fixed inset-0 z-[60]" onClick={() => setNotifPanelOpen(false)} />
              {/* 面板 */}
              <div className="absolute top-full right-0 z-[61] mt-1 w-[22rem] overflow-hidden rounded-md border border-border bg-surface-1 shadow-xl shadow-black/30 animate-in fade-in slide-in-from-top-2 duration-150">
                {/* 头部：分类Tab + 操作 */}
                <div className="flex items-center justify-between border-b border-border px-2 py-1.5 bg-surface-2/60">
                  <div className="flex items-center gap-0.5 overflow-x-auto no-scrollbar">
                    {(([
                      { k: 'all' as NotifFilter, l: `全部(${notifCounts.all})` },
                      { k: 'success' as NotifFilter, l: `完成(${notifCounts.success})` },
                      { k: 'warning' as NotifFilter, l: `警告(${notifCounts.warning})` },
                      { k: 'error' as NotifFilter, l: `错误(${notifCounts.error})` },
                      { k: 'info' as NotifFilter, l: `信息(${notifCounts.info})` },
                    ] as Array<{ k: NotifFilter; l: string }>)).map((tab) => (
                      <button key={tab.k} type="button" onClick={() => setNotifFilter(tab.k)}
                        className={cn('shrink-0 rounded px-1.5 py-0.5 text-[9px] font-medium transition-colors whitespace-nowrap',
                          notifFilter === tab.k ? 'bg-accent/15 text-accent' : 'text-text-secondary hover:text-text-primary')}
                      >{tab.l}</button>
                    ))}
                  </div>
                  <button type="button" onClick={() => clearNotifications()}
                    className="shrink-0 ml-1 p-0.5 rounded text-text-tertiary hover:text-down hover:bg-surface-3 transition-colors"
                    title="清空全部">
                    <X className="h-3 w-3" />
                  </button>
                </div>

                {/* 内容区 */}
                <div className="max-h-[28rem] overflow-y-auto scrollbar-thin">
                  {filteredNotifs.length === 0 ? (
                    <div className="py-8 text-center">
                      <Bell className="mx-auto h-6 w-6 text-text-tertiary/40 mb-2" />
                      <p className="text-[10px] text-text-tertiary">暂无{notifFilter !== 'all' ? (notifFilter === 'success' ? '完成' : notifFilter === 'error' ? '错误' : notifFilter === 'warning' ? '警告' : '信息') : ''}通知</p>
                    </div>
                  ) : (
                    <>
                      {/* 快捷操作栏 */}
                      <div className="flex items-center justify-end gap-1 border-b border-border/30 px-2 py-1">
                        <button type="button" onClick={() => filteredNotifs.forEach((n) => markNotificationRead(n.id))}
                          className="flex items-center gap-0.5 rounded px-1.5 py-0.5 text-[9px] text-text-tertiary hover:text-text-primary hover:bg-surface-3 transition-colors"
                          title="标记全部已读">
                          <CheckCheck className="h-2.5 w-2.5" />全读
                        </button>
                      </div>
                      {/* 列表 */}
                      <ul className="divide-y divide-border/30">
                        {filteredNotifs.map((n) => {
                          const iconMap: Record<string, React.ReactNode> = {
                            success: <CheckCircle className="h-3 w-3 shrink-0" />,
                            warning: <AlertCircle className="h-3 w-3 shrink-0 text-yellow-500" />,
                            error: <AlertCircle className="h-3 w-3 shrink-0 text-red-400" />,
                            info: <Info className="h-3 w-3 shrink-0" />,
                            progress: <Loader2 className="h-3 w-3 shrink-0 animate-spin text-blue-400" />,
                            default: <Bell className="h-3 w-3 shrink-0" />,
                          };
                          const colorMap: Record<string, string> = {
                            success: 'text-market-up',
                            warning: 'text-yellow-500',
                            error: 'text-red-400',
                            info: 'text-blue-400',
                            progress: 'text-blue-400',
                            default: 'text-text-secondary',
                          };
                          const pct = n.percent ?? null;
                          return (
                            <li key={n.id}
                              onClick={() => markNotificationRead(n.id)}
                              className={cn('cursor-pointer px-3 py-2.5 transition-colors hover:bg-surface-2/30', !n.read && 'bg-accent/[0.03]')}
                            >
                              <div className="flex items-start gap-2">
                                <span className={cn(colorMap[n.type] || colorMap.default, 'mt-0.5')}>{iconMap[n.type] || iconMap.default}</span>
                                <div className="min-w-0 flex-1">
                                  <div className="flex items-center justify-between gap-2">
                                    <span className={cn('text-[11px] font-medium truncate', colorMap[n.type] || colorMap.default)}>{n.title}</span>
                                    {!n.read && <span className="shrink-0 h-1.5 w-1.5 rounded-full bg-accent" />}
                                  </div>
                                  <p className="mt-0.5 text-[10px] text-text-secondary line-clamp-2">{n.message}</p>
                                  {/* 进度条（进度类通知） */}
                                  {pct !== null && (
                                    <div className="mt-1.5">
                                      <div className="h-1.5 w-full rounded-full bg-surface-3 overflow-hidden">
                                        <div
                                          className={cn(
                                            'h-full rounded-full transition-all duration-500',
                                            pct >= 100 && 'bg-market-up',
                                            pct < 100 && pct >= 60 && 'bg-blue-400',
                                            pct < 60 && pct >= 30 && 'bg-yellow-500',
                                            pct < 30 && 'bg-red-400',
                                          )}
                                          style={{ width: `${Math.min(100, Math.max(0, pct))}%` }}
                                        />
                                      </div>
                                      <span className="mt-0.5 block text-[8px] text-text-tertiary font-mono tabular-nums text-right">{pct}%</span>
                                    </div>
                                  )}
                                  {pct === null && (
                                    <span className="mt-1 block text-[8px] text-text-tertiary font-mono tabular-nums">
                                      {new Date(n.timestamp).toLocaleString('zh-CN')}
                                    </span>
                                  )}
                                </div>
                              </div>
                            </li>
                          );
                        })}
                      </ul>
                    </>
                  )}
                </div>

                {/* 底部：业务数据摘要 */}
                {(positions?.length ?? 0) > 0 && (
                  <div className="border-t border-border px-3 py-2 bg-surface-2/40 space-y-1">
                    <p className="text-[9px] font-semibold text-text-tertiary uppercase tracking-wider">实时概览</p>
                    <div className="grid grid-cols-2 gap-x-4 gap-y-1">
                      <div className="flex items-center gap-1.5"><Wallet className="h-2.5 w-2.5 text-accent" /><span className="text-[9px] text-text-secondary">{positions!.length}只持仓</span></div>
                      <div className="flex items-center gap-1.5"><TrendingUp className="h-2.5 w-2.5 text-market-up" /><span className="text-[9px] text-text-secondary">{fmtMoney(status?.market_value)}</span></div>
                      {status?.total_pnl != null && (
                        <div className={`col-span-2 flex items-center gap-1.5 ${status.total_pnl >= 0 ? 'text-market-up' : 'text-market-down'}`}>
                          {status.total_pnl >= 0 ? <TrendingUp className="h-2.5 w-2.5" /> : <AlertCircle className="h-2.5 w-2.5" />}
                          <span className="text-[9px]">累计盈亏 {status.total_pnl >= 0 ? '+' : ''}{fmtMoney(status.total_pnl)}</span>
                        </div>
                      )}
                    </div>
                  </div>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </header>
  );
}

/* ============================================================
   子组件：状态圆点
   ============================================================ */
interface StatusDotProps {
  label: string;
  statusText: string;
  connected: boolean;
  connecting?: boolean;
}

const StatusDot: React.FC<StatusDotProps> = ({ label, statusText, connected, connecting }) => (
  <div className="flex items-center gap-1.5">
    <span
      className={cn(
        'h-1.5 w-1.5 rounded-full',
        connected && 'bg-market-up animate-pulse',
        connecting && 'bg-yellow-500 animate-pulse',
        !connecting && !connected && 'bg-market-down',
      )}
      style={
        connecting || connected
          ? { boxShadow: connecting ? '0 0 6px rgba(234,179,8,0.5)' : '0 0 6px rgba(34,197,94,0.5)' }
          : undefined
      }
    />
    <span className="font-mono text-[11px] text-text-secondary">{label}</span>
    <span
      className={cn(
        'font-mono text-[11px] font-medium tabular-nums',
        connected && 'text-market-up',
        connecting && 'text-yellow-500',
        !connecting && !connected && 'text-market-down',
      )}
    >
      {statusText}
    </span>
  </div>
);

/* ============================================================
   子组件：通知滚动条（Marquee）
   ============================================================ */
interface NotificationItemData {
  id?: string;
  type?: 'progress' | 'success' | 'warning' | 'error' | 'info';
  message: string;
  detail?: string;
  timestamp?: string;
}

interface MarqueeProps {
  notifications: NotificationItemData[];
}

const NotificationMarquee: React.FC<MarqueeProps> = ({ notifications }) => {
  // businessNotifs 保证至少有 WS 状态项，这里做防御性处理
  const displayItems = notifications.length > 0
    ? notifications
    : [{ message: 'QuantTerminal Pro', type: 'info' as const }];

  /** 获取通知图标和样式 */
  const getNotifMeta = (type?: string) => {
    switch (type) {
      case 'progress':
        return { icon: <Loader2 className="h-3 w-3" />, color: '#60A5FA', bg: 'rgba(96,165,250,0.15)', label: '进行中' };
      case 'success':
        return { icon: <CheckCircle className="h-3 w-3" />, color: '#34D399', bg: 'rgba(52,211,153,0.12)', label: '完成' };
      case 'warning':
        return { icon: <AlertCircle className="h-3 w-3" />, color: '#FBBF24', bg: 'rgba(251,191,36,0.12)', label: '警告' };
      case 'error':
        return { icon: <AlertCircle className="h-3 w-3" />, color: '#F87171', bg: 'rgba(248,113,113,0.12)', label: '错误' };
      default:
        return { icon: <Info className="h-3 w-3" />, color: '#94A3B8', bg: 'rgba(148,163,184,0.12)', label: '信息' };
    }
  };

  return (
    <div className="notif-marquee-container flex min-w-0 max-w-[420px] h-[26px] overflow-hidden rounded-sm border border-accent/15 bg-accent/[0.06] relative items-center px-2.5">
      {/* 左侧图标 */}
      <div className="shrink-0 flex h-4 w-4 items-center justify-center rounded-full bg-accent mr-2">
        <Bell className="h-2.5 w-2.5 text-black font-bold" />
      </div>

      {/* 滚动内容区 */}
      <div className="notif-marquee-track flex-1 overflow-hidden relative h-full flex items-center">
        <div className="notif-marquee-inner flex gap-10 whitespace-nowrap animate-marquee hover:[animation-play-state:paused]">
          {/* 第一份（用于无缝循环） */}
          {[...displayItems, ...displayItems].map((item, i) => {
            const meta = getNotifMeta(item.type);
            return (
              <div key={`${item.message}-${i}`} className="notif-marquee-item inline-flex items-center gap-1.5 font-mono text-[11px] text-text-secondary px-1">
                <span
                  className="notif-type inline-flex items-center justify-center rounded px-1 py-px text-[9px] font-semibold"
                  style={{ backgroundColor: meta.bg, color: meta.color }}
                >
                  {meta.label}
                </span>
                <span>{item.message}</span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
};

// 注册 marquee 动画（通过 style 注入或 CSS 文件）
// 这里我们直接在组件中使用 Tailwind 的 animate-marquee 类
// 需要在 tailwind.config.ts 中添加 marquee 动画定义

export default TopBar;
