/**
 * KLineDataActions — K 线/因子数据管理按钮组
 *
 * 提供 4 个全局按钮 + 4 个当前股票按钮：
 * - 清理 K 线缓存 / 清理并重新拉取
 * - 清理因子缓存 / 清理并重新计算
 *
 * 清理动作会同时操作：
 * 1. 前端 React Query cache（立即释放内存、触发 UI 刷新）
 * 2. 后端持久化数据（SQLite 中的 kline / factor_results 表）
 *
 * API 调用全部通过 orval 生成的 React Query mutation hooks 完成，
 * 保证前后端契约单一真相源。
 *
 * Phase 2.6：新增"查看血缘"按钮，触发 DataLineageDialog（K 线资产溯源）。
 */

import { usePositions } from '@domains/portfolio/hooks/usePortfolio';
import { usePortfolioGroupStore } from '@domains/portfolio/store/usePortfolioGroupStore';
import {
  useClearFactorResultsApiV1FactorClearPost,
  useClearKlineCacheApiV1MarketDataKlineClearPost,
  useRecalcFactorsApiV1FactorRecalcPost,
  useRefetchKlineApiV1MarketDataKlineRefetchPost,
} from '@infrastructure/api/generated/lianghuaQuantAPI';
import { DataLineageDialog } from '@shared/components/data-health';
import { useAppStore } from '@shared/store/useAppStore';
import { cn } from '@shared/utils/cn';
import { useQueryClient } from '@tanstack/react-query';
import { Database, DatabaseBackup, Eraser, GitBranch, RefreshCw } from 'lucide-react';
import type React from 'react';
import { useMemo, useState } from 'react';

import type { KLinePeriod } from '../types/KLinePeriod';

interface KLineDataActionsProps {
  symbol: string;
  period: KLinePeriod;
  className?: string;
}

interface ClearResponse {
  deleted_rows: number;
}

interface RefetchResponse {
  count: number;
}

interface RecalcResponse {
  task_id: string;
}

