/**
 * SmartContextPanel — portfolio 领域 V5 面板（完整功能版）
 *
 * V5 布局（300px 窄面板 + 双Tab）：
 *   ┌──────────────────────────────┐
 *   │ 💼 投资组合  [实时]      [+] │
 *   ├──────────────────────────────┤
 *   │ [持仓明细] [交易记录]        │
 *   ├──────────────────────────────┤
 *   │ Tab 内容（可滚动）           │
 *   └──────────────────────────────┘
 *
 * 功能清单：
 *   Tab 1 持仓明细：资产概览 + 持仓列表(点击切换K线) + 盈亏统计(总览+个股+操作) + 快速下单
 *   Tab 2 交易记录：筛选(5类型) + 周期(5含全部) + 同步 + 表格(高度+100%, 6列排序)
 *
 * API 接入：
 *   usePortfolioStatus → GET /api/v1/portfolio/status
 *   usePositions → GET /api/v1/portfolio/positions
 *   useTrades → GET /api/v1/portfolio/trades
 *   useTradesSummary → GET /api/v1/portfolio/trades/summary
 *   useSubmitOrder → POST /api/v1/portfolio/order
 *   useSyncStatements → POST /api/v1/portfolio/sync
 */

import type { SmartContextProps } from '@shared/config/smartContextRegistry';
import { useGlobalStore } from '@shared/store/useGlobalStore';
import { useAppStore, type SystemProgressItem } from '@shared/store/useAppStore';
import { cn } from '@shared/utils/cn';
import {
  Wallet,
  Loader2,
  RefreshCcw,
  ArrowUpDown,
  CheckCircle,
  AlertCircle,
  Activity,
  Bell,
  X,
  TrendingUp,
  CheckCheck,
} from 'lucide-react';
import { useMemo, useState, useCallback } from 'react';
import { useGetHealthSnapshotApiV1DataHealthHealthGet, useGetAlertsApiV1DataHealthAlertsGet } from '@infrastructure/api/generated/lianghuaQuantAPI';
import {
  usePositions,
  usePortfolioStatus,
  useTrades,
  useTradesSummary,
  useSubmitOrder,
  useSyncStatements,
} from '../hooks';

/* ============================================================
   主组件
   ============================================================ */
type PTab = 'holdings' | 'trades';

/** 交易记录排序字段 */
type TradeSortField = 'date' | 'stock' | 'side' | 'shares' | 'price' | 'amount';

/** 持仓排序字段 */
type PositionSortField = 'name' | 'shares' | 'pnlPct' | 'pnlAmt';

export const SmartContextPanel: React.FC<SmartContextProps> = ({ symbol }) => {
  const [activeTab, setActiveTab] = useState<PTab>('holdings');
  const setCurrentSymbol = useGlobalStore((s) => s.setCurrentSymbol);

  // ---- 数据层 ----
  const { data: status, isLoading: statusLoading } = usePortfolioStatus();
  const { data: positions, isLoading: posLoading } = usePositions();
  const { data: trades, isLoading: tradesLoading } = useTrades({ limit: 500 });
  const { data: tradesSummary } = useTradesSummary();
  const submitMut = useSubmitOrder();
  const syncMut = useSyncStatements();

  // ---- 格式化函数（必须在 useMemo 之前定义，避免 TDZ 错误） ----
  const fmtMoney = useCallback((v?: number) => {
    if (v == null || !Number.isFinite(v)) return '¥0';
    if (Math.abs(v) >= 10000) return `¥${(v / 10000).toFixed(2)}万`;
    return `¥${Math.abs(v).toLocaleString('zh-CN', { maximumFractionDigits: 0 })}`;
  }, []);

  const fmtPct = (v?: number): string => {
    if (v == null || !Number.isFinite(v)) return '0.00%';
    return `${v >= 0 ? '+' : ''}${v.toFixed(2)}%`;
  };

  // ---- 全局通知队列（真实业务数据驱动） ----
  const wsStatus = useAppStore((s) => s.wsStatus);
  const systemProgress = useAppStore((s) => s.systemProgress);
  const systemNotifs = useAppStore((s) => s.notifications);
  const unreadCount = useAppStore((s) => s.unreadCount());
  const markNotificationRead = useAppStore((s) => s.markNotificationRead);

  // 详情面板状态（必须在 health API 之前声明，因为 API refetchInterval 引用它们）
  const [detailOpen, setDetailOpen] = useState(false);
  const [detailTab, setDetailTab] = useState<'progress' | 'health' | 'notification'>('progress');

  // 健康度 API（供详情面板使用，根据 detailOpen/detailTab 动态调整轮询频率）
  const { data: healthSnapshotRaw } = useGetHealthSnapshotApiV1DataHealthHealthGet<Record<string, unknown>>({
    query: { refetchInterval: detailOpen && detailTab === 'health' ? 5000 : 30000, retry: false },
  });
  const { data: healthAlertsRaw } = useGetAlertsApiV1DataHealthAlertsGet<Record<string, unknown>>(
    { limit: 10 },
    { query: { refetchInterval: 15000, retry: false } },
  );
  const healthSnapshot = healthSnapshotRaw as { health_score?: number; metrics?: Record<string, { value?: number; threshold?: number; healthy?: boolean }> } | undefined;
  const healthAlerts = healthAlertsRaw as { alerts?: Array<{ level?: string; message?: string }>; count?: number } | undefined;

  // ---- 格式化（必须在 notifQueue 之前声明，否则 useMemo 闭包内访问会触发 TDZ） ----
  const fmtMoney = useCallback((v?: number) => {
    if (v == null || !Number.isFinite(v)) return '¥0';
    if (Math.abs(v) >= 10000) return `¥${(v / 10000).toFixed(2)}万`;
    return `¥${Math.abs(v).toLocaleString('zh-CN', { maximumFractionDigits: 0 })}`;
  }, []);

  const fmtPct = (v?: number): string => {
    if (v == null || !Number.isFinite(v)) return '0.00%';
    return `${v >= 0 ? '+' : ''}${v.toFixed(2)}%`;
  };

  /** 构建通知队列（真实数据：WS状态+API状态+业务数据+操作反馈） */
  const notifQueue = useMemo(() => {
    const items: Array<{
      key: string; label: string; subLabel?: string;
      type: 'success' | 'warning' | 'error' | 'info' | 'progress';
      icon: React.ReactNode;
      onClick?: () => void;
    }> = [];

    // 1. WS 连接状态（可点击展开详情）
    const wsItem = wsStatus === 'connected'
      ? { key: 'ws', label: '系统就绪', type: 'success' as const, icon: <CheckCircle className="h-2.5 w-2.5" /> }
      : wsStatus === 'connecting'
        ? { key: 'ws', label: '连接中...', type: 'progress' as const, icon: <Loader2 className="h-2.5 w-2.5 animate-spin" /> }
        : { key: 'ws', label: '已离线', type: 'error' as const, icon: <AlertCircle className="h-2.5 w-2.5" /> };
    items.push({ ...wsItem, onClick: () => { setDetailTab('health'); setDetailOpen(true); } });

    // 2. 持仓数据（真实业务数据！）
    if (positions && positions.length > 0) {
      items.push({
        key: 'positions',
        label: `${positions.length}只持仓`,
        subLabel: fmtMoney(status?.market_value),
        type: 'info',
        icon: <Wallet className="h-2.5 w-2.5" />,
        onClick: () => { setDetailTab('notification'); setDetailOpen(true); },
      });
    }

    // 3. 累计盈亏（真实数据，来自 PortfolioStatus.total_pnl）
    if (status?.total_pnl != null) {
      const isUp = status.total_pnl >= 0;
      items.push({
        key: 'pnl',
        label: `${isUp ? '+' : ''}${fmtMoney(status.total_pnl)}`,
        subLabel: status?.total_value ? `总值${fmtMoney(status.total_value)}` : undefined,
        type: isUp ? 'success' : 'error',
        icon: isUp ? <TrendingUp className="h-2.5 w-2.5" /> : <AlertCircle className="h-2.5 w-2.5" />,
      });
    }

    // 4. 数据加载状态
    if (statusLoading || posLoading || tradesLoading) {
      items.push({
        key: 'loading',
        label: '加载中...',
        type: 'progress',
        icon: <Loader2 className="h-2.5 w-2.5 animate-spin" />,
      });
    }

    // 5. 同步操作反馈
    if (syncMut.isPending) {
      items.push({ key: 'sync', label: '同步中...', type: 'progress', icon: <Loader2 className="h-2.5 w-2.5 animate-spin" /> });
    } else if (syncMut.isSuccess) {
      items.push({ key: 'sync', label: '同步完成', type: 'success', icon: <CheckCircle className="h-2.5 w-2.5" /> });
    } else if (syncMut.isError) {
      items.push({ key: 'sync', label: '同步失败', type: 'error', icon: <AlertCircle className="h-2.5 w-2.5" /> });
    }

    // 6. 订单提交反馈
    if (submitMut.isPending) {
      items.push({ key: 'order', label: '下单中...', type: 'progress', icon: <Loader2 className="h-2.5 w-2.5 animate-spin" /> });
    } else if (submitMut.isSuccess) {
      items.push({ key: 'order', label: '下单成功', type: 'success', icon: <CheckCircle className="h-2.5 w-2.5" /> });
    } else if (submitMut.isError) {
      items.push({ key: 'order', label: '下单失败', type: 'error', icon: <AlertCircle className="h-2.5 w-2.5" /> });
    }

    // 7. 系统进度（因子计算等，来自 useAppStore.systemProgress）
    const activeProgress = Object.values(systemProgress).filter((p) => p.visible && p.percent < 100);
    activeProgress.slice(0, 2).forEach((p) => {
      items.push({
        key: p.id,
        label: `${p.message} ${p.percent.toFixed(0)}%`,
        type: 'progress',
        icon: <Loader2 className="h-2.5 w-2.5 animate-spin" />,
        onClick: () => { setDetailTab('progress'); setDetailOpen(true); },
      });
    });

    // 8. 用户通知（最近1条摘要，点击看全部）
    if (systemNotifs.length > 0) {
      const n = systemNotifs[0];
      items.push({
        key: `notif-${n.id}`,
        label: n.title?.slice(0, 14) || '通知',
        subLabel: unreadCount > 0 ? `${unreadCount}条未读` : undefined,
        type: n.type,
        icon: n.type === 'error' ? <AlertCircle className="h-2.5 w-2.5" />
          : n.type === 'success' ? <CheckCircle className="h-2.5 w-2.5" />
          : <Bell className="h-2.5 w-2.5" />,
        onClick: () => { setDetailTab('notification'); setDetailOpen(true); },
      });
    }

    return items;
  }, [wsStatus, positions, status, statusLoading, posLoading, tradesLoading, syncMut, submitMut, systemProgress, systemNotifs, unreadCount]);

  /** 通知类型 → 样式映射 */
  const notifStyle = (type: string) => {
    switch (type) {
      case 'success': return { bg: 'bg-up/12 text-up border-up/20 cursor-pointer hover:bg-up/20', iconBg: 'bg-up/15 text-up' };
      case 'error': return { bg: 'bg-down/12 text-down border-down/20 cursor-pointer hover:bg-down/20', iconBg: 'bg-down/15 text-down' };
      case 'warning': return { bg: 'bg-warning/10 text-warning border-warning/20 cursor-pointer hover:bg-warning/20', iconBg: 'bg-warning/15 text-warning' };
      case 'progress': return { bg: 'bg-accent/10 text-accent border-accent/20', iconBg: 'bg-accent/15 text-accent' };
      default: return { bg: 'bg-surface-3 text-text-secondary border-border cursor-pointer hover:bg-surface-3/80', iconBg: 'bg-surface-3 text-text-tertiary' };
    }
  };
  const [orderCode, setOrderCode] = useState('');
  const [orderQty, setOrderQty] = useState(100);

  // ---- 筛选 ----
  const [filterType, setFilterType] = useState('all');
  const [tradePeriod, setTradePeriod] = useState('week');

  // ---- 交易记录排序 ----
  const [sortField, setSortField] = useState<TradeSortField>('date');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc');

  // ---- 持仓排序（表头可点击切换） ----
  const [posSortField, setPosSortField] = useState<PositionSortField>('pnlPct');
  const [posSortDir, setPosSortDir] = useState<'asc' | 'desc'>('desc');

  const togglePositionSort = (field: PositionSortField) => {
    if (posSortField === field) {
      setPosSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      setPosSortField(field);
      setPosSortDir('desc');
    }
  };

  // ---- 提交订单（接入真实API + 全局通知） ----
  const handleOrder = (side: 'buy' | 'sell') => {
    const code = orderCode.trim() || symbol;
    if (!code || orderQty <= 0) return;
    submitMut.mutate({ code, side, shares: orderQty, price: 0, order_type: 'market' }, {
      onSuccess: () => {
        useAppStore.getState().addNotification({
          type: 'success',
          title: `下单${side === 'buy' ? '买入' : '卖出'}成功`,
          message: `${code} × ${orderQty}股`,
        });
      },
      onError: () => {
        useAppStore.getState().addNotification({ type: 'error', title: '下单失败', message: `${code} ${side === 'buy' ? '买入' : '卖出'} ${orderQty}股` });
      },
    });
  };

  // ---- 点击持仓股切换K线 ----
  const handlePositionClick = (code: string) => {
    setCurrentSymbol(code);
  };

  // ---- 同步对账单（接入真实API + 全局通知） ----
  const handleSync = () => {
    syncMut.mutate(undefined, {
      onSuccess: () => {
        useAppStore.getState().addNotification({ type: 'success', title: '对账单同步完成', message: `同步时间: ${new Date().toLocaleTimeString('zh-CN')}` });
      },
      onError: () => {
        useAppStore.getState().addNotification({ type: 'error', title: '对账单同步失败', message: '请检查网络或数据源' });
      },
    });
  };

  // ---- 筛选后的交易记录（带排序） ----
  const filteredTrades = useMemo(() => {
    if (!trades) return [];
    let r = [...trades];
    // 类型筛选
    if (filterType === 'stock') r = r.filter((t) => !t.code?.startsWith('15'));
    else if (filterType === 'etf') r = r.filter((t) => t.code?.startsWith('15'));
    else if (filterType === 'buy') r = r.filter((t) => t.side === 'buy' || t.business_type?.includes('买'));
    else if (filterType === 'sell') r = r.filter((t) => t.side === 'sell' || t.business_type?.includes('卖'));
    // 时间截断（"全部"不限制数量）
    r = tradePeriod === 'all' ? r : r.slice(0, tradePeriod === 'week' ? 30 : tradePeriod === 'month' ? 100 : 300);
    // 排序
    r.sort((a, b) => {
      let cmp = 0;
      switch (sortField) {
        case 'date':
          cmp = (a.settle_date ?? '').localeCompare(b.settle_date ?? '');
          break;
        case 'stock':
          cmp = (a.name ?? a.code ?? '').localeCompare(b.name ?? b.code ?? '');
          break;
        case 'side': {
          const aSide = a.side === 'buy' || a.business_type?.includes('买') ? 1 : -1;
          const bSide = b.side === 'buy' || b.business_type?.includes('买') ? 1 : -1;
          cmp = aSide - bSide;
          break;
        }
        case 'shares':
          cmp = (a.shares ?? 0) - (b.shares ?? 0);
          break;
        case 'price':
          cmp = (a.price ?? 0) - (b.price ?? 0);
          break;
        case 'amount': {
          const aAmt = a.amount ?? (a.price ?? 0) * (a.shares ?? 0);
          const bAmt = b.amount ?? (b.price ?? 0) * (b.shares ?? 0);
          cmp = aAmt - bAmt;
          break;
        }
      }
      return sortDir === 'asc' ? cmp : -cmp;
    });
    return r;
  }, [trades, filterType, tradePeriod, sortField, sortDir]);

  // ---- 切换排序 ----
  const toggleSort = (field: TradeSortField) => {
    if (sortField === field) {
      setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortField(field);
      setSortDir('desc');
    }
  };

  // ---- 前端计算盈亏统计（tradesSummary 仅作参考，核心计算基于原始交易数据） ----
  const pnlStats = useMemo(() => {
    if (!trades || trades.length === 0) return null;

    const stockMap = new Map<string, { name: string; pnl: number; cost: number; revenue: number }>();
    trades.forEach((t) => {
      const key = t.code || 'unknown';
      if (!stockMap.has(key)) stockMap.set(key, { name: t.name || t.code || '', pnl: 0, cost: 0, revenue: 0 });
      const e = stockMap.get(key)!;
      const amt = t.amount ?? (t.price ?? 0) * (t.shares ?? 0);
      const isBuy = t.side === 'buy' || (t.business_type?.includes('买') && !t.business_type?.includes('卖'));
      if (isBuy) { e.cost += amt; } else { e.revenue += amt; }
    });

    let totalPnl = 0;
    let totalCost = 0;
    let totalRev = 0;
    let buyN = 0;
    let sellN = 0;
    let winN = 0;

    stockMap.forEach((v) => {
      totalPnl += v.revenue - v.cost;
      totalCost += v.cost;
      totalRev += v.revenue;
      if (v.revenue > v.cost) winN++;
    });

    trades.forEach((t) => {
      const isBuy = t.side === 'buy' || (t.business_type?.includes('买') && !t.business_type?.includes('卖'));
      if (isBuy) buyN++; else sellN++;
    });

    // 如果后端有 by_stock 汇总，合并补充名称
    const summaryStockMap = new Map<string, string>();
    tradesSummary?.by_stock?.forEach((s) => { summaryStockMap.set(s.code, s.name ?? s.code); });

    const byStock = Array.from(stockMap.entries())
      .map(([code, v]) => ({
        code,
        name: summaryStockMap.get(code) || v.name,
        pnl: v.revenue - v.cost,
        retPct: v.cost > 0 ? ((v.revenue - v.cost) / v.cost) * 100 : 0,
        pctOfTotal: Math.abs(totalPnl) > 0 ? Math.abs(v.revenue - v.cost) / Math.abs(totalPnl) * 100 : 0,
      }))
      .sort((a, b) => Math.abs(b.pnl) - Math.abs(a.pnl));

    return {
      totalPnl,
      returnRate: totalCost > 0 ? (totalPnl / totalCost) * 100 : 0,
      turnoverRate: totalCost > 0 ? ((totalCost + totalRev) / 2 / (status?.total_value || 1)) * 100 : 0,
      byStock,
      tradeCount: trades.length,
      buyCount: buyN,
      avgPosition: buyN > 0 ? totalCost / buyN : 0,
      tPlusCount: Math.min(buyN, sellN),
      successRate: sellN > 0 ? (winN / sellN) * 100 : 0,
    };
  }, [trades, status, tradesSummary]);

  // ---- 持仓列表（合并已实现盈亏 + 排序，依赖 pnlStats） ----
  const enrichedPositions = useMemo(() => {
    if (!positions) return [];
    // 构建 byStock 查找表（从交易盈亏统计中取已实现盈亏）
    const stockPnLMap = new Map<string, { pnl: number; retPct: number }>();
    pnlStats?.byStock?.forEach((s) => { stockPnLMap.set(s.code, { pnl: s.pnl, retPct: s.retPct }); });

    return [...positions]
      .map((pos) => {
        const realized = stockPnLMap.get(pos.code);
        return {
          ...pos,
          realizedPnl: realized?.pnl ?? 0,
          realizedRetPct: realized?.retPct ?? 0,
          totalPnl: (pos.unrealized_pnl ?? 0) + (realized?.pnl ?? 0),
        };
      })
      .sort((a, b) => {
        let cmp = 0;
        switch (posSortField) {
          case 'name': cmp = (a.name ?? a.code).localeCompare(b.name ?? b.code); break;
          case 'shares': cmp = (a.shares ?? 0) - (b.shares ?? 0); break;
          case 'pnlPct': cmp = (a.unrealized_pnl_pct ?? 0) - (b.unrealized_pnl_pct ?? 0); break;
          case 'pnlAmt': cmp = (a.unrealized_pnl ?? 0) - (b.unrealized_pnl ?? 0); break;
        }
        return posSortDir === 'asc' ? cmp : -cmp;
      });
  }, [positions, pnlStats, posSortField, posSortDir]);

  /* ========================
     TAB 定义
     ======================== */
  const tabs: Array<{ key: PTab; label: string }> = [
    { key: 'holdings', label: '持仓明细' },
    { key: 'trades', label: '交易记录' },
  ];

  /* ========================
     RENDER
     ======================== */
  return (
    <div className="flex h-full w-full flex-col overflow-hidden">
      {/* ===== 标题栏（全局通知队列 + 可点击展开详情） ===== */}
      <div className="shrink-0 flex items-center gap-2.5 border-b border-border px-3 py-1.5 bg-surface-2/50 relative">
        {/* 左侧：图标 + 标题 */}
        <div className="flex items-center gap-1.5 shrink-0">
          <Wallet className="h-3.5 w-3.5 text-accent" />
          <span className="text-[11px] font-semibold text-text-primary">投资组合</span>
          <span className="rounded bg-surface-3 border border-border px-1.5 py-px font-mono text-[8px] text-text-tertiary">实时</span>
        </div>

        {/* 中间：通知队列（水平滚动 pill 列表，可点击） */}
        <div className="flex-1 min-w-0 overflow-x-auto scrollbar-none">
          <div className="flex items-center gap-1.5">
            {notifQueue.map((item) => {
              const style = notifStyle(item.type);
              return (
                <button
                  key={item.key}
                  type="button"
                  onClick={() => item.onClick?.()}
                  title={item.subLabel || item.label}
                  className={cn(
                    'inline-flex items-center gap-1 rounded-full border px-1.5 py-0.5 whitespace-nowrap text-[9px] font-medium transition-colors',
                    style.bg,
                  )}
                >
                  <span className={cn('inline-flex h-3.5 w-3.5 items-center justify-center rounded-full', style.iconBg)}>
                    {item.icon}
                  </span>
                  {item.label}
                </button>
              );
            })}
            {notifQueue.length === 0 && (
              <span className="inline-flex items-center gap-1 rounded-full border border-border bg-surface-3 px-1.5 py-0.5 text-[9px] text-text-tertiary cursor-pointer hover:bg-surface-3/80"
                onClick={() => { setDetailTab('progress'); setDetailOpen(true); }}
              >
                <Activity className="h-2.5 w-2.5" />
                系统空闲
              </span>
            )}
          </div>
        </div>

        {/* 右侧：同步按钮 + 通知入口按钮 */}
        <div className="flex items-center gap-1 shrink-0">
          <button type="button" onClick={handleSync} disabled={syncMut.isPending}
            className="p-1 rounded text-text-tertiary hover:text-accent hover:bg-surface-3 transition-colors disabled:opacity-50"
            title="同步对账单">
            {syncMut.isPending ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCcw className="h-3.5 w-3.5" />}
          </button>
          <button type="button" onClick={() => { setDetailTab('notification'); setDetailOpen(true); }}
            className={cn('relative p-1 rounded text-text-tertiary hover:text-accent hover:bg-surface-3 transition-colors',
              unreadCount > 0 && 'text-accent')}
            title={`通知 (${unreadCount})`}>
            <Bell className="h-3.5 w-3.5" />
            {unreadCount > 0 && (
              <span className="absolute -top-0.5 -right-0.5 h-3 min-w-3 rounded-full bg-down text-[7px] font-bold text-white flex items-center justify-center px-0.5 leading-none">
                {unreadCount > 9 ? '9+' : unreadCount}
              </span>
            )}
          </button>
        </div>

        {/* ===== 详情弹出面板（三Tab：进度/健康度/通知） ===== */}
        {detailOpen && (
          <>
            {/* 背景遮罩 */}
            <div className="fixed inset-0 z-40" onClick={() => setDetailOpen(false)} />
            {/* 弹出面板 */}
            <div className="absolute top-full right-0 z-50 mt-1 w-[22rem] overflow-hidden rounded-md border border-border bg-surface-1 shadow-xl shadow-black/30 backdrop-blur-sm animate-in fade-in slide-in-from-top-2 duration-150">
              {/* 面板头部：Tab切换 + 关闭 */}
              <div className="flex items-center justify-between border-b border-border px-2.5 py-1.5 bg-surface-2/60">
                <div className="flex items-center gap-0.5">
                  {([
                    { k: 'progress' as const, l: '进度' },
                    { k: 'health' as const, l: '健康度' },
                    { k: 'notification' as const, l: `通知(${unreadCount})` },
                  ]).map((tab) => (
                    <button key={tab.k} type="button" onClick={() => setDetailTab(tab.k)}
                      className={cn('rounded px-2 py-1 text-[10px] font-medium transition-colors',
                        detailTab === tab.k ? 'bg-accent/15 text-accent' : 'text-text-secondary hover:text-text-primary')}
                    >{tab.l}</button>
                  ))}
                </div>
                <button type="button" onClick={() => setDetailOpen(false)}
                  className="p-0.5 rounded text-text-tertiary hover:text-text-primary hover:bg-surface-3 transition-colors">
                  <X className="h-3 w-3" />
                </button>
              </div>

              {/* Tab 内容 */}
              <div className="max-h-72 overflow-y-auto scrollbar-thin">
                {detailTab === 'progress' && <DetailProgressTab systemProgress={systemProgress} />}
                {detailTab === 'health' && <DetailHealthTab snapshot={healthSnapshot} alerts={healthAlerts} />}
                {detailTab === 'notification' && (
                  <DetailNotifTab
                    notifications={systemNotifs}
                    onMarkRead={(id) => markNotificationRead(id)}
                    onClearAll={() => useAppStore.getState().clearNotifications()}
                  />
                )}
              </div>
            </div>
          </>
        )}
      </div>

      {/* ===== Tab 切换栏 ===== */}
      <div className="shrink-0 flex border-b border-border px-3">
        {tabs.map((tab) => (
          <button
            key={tab.key}
            type="button"
            onClick={() => setActiveTab(tab.key)}
            className={cn(
              'relative px-3 py-2 text-[11px] font-medium transition-colors',
              activeTab === tab.key ? 'text-accent' : 'text-text-secondary hover:text-text-primary',
            )}
          >
            {tab.label}
            {activeTab === tab.key && <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-accent rounded-t" />}
          </button>
        ))}
      </div>

      {/* ===== Tab 内容区 ===== */}
      <div className="flex-1 overflow-y-auto p-3 space-y-3 min-h-0">
        {activeTab === 'holdings' && (
          <HoldingsTab
            symbol={symbol} status={status}
            positions={positions}
            enrichedPositions={enrichedPositions}
            loading={statusLoading || posLoading}
            fmtMoney={fmtMoney} fmtPct={fmtPct}
            orderCode={orderCode} setOrderCode={setOrderCode}
            orderQty={orderQty} setOrderQty={setOrderQty}
            onOrder={handleOrder} ordering={submitMut.isPending}
            onPositionClick={handlePositionClick}
            pnlStats={pnlStats}
            posSortField={posSortField} posSortDir={posSortDir} onTogglePosSort={togglePositionSort}
          />
        )}
        {activeTab === 'trades' && (
          <TradesTab
            trades={filteredTrades} loading={tradesLoading}
            filterType={filterType} setFilterType={setFilterType}
            period={tradePeriod} setPeriod={setTradePeriod}
            sortField={sortField} sortDir={sortDir} onToggleSort={toggleSort}
            onSync={handleSync} syncing={syncMut.isPending}
          />
        )}
      </div>
    </div>
  );
};

/* ============================================================
   Tab 1: 持仓明细（资产概览+持仓列表(含盈亏列+排序)+盈亏总览+操作分析+快速下单）
   ============================================================ */
interface EnrichedPosition {
  code: string; name?: string; shares: number; current_price?: number;
  unrealized_pnl_pct?: number; unrealized_pnl?: number; market_value?: number;
  realizedPnl: number; realizedRetPct: number; totalPnl: number;
}

interface PnlStatsData {
  totalPnl: number; returnRate: number; turnoverRate: number;
  byStock: Array<{ code: string; name: string; pnl: number; retPct: number; pctOfTotal: number }>;
  tradeCount: number; buyCount: number; avgPosition: number; tPlusCount: number; successRate: number;
}
interface HoldingsProps {
  symbol: string;
  status?: { total_value?: number; cash_available?: number; today_pnl?: number; market_value?: number };
  positions?: Array<{ code: string; name?: string; shares: number; current_price?: number; unrealized_pnl_pct?: number; unrealized_pnl?: number; market_value?: number }>;
  enrichedPositions: EnrichedPosition[];
  loading: boolean;
  fmtMoney: (v?: number) => string;
  fmtPct: (v?: number) => string;
  orderCode: string; setOrderCode: (v: string) => void;
  orderQty: number; setOrderQty: (v: number) => void;
  onOrder: (side: 'buy' | 'sell') => void;
  ordering: boolean;
  onPositionClick: (code: string) => void;
  pnlStats: PnlStatsData | null;
  posSortField: PositionSortField; posSortDir: 'asc' | 'desc'; onTogglePosSort: (f: PositionSortField) => void;
}

/** 持仓排序列配置 */
const positionSortColumns: Array<{ field: PositionSortField; label: string }> = [
  { field: 'name', label: '股票' },
  { field: 'shares', label: '数量' },
  { field: 'pnlPct', label: '盈亏%' },
  { field: 'pnlAmt', label: '盈亏额' },
];

const HoldingsTab: React.FC<HoldingsProps> = ({
  symbol, status, positions, enrichedPositions, loading, fmtMoney, fmtPct,
  orderCode, setOrderCode, orderQty, setOrderQty, onOrder, ordering,
  onPositionClick, pnlStats, posSortField, posSortDir, onTogglePosSort,
}) => (
  <div className="space-y-3">
    {/* ===== 合并区域：资产概览(紧凑顶栏) + 持仓列表(含盈亏列+可排序表头) ===== */}
    <section className="rounded-md border border-border bg-surface-1 overflow-hidden">
      {/* 资产概览 — 紧凑单行摘要（4列横排，与持仓融为一体） */}
      <div className="grid grid-cols-4 gap-px bg-border p-px border-b border-border">
        <div className="bg-surface-2/50 px-2 py-1.5 text-center">
          <div className="text-[8px] text-text-tertiary">总资产</div>
          <div className="font-mono text-[11px] font-bold text-text-primary leading-tight">{fmtMoney(status?.total_value)}</div>
        </div>
        <div className="bg-surface-2/50 px-2 py-1.5 text-center">
          <div className="text-[8px] text-text-tertiary">今日盈亏</div>
          <div className={cn('font-mono text-[11px] font-bold leading-tight', (status?.today_pnl ?? 0) >= 0 ? 'color-up' : 'color-down')}>
            {fmtMoney(status?.today_pnl)}
            {status?.today_pnl != null && status.total_value ? (
              <span className="text-[9px] ml-0.5">{fmtPct((status.today_pnl / status.total_value) * 100)}</span>
            ) : null}
          </div>
        </div>
        <div className="bg-surface-2/50 px-2 py-1.5 text-center">
          <div className="text-[8px] text-text-tertiary">市值</div>
          <div className="font-mono text-[11px] font-bold text-text-primary leading-tight">{fmtMoney(status?.market_value)}</div>
        </div>
        <div className="bg-surface-2/50 px-2 py-1.5 text-center">
          <div className="text-[8px] text-text-tertiary">可用现金</div>
          <div className="font-mono text-[11px] font-bold text-text-primary leading-tight">{fmtMoney(status?.cash_available)}</div>
        </div>
      </div>

      {/* 持仓列表 — 表头可点击切换排序 + 每行含盈亏%和盈亏额 */}
      <div className="px-2.5 py-2 bg-surface-2/30 flex items-center justify-between">
        <span className="text-[10px] font-semibold text-text-secondary uppercase tracking-wider">当前持仓</span>
        <span className="font-mono text-[9px] text-text-tertiary">{positions?.length ?? 0}</span>
      </div>

      {/* 排序表头 */}
      {!loading && positions && positions.length > 0 && (
        <div className="grid grid-cols-[1fr_48px_52px_60px] gap-1 px-2.5 py-1.5 bg-surface-2/50 text-[9px] font-semibold text-text-tertiary uppercase tracking-wider">
          {positionSortColumns.map((col) => (
            <button
              key={col.field}
              type="button"
              onClick={() => onTogglePosSort(col.field)}
              className={cn(
                'flex items-center gap-0.5 hover:text-text-secondary transition-colors cursor-pointer',
                col.field === 'name' ? 'text-left' : 'justify-end',
                posSortField === col.field && 'text-accent',
              )}
            >
              {col.label}
              {posSortField === col.field && (
                <ArrowUpDown className={cn('h-2.5 w-2.5', posSortDir === 'asc' ? 'rotate-180' : '')} />
              )}
            </button>
          ))}
        </div>
      )}

      {loading ? (
        <div className="flex items-center justify-center gap-2 py-8 text-text-secondary">
          <Loader2 className="h-3.5 w-3.5 animate-spin" /><span className="text-[10px]">加载中...</span>
        </div>
      ) : !positions?.length ? (
        <div className="py-8 text-center text-[10px] text-text-tertiary">暂无持仓</div>
      ) : (
        <ul className="divide-y divide-border/40 max-h-[27rem] overflow-y-auto">
          {enrichedPositions.map((pos) => {
            const up = (pos.unrealized_pnl ?? 0) >= 0;
            const totalUp = pos.totalPnl >= 0;
            return (
              <li
                key={pos.code}
                onClick={() => onPositionClick(pos.code)}
                className="group grid grid-cols-[1fr_48px_52px_60px] gap-1 px-2.5 py-2 items-center hover:bg-surface-2/50 transition-colors cursor-pointer"
                title={`点击查看 ${pos.name || pos.code} K线图`}
              >
                <span className="truncate text-[11px] font-medium text-text-primary group-hover:text-accent transition-colors min-w-0">{pos.name || pos.code}</span>
                <span className="font-mono text-[10px] text-text-secondary tabular-nums text-right">{pos.shares} 股</span>
                <span className={cn('font-mono text-[11px] font-bold tabular-nums text-right', up ? 'color-up' : 'color-down')}>
                  {up ? '+' : ''}{(pos.unrealized_pnl_pct ?? 0).toFixed(2)}%
                </span>
                <span className={cn('font-mono text-[10px] font-bold tabular-nums text-right', totalUp ? 'color-up' : 'color-down')}>
                  {totalUp ? '+' : ''}{fmtMoney(pos.totalPnl)}
                </span>
              </li>
            );
          })}
        </ul>
      )}
    </section>

    {/* ===== 盈亏总览（从原盈亏统计Tab搬入） ===== */}
    {pnlStats && (
      <section className="rounded-md border border-border bg-surface-1 overflow-hidden">
        <div className="grid grid-cols-3 gap-px bg-border p-px">
          <AssetMetric label="累计盈亏" value={fmtMoney(pnlStats.totalPnl)} subValue={fmtPct(pnlStats.returnRate / 100)} format={pnlStats.totalPnl >= 0 ? 'up' : 'down'} />
          <AssetMetric label="收益率" value={fmtPct(pnlStats.returnRate / 100)} format={pnlStats.returnRate >= 0 ? 'up' : 'down'} />
          <AssetMetric label="周转率" value={`${pnlStats.turnoverRate.toFixed(2)}%`} format="default" />
        </div>
      </section>
    )}

    {/* ===== 操作分析（从原盈亏统计Tab搬入） ===== */}
    {pnlStats && (
      <section className="rounded-md border border-border bg-surface-1 overflow-hidden">
        <div className="px-2.5 py-2 border-b border-border bg-surface-2/30">
          <span className="text-[10px] font-semibold text-text-secondary uppercase tracking-wider">操作分析</span>
        </div>
        <div className="grid grid-cols-2 gap-px bg-border p-px">
          <OpRow label="交易股票数" value={`${pnlStats.buyCount} 只`} />
          <OpRow label="平均仓位" value={`¥${pnlStats.avgPosition.toLocaleString('zh-CN', { maximumFractionDigits: 0 })}`} />
          <OpRow label="做T次数" value={`${pnlStats.tPlusCount} 次`} />
          <OpRow label="成功率" value={`${pnlStats.successRate.toFixed(0)}%`} format={pnlStats.successRate >= 50 ? 'up' : 'down'} />
          <OpRow label="周转率" value={`${pnlStats.turnoverRate.toFixed(2)}%`} />
          <OpRow label="总交易笔数" value={`${pnlStats.tradeCount} 笔`} />
        </div>
      </section>
    )}

    {/* 快速下单（接入真实API） */}
    <section className="rounded-md border border-border bg-surface-1 p-2.5 space-y-1.5">
      <div className="text-[10px] font-semibold text-text-secondary mb-1">快速下单</div>
      <label className="flex items-center gap-2">
        <span className="text-[9px] text-text-tertiary shrink-0">代码</span>
        <input type="text" value={orderCode} onChange={(e) => setOrderCode(e.target.value)}
          placeholder={symbol || '输入股票代码'}
          className="flex-1 h-7 rounded-sm border border-border bg-surface-2 px-2 text-[11px] text-text-primary placeholder:text-text-disabled outline-none focus:border-accent font-mono" />
      </label>
      <label className="flex items-center gap-2">
        <span className="text-[9px] text-text-tertiary shrink-0">数量</span>
        <input type="number" value={orderQty} onChange={(e) => setOrderQty(Number(e.target.value) || 0)}
          className="flex-1 h-7 rounded-sm border border-border bg-surface-2 px-2 text-[11px] text-text-primary outline-none focus:border-accent font-mono"
          min={1} step={100} />
      </label>
      <div className="flex gap-1.5">
        <button type="button" onClick={() => onOrder('buy')} disabled={ordering}
          className="flex-1 h-8 rounded-sm bg-up/15 text-up border border-up/25 text-[11px] font-bold hover:bg-up/25 disabled:opacity-50 transition-colors">
          {ordering ? <Loader2 className="h-3 w-3 animate-spin mx-auto" /> : '买入'}
        </button>
        <button type="button" onClick={() => onOrder('sell')} disabled={ordering}
          className="flex-1 h-8 rounded-sm bg-down/15 text-down border border-down/25 text-[11px] font-bold hover:bg-down/25 disabled:opacity-50 transition-colors">
          卖出
        </button>
      </div>
    </section>
  </div>
);

/* ============================================================
   资产指标卡片（复用）
   ============================================================ */
interface AssetMetricProps { label: string; value: string; subValue?: string; format: 'up' | 'down' | 'primary' | 'default' | 'accent'; }

const AssetMetric: React.FC<AssetMetricProps> = ({ label, value, subValue, format }) => (
  <div className="bg-surface-1 px-2 py-2">
    <div className="text-[9px] text-text-tertiary mb-0.5">{label}</div>
    <div className={cn('font-mono text-sm font-bold tabular-nums leading-tight',
      format === 'up' && 'color-up', format === 'down' && 'color-down',
      ['primary', 'accent', 'default'].includes(format) && 'text-text-primary',
    )}>{value}</div>
    {subValue && <div className={cn('font-mono text-[9px] tabular-nums mt-0.5',
      format === 'up' ? 'color-up' : format === 'down' ? 'color-down' : 'text-text-tertiary',
    )}>{subValue}</div>}
  </div>
);

/* ============================================================
   Tab 2: 交易记录（高度+100%, 6列排序）
   ============================================================ */
interface TradesProps {
  trades: Array<{ code?: string; name?: string; side?: string; business_type?: string; shares?: number; price?: number; amount?: number; commission?: number; settle_date?: string; timestamp?: string }>;
  loading: boolean;
  filterType: string; setFilterType: (v: string) => void;
  period: string; setPeriod: (v: string) => void;
  sortField: TradeSortField; sortDir: 'asc' | 'desc'; onToggleSort: (f: TradeSortField) => void;
  onSync: () => void; syncing: boolean;
}

const TradesTab: React.FC<TradesProps> = ({
  trades, loading, filterType, setFilterType, period, setPeriod,
  sortField, sortDir, onToggleSort, onSync, syncing,
}) => {
  const fmtDate = (v?: string): string => {
    if (!v) return '-';
    // 紧凑格式：显示 MM-DD 或 YYMMDD，适应窄面板
    if (v.length === 8) return `${v.slice(4, 6)}-${v.slice(6, 8)}`;
    if (v.length >= 10) return v.slice(5, 10); // "2026-04-25" → "04-25"
    return v.slice(0, 5);
  };

  const fTypes = [
    { k: 'all', l: '全部' }, { k: 'stock', l: '股票' }, { k: 'etf', l: 'ETF' },
    { k: 'buy', l: '仅买入' }, { k: 'sell', l: '仅卖出' },
  ];
  const periods = [
    { k: 'all', l: '全部' },
    { k: 'week', l: '近一周' }, { k: 'month', l: '本月' },
    { k: 'quarter', l: '本季' }, { k: 'year', l: '本年' },
  ];

  /** 排序列配置（优化列宽：进一步压缩固定列，确保股票名≥100px不遮挡） */
  const sortColumns: Array<{ field: TradeSortField; label: string; width: string }> = [
    { field: 'date', label: '日期', width: '40px' },
    { field: 'stock', label: '股票', width: 'min-w-0' },
    { field: 'side', label: '方向', width: '26px' },
    { field: 'shares', label: '数量', width: '38px' },
    { field: 'price', label: '价格', width: '48px' },
    { field: 'amount', label: '盈亏', width: '42px' },
  ];

  return (
    <div className="space-y-3">
      {/* 筛选行 */}
      <section className="flex flex-wrap items-center gap-2">
        <div className="flex rounded-sm border border-border overflow-hidden">
          {fTypes.map((f) => (
            <button key={f.k} type="button" onClick={() => setFilterType(f.k)}
              className={cn('px-2 py-1 text-[10px] font-medium transition-colors',
                filterType === f.k ? 'bg-accent/15 text-accent' : 'bg-surface-2 text-text-tertiary hover:text-text-secondary')}
            >{f.l}</button>
          ))}
        </div>
        <div className="flex rounded-sm border border-border overflow-hidden">
          {periods.map((p) => (
            <button key={p.k} type="button" onClick={() => setPeriod(p.k)}
              className={cn('px-2 py-1 text-[10px] font-medium transition-colors',
                period === p.k ? 'bg-accent/15 text-accent' : 'bg-surface-2 text-text-tertiary hover:text-text-secondary')}
            >{p.l}</button>
          ))}
        </div>
        <button type="button" onClick={onSync} disabled={syncing}
          className="ml-auto flex items-center gap-1 rounded-sm border border-accent/25 bg-accent/8 px-2 py-1 text-[10px] font-medium text-accent hover:bg-accent/15 disabled:opacity-50 transition-colors">
          {syncing ? <Loader2 className="h-3 w-3 animate-spin" /> : <RefreshCcw className="h-3 w-3" />}同步
        </button>
      </section>

      {/* 交易表格 — 高度+100%（max-h-64 → max-h-[500px]），支持排序 */}
      <section className="rounded-md border border-border bg-surface-1 overflow-hidden">
        <div className="px-2.5 py-2 border-b border-border bg-surface-2/30 flex items-center justify-between">
          <span className="text-[10px] font-semibold text-text-secondary uppercase tracking-wider">交易记录</span>
          <span className="font-mono text-[9px] text-text-tertiary">共 {trades.length} 条</span>
        </div>

        {loading ? (
          <div className="flex items-center justify-center gap-2 py-8 text-text-secondary"><Loader2 className="h-3.5 w-3.5 animate-spin" /><span className="text-[10px]">加载中...</span></div>
        ) : trades.length === 0 ? (
          <div className="py-8 text-center text-[10px] text-text-tertiary">
            {filterType !== 'all' ? '无匹配记录' : '暂无成交记录，点击同步导入对账单'}
          </div>
        ) : (
          <>
            {/* 表头（可点击排序） */}
            <div className={cn(
              'grid gap-1 px-2.5 py-1.5 bg-surface-2/50 text-[9px] font-semibold text-text-tertiary uppercase tracking-wider',
              'grid-cols-[40px_1fr_26px_38px_48px_42px]'
            )}>
              {sortColumns.map((col) => (
                <button
                  key={col.field}
                  type="button"
                  onClick={() => onToggleSort(col.field)}
                  className="flex items-center gap-0.5 hover:text-text-secondary transition-colors cursor-pointer text-left"
                >
                  {col.label}
                  {sortField === col.field && (
                    <ArrowUpDown className={cn('h-2.5 w-2.5', sortDir === 'asc' ? 'rotate-180' : '')} />
                  )}
                </button>
              ))}
            </div>
            {/* 表体 — 高度从 max-h-[500px] 增加到 max-h-[750px]（+50%） */}
            <ul className="divide-y divide-border/40 max-h-[750px] overflow-y-auto">
              {trades.map((t, i) => {
                const isBuy = t.side === 'buy' || (t.business_type?.includes('买') && !t.business_type?.includes('卖'));
                const tradePnl = t.commission ? -(t.commission) : undefined;
                return (
                  <li key={`${t.code || 'x'}-${i}`} className="group grid grid-cols-[40px_1fr_26px_38px_48px_42px] gap-1 px-2.5 py-1.5 items-center hover:bg-surface-2/50 transition-colors">
                    <span className="font-mono text-[10px] text-text-tertiary tabular-nums shrink-0">{fmtDate(t.settle_date)}</span>
                    <span className="truncate text-[11px] font-medium text-text-primary min-w-0">{t.name || t.code}</span>
                    <span className={cn('rounded px-1 py-px text-[9px] font-bold text-center shrink-0', isBuy ? 'bg-up/12 text-up' : 'bg-down/12 text-down')}>
                      {isBuy ? '买' : '卖'}
                    </span>
                    <span className="font-mono text-[10px] text-text-secondary tabular-nums text-right shrink-0">{t.shares ?? '-'}</span>
                    <span className="font-mono text-[10px] text-text-primary tabular-nums text-right shrink-0">{t.price?.toFixed(2) ?? '-'}</span>
                    <span className={cn('font-mono text-[10px] font-bold tabular-nums text-right shrink-0', (tradePnl ?? 0) >= 0 ? 'color-up' : 'color-down')}>
                      {tradePnl != null ? (tradePnl >= 0 ? '+' : '') + tradePnl.toFixed(0) : '-'}
                    </span>
                  </li>
                );
              })}
            </ul>
          </>
        )}
      </section>
    </div>
  );
};

/* 操作分析指标 */
interface OpRowProps { label: string; value: string; format?: 'up' | 'down' | 'default'; }

const OpRow: React.FC<OpRowProps> = ({ label, value, format = 'default' }) => (
  <div className="bg-surface-1 px-2.5 py-2 flex items-center justify-between">
    <span className="text-[9px] text-text-tertiary">{label}</span>
    <span className={cn('font-mono text-[11px] font-bold tabular-nums',
      format === 'up' && 'color-up', format === 'down' && 'color-down', format === 'default' && 'text-text-primary',
    )}>{value}</span>
  </div>
);

/* ============================================================
   详情面板子组件：进度 / 健康度 / 通知
   ============================================================ */

/** 进度Tab — 显示系统进度（因子计算、数据加载等） */
function DetailProgressTab({ systemProgress }: { systemProgress: Record<string, SystemProgressItem> }) {
  const activeItems = useMemo(
    () => Object.values(systemProgress).filter((p) => p.visible && p.percent < 100),
    [systemProgress],
  );

  if (activeItems.length === 0) {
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
      {activeItems.map((item) => (
        <li key={item.id} className="space-y-1.5 px-3 py-2.5">
          <div className="flex items-center justify-between gap-2">
            <div className="flex min-w-0 items-center gap-1.5">
              <TrendingUp className="h-3 w-3 shrink-0 text-accent" />
              <span className="truncate font-mono text-[10px] font-medium text-text-primary">{item.detail?.code ?? item.id}</span>
            </div>
            <span className="shrink-0 font-mono text-[10px] tabular-nums text-accent">{item.percent.toFixed(0)}%</span>
          </div>
          <div className="h-1.5 overflow-hidden rounded-full bg-border">
            <div className="h-full rounded-full bg-accent transition-all" style={{ width: `${item.percent}%` }} />
          </div>
          {item.detail?.current_factor && (
            <div className="flex items-center gap-1 text-[10px]">
              <Loader2 className="h-2.5 w-2.5 animate-spin text-accent" />
              <span className="text-text-secondary">正在算：</span>
              <span className="font-mono text-text-primary">{item.detail.current_factor}</span>
            </div>
          )}
          {item.detail && (
            <div className="flex flex-wrap gap-1.5 text-[9px] text-text-tertiary">
              <span className="text-up">✓{item.detail.factors_done ?? 0}</span>已完成
              <span>·</span>
              <span>{(item.detail.factors_pending ?? []).length}</span>待算
            </div>
          )}
        </li>
      ))}
    </ul>
  );
}

/** 健康度Tab — 数据基础设施健康评分+指标+告警 */
function DetailHealthTab({
  snapshot, alerts,
}: {
  snapshot?: { health_score?: number; metrics?: Record<string, { value?: number; threshold?: number; healthy?: boolean }> };
  alerts?: { alerts?: Array<{ level?: string; message?: string }>; count?: number };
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
    <div className="space-y-0">
      {/* 健康度评分 */}
      <div className="border-b border-border/40 px-3 py-3">
        <div className="flex items-center justify-between">
          <span className="text-[10px] font-medium text-text-secondary">综合健康度</span>
          <span className={cn('font-mono text-lg font-bold',
            score != null && score >= 90 && 'color-up',
            score != null && score >= 70 && score < 90 && 'text-warning',
            score != null && score < 70 && 'color-down',
            score == null && 'text-text-tertiary',
          )}>{score != null ? `${Math.round(score)}` : '—'}</span>
        </div>
        {score != null && (
          <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-border">
            <div className={cn('h-full rounded-full transition-all',
              score >= 90 && 'bg-up', score >= 70 && score < 90 && 'bg-warning', score < 70 && 'bg-down',
            )} style={{ width: `${score}%` }} />
          </div>
        )}
      </div>

      {/* 关键指标 */}
      <div className="border-b border-border/40 px-3 py-2">
        <div className="mb-1.5 text-[10px] font-medium text-text-secondary">关键指标</div>
        <div className="grid grid-cols-2 gap-1.5">
          {metricList.map((m) => {
            const val = metrics[m.key]?.value;
            const healthy = val != null && val >= m.threshold;
            return (
              <div key={m.key} className="flex items-center justify-between rounded bg-surface-2/50 px-2 py-1">
                <span className="text-[9px] text-text-tertiary">{m.label}</span>
                <span className={cn('font-mono text-[10px]', healthy ? 'color-up' : 'text-warning', val == null && 'text-text-tertiary')}>
                  {val != null ? `${val.toFixed(1)}${m.unit}` : '—'}
                </span>
              </div>
            );
          })}
        </div>
      </div>

      {/* 最近告警 */}
      <div className="px-3 py-2">
        <div className="mb-1.5 text-[10px] font-medium text-text-secondary">
          最近告警 {alerts?.count != null && alerts.count > 0 ? `(${alerts.count})` : ''}
        </div>
        {alerts?.alerts?.length ? (
          <ul className="space-y-1 max-h-28 overflow-y-auto">
            {alerts.alerts.slice(0, 5).map((a, i) => (
              <li key={i} className="flex items-start gap-1.5 text-[9px]">
                <span className={cn('mt-0.5 h-1.5 w-1.5 shrink-0 rounded-full',
                  a.level === 'P0_CRITICAL' && 'bg-down',
                  a.level === 'P1_WARNING' && 'bg-warning',
                  !a.level?.startsWith('P') && 'bg-accent',
                )} />
                <span className="text-text-secondary">{a.message}</span>
              </li>
            ))}
          </ul>
        ) : (
          <div className="py-2 text-center text-[9px] text-text-tertiary">无告警</div>
        )}
      </div>
    </div>
  );
}

/** 通知Tab — 用户通知列表（可标记已读/清空） */
function DetailNotifTab({
  notifications, onMarkRead, onClearAll,
}: {
  notifications: import('@shared/store/useAppStore').UserNotification[];
  onMarkRead: (id: string) => void;
  onClearAll: () => void;
}) {
  return (
    <div>
      {/* 操作栏 */}
      {notifications.length > 0 && (
        <div className="flex items-center justify-end gap-1 border-b border-border/40 px-2.5 py-1.5">
          <button type="button" onClick={() => notifications.forEach((n) => onMarkRead(n.id))}
            className="flex items-center gap-0.5 rounded px-1.5 py-0.5 text-[9px] text-text-tertiary hover:text-text-primary hover:bg-surface-3 transition-colors"
            title="全部已读">
            <CheckCheck className="h-2.5 w-2.5" />全读
          </button>
          <button type="button" onClick={onClearAll}
            className="flex items-center gap-0.5 rounded px-1.5 py-0.5 text-[9px] text-text-tertiary hover:text-down hover:bg-surface-3 transition-colors"
            title="清空">
            <X className="h-2.5 w-2.5" />清空
          </button>
        </div>
      )}

      {/* 通知列表 */}
      <div className="max-h-64 overflow-y-auto scrollbar-thin">
        {notifications.length === 0 ? (
          <div className="px-3 py-6 text-center text-[10px] text-text-tertiary">暂无通知</div>
        ) : (
          <ul className="divide-y divide-border/40">
            {notifications.map((n) => (
              <li key={n.id}
                onClick={() => onMarkRead(n.id)}
                className={cn('cursor-pointer px-3 py-2 transition-colors hover:bg-surface-2/30', !n.read && 'bg-accent/5')}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className={cn('text-[10px] font-medium truncate',
                    n.type === 'error' && 'text-down',
                    n.type === 'warning' && 'text-warning',
                    n.type === 'success' && 'color-up',
                    n.type === 'info' && 'text-accent',
                  )}>{n.title}</span>
                  {!n.read && <span className="h-1.5 w-1.5 rounded-full bg-accent shrink-0" />}
                </div>
                <p className="mt-0.5 text-[9px] text-text-secondary line-clamp-2">{n.message}</p>
                <span className="mt-1 block text-[8px] text-text-tertiary">
                  {new Date(n.timestamp).toLocaleTimeString('zh-CN')}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

export default SmartContextPanel;