export function KLineDataActions({ symbol, period, className }: KLineDataActionsProps) {
  const qc = useQueryClient();
  const addNotification = useAppStore((s) => s.addNotification);

  const activeGroup = usePortfolioGroupStore((s) => s.getActiveGroup());
  const { data: positions } = usePositions();
  // 注意：useWatchlistStore.selectedCode 已删除（单一数据源 = useGlobalStore.currentSymbol）
  // symbol prop 已覆盖此场景（来自 useGlobalStore.currentSymbol）

  const { mutateAsync: clearKline, isPending: isClearingKline } = useClearKlineCacheApiV1MarketDataKlineClearPost();
  const { mutateAsync: refetchKline, isPending: isRefetchingKline } = useRefetchKlineApiV1MarketDataKlineRefetchPost();
  const { mutateAsync: clearFactor, isPending: isClearingFactor } = useClearFactorResultsApiV1FactorClearPost();
  const { mutateAsync: recalcFactor, isPending: isRecalcingFactor } = useRecalcFactorsApiV1FactorRecalcPost();

  // Phase 2.6：K 线血缘弹窗状态
  const [lineageOpen, setLineageOpen] = useState(false);
  const klineAssetId = `kline:${symbol}:${period}`;

  const allCodes = useMemo(() => {
    const set = new Set<string>();
    (activeGroup?.stocks ?? []).forEach((s) => void set.add(s.code));
    (positions ?? []).forEach((p) => void set.add(p.code));
    if (symbol) set.add(symbol);
    return Array.from(set).filter(Boolean);
  }, [activeGroup, positions, symbol]);

  const notify = (title: string, message: string, type: 'info' | 'success' | 'warning' = 'success') => {
    addNotification({ type, title, message });
  };

  const invalidateLineage = () => {
    qc.invalidateQueries({
      predicate: (query) =>
        typeof query.queryKey[0] === 'string' &&
        query.queryKey[0].startsWith('/api/v1/data-health/lineage'),
    });
  };

  const handleError = (title: string, error: unknown) => {
    const message = error instanceof Error ? error.message : String(error);
    notify(title, message || '请求失败，请稍后重试', 'warning');
  };

  // ---- 全局操作 ----
  const clearAllKLineCache = async () => {
    qc.removeQueries({ queryKey: ['kline'] });
    try {
      const resp = (await clearKline({ data: {} })) as ClearResponse;
      invalidateLineage();
      notify('已清理全部 K 线', `后端删除 ${resp?.deleted_rows ?? 0} 行，前端缓存已释放`);
    } catch (e) {
      handleError('清理全部 K 线失败', e);
    }
  };

  const clearAllFactorCache = async () => {
    qc.removeQueries({ queryKey: ['factor'] });
    try {
      const resp = (await clearFactor({ data: {} })) as ClearResponse;
      invalidateLineage();
      notify('已清理全部因子', `后端删除 ${resp?.deleted_rows ?? 0} 行，前端缓存已释放`);
    } catch (e) {
      handleError('清理全部因子失败', e);
    }
  };

  const refetchAllKLine = async () => {
    qc.removeQueries({ queryKey: ['kline'] });
    const codes = allCodes.length > 0 ? allCodes : [symbol];
    let total = 0;
    for (const code of codes) {
      try {
        const resp = (await refetchKline({
          data: { code, kline_type: 'K_DAY', adjust: 'qfq' },
        })) as RefetchResponse;
        total += resp?.count ?? 0;
      } catch (e) {
        handleError(`重拉 ${code} 日线失败`, e);
      }
    }
    invalidateLineage();
    notify('已重拉全部 K 线', `涉及 ${codes.length} 只股票，共 ${total} 根日线`);
  };

  const recalcAllFactors = async () => {
    qc.removeQueries({ queryKey: ['factor'] });
    const codes = allCodes.length > 0 ? allCodes : [symbol];
    let ok = 0;
    for (const code of codes) {
      try {
        const resp = (await recalcFactor({
          data: { code, kline_type: period },
        })) as RecalcResponse;
        if (resp?.task_id) ok += 1;
      } catch (e) {
        handleError(`因子重算 ${code} 失败`, e);
      }
    }
    invalidateLineage();
    setTimeout(invalidateLineage, 5000);
    notify('已发起全部因子重算', `${ok}/${codes.length} 只股票任务提交成功`);
  };

  // ---- 当前股票操作 ----
  const clearCurrentKLine = async () => {
    qc.removeQueries({ queryKey: ['kline', symbol] });
    try {
      const resp = (await clearKline({
        data: { code: symbol, kline_type: period },
      })) as ClearResponse;
      invalidateLineage();
      notify('已清理当前股 K 线', `${symbol} 后端删除 ${resp?.deleted_rows ?? 0} 行`);
    } catch (e) {
      handleError('清理当前股 K 线失败', e);
    }
  };

  const clearCurrentFactor = async () => {
    qc.removeQueries({ queryKey: ['factor', symbol] });
    try {
      const resp = (await clearFactor({
        data: { code: symbol, kline_type: period },
      })) as ClearResponse;
      invalidateLineage();
      notify('已清理当前股因子', `${symbol} 后端删除 ${resp?.deleted_rows ?? 0} 行`);
    } catch (e) {
      handleError('清理当前股因子失败', e);
    }
  };

  const refetchCurrentKLine = async () => {
    qc.removeQueries({ queryKey: ['kline', symbol] });
    try {
      const resp = (await refetchKline({
        data: { code: symbol, kline_type: period, adjust: 'qfq' },
      })) as RefetchResponse;
      invalidateLineage();
      notify('已重拉当前股 K 线', `${symbol} ${period} 共 ${resp.count} 根`);
    } catch (e) {
      handleError('重拉当前股 K 线失败', e);
    }
  };

  const recalcCurrentFactor = async () => {
    qc.removeQueries({ queryKey: ['factor', symbol] });
    try {
      const resp = (await recalcFactor({
        data: { code: symbol, kline_type: period },
      })) as RecalcResponse;
      invalidateLineage();
      setTimeout(invalidateLineage, 5000);
      notify('已重新计算当前股因子', `${symbol} ${period} 任务 ${resp.task_id}`);
    } catch (e) {
      handleError('当前股因子重算失败', e);
    }
  };

  return (
    <div className={cn('flex flex-col gap-2', className)}>
      <SectionTitle icon={<Database className="h-3 w-3" />} title="全局数据" />
      <div className="grid grid-cols-2 gap-1.5">
        <ActionButton label="清理全部 K 线" onClick={clearAllKLineCache} busy={isClearingKline} />
        <ActionButton label="清理全部因子" onClick={clearAllFactorCache} busy={isClearingFactor} />
        <ActionButton label="清理并重拉 K 线" onClick={refetchAllKLine} busy={isRefetchingKline} />
        <ActionButton label="清理并重算因子" onClick={recalcAllFactors} busy={isRecalcingFactor} />
      </div>

      <SectionTitle icon={<DatabaseBackup className="h-3 w-3" />} title={`当前: ${symbol}`} />
      <div className="grid grid-cols-2 gap-1.5">
        <ActionButton label="清理 K 线" onClick={clearCurrentKLine} busy={isClearingKline} />
        <ActionButton label="清理因子" onClick={clearCurrentFactor} busy={isClearingFactor} />
        <ActionButton label="重拉 K 线" onClick={refetchCurrentKLine} busy={isRefetchingKline} />
        <ActionButton label="重算因子" onClick={recalcCurrentFactor} busy={isRecalcingFactor} />
      </div>

      {/* Phase 2.6：数据溯源 */}
      <SectionTitle icon={<GitBranch className="h-3 w-3" />} title="数据溯源" />
      <ActionButton
        label="查看 K 线血缘"
        onClick={() => setLineageOpen(true)}
        icon={<GitBranch className="h-3 w-3" />}
      />

      <DataLineageDialog open={lineageOpen} onOpenChange={setLineageOpen} assetId={klineAssetId} />
    </div>
  );
}

function SectionTitle({ icon, title }: { icon: React.ReactNode; title: string }) {
  return (
    <div className="flex items-center gap-1.5 text-[10px] font-semibold text-text-secondary">
      {icon}
      <span>{title}</span>
    </div>
  );
}

function ActionButton({
  label,
  onClick,
  variant = 'default',
  busy = false,
  icon,
}: {
  label: string;
  onClick: () => void;
  variant?: 'default' | 'danger';
  busy?: boolean;
  icon?: React.ReactNode;
}) {
  return (
    <button
      type="button"
      disabled={busy}
      onClick={onClick}
      className={cn(
        'flex items-center justify-center gap-1 rounded border px-2 py-1.5 text-[10px] transition-colors',
        variant === 'danger'
          ? 'border-destructive/30 bg-destructive/10 text-destructive hover:bg-destructive/20'
          : 'border-border bg-deep-space/40 text-text-secondary hover:border-quantum-blue/50 hover:text-quantum-blue-light',
        busy && 'opacity-60 cursor-wait',
      )}
      title={label}
    >
      {busy ? (
        <RefreshCw className="h-3 w-3 animate-spin" />
      ) : icon ? (
        icon
      ) : variant === 'danger' ? (
        <Eraser className="h-3 w-3" />
      ) : (
        <RefreshCw className="h-3 w-3" />
      )}
      <span className="truncate">{label}</span>
    </button>
  );
}

export default KLineDataActions;
