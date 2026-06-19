/**
 * FeatureContent — risk 领域 FeatureContent
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §9.8
 *
 * 内容：风险监控面板
 *   - 风控配置（止损/止盈/回撤/集中度）
 *   - 开仓/出场风控检查
 *   - 风险指标评估（夏普/回撤/波动率/VaR）
 *
 * 数据层：useRiskProfile + useCheckEntry + useEvaluateRiskMetrics
 */

import type { FeatureContentProps } from '@shared/config/featureContentRegistry';
import { cn } from '@shared/utils/cn';
import { Loader2, ShieldAlert } from 'lucide-react';
import { useState } from 'react';
import { useCheckEntry, useEvaluateRiskMetrics, useRiskProfile } from '../hooks';

export const FeatureContent: React.FC<FeatureContentProps> = ({ symbol }) => {
  const [checkPrice, setCheckPrice] = useState(0);
  const [checkShares, setCheckShares] = useState(100);

  // 数据层
  const { data: profile, isLoading: profileLoading, error: profileError } = useRiskProfile();
  const checkEntryMutation = useCheckEntry();
  const evaluateMetricsMutation = useEvaluateRiskMetrics();

  const fmtPct = (v: number) => `${(v * 100).toFixed(1)}%`;

  // 风控配置项
  const configItems = profile
    ? [
        { label: '止损', value: fmtPct(profile.stop_loss?.pct ?? 0), key: 'stop_loss_pct' },
        { label: '止盈', value: fmtPct(profile.take_profit?.pct ?? 0), key: 'take_profit_pct' },
        { label: '最大回撤', value: fmtPct(profile.drawdown?.max_drawdown_pct ?? 0), key: 'max_drawdown_pct' },
        {
          label: '单持仓上限',
          value: fmtPct(profile.concentration?.max_single_position ?? 0),
          key: 'max_single_position',
        },
        {
          label: '行业暴露上限',
          value: fmtPct(profile.concentration?.max_sector_exposure ?? 0),
          key: 'max_sector_exposure',
        },
      ]
    : [];

  // 风险指标
  const metricsResult = evaluateMetricsMutation.data;
  const metricsItems = metricsResult
    ? [
        { label: '夏普', value: metricsResult.sharpe?.toFixed(2) ?? '-', positive: (metricsResult.sharpe ?? 0) >= 1 },
        {
          label: '最大回撤',
          value: metricsResult.max_drawdown !== undefined ? fmtPct(metricsResult.max_drawdown) : '-',
          positive: (metricsResult.max_drawdown ?? 0) >= -0.1,
        },
        {
          label: '波动率',
          value: metricsResult.volatility !== undefined ? fmtPct(metricsResult.volatility) : '-',
          positive: (metricsResult.volatility ?? 0) < 0.25,
        },
        {
          label: 'VaR(95%)',
          value: metricsResult.var_95 !== undefined ? fmtPct(metricsResult.var_95) : '-',
          positive: (metricsResult.var_95 ?? 0) >= -0.03,
        },
        {
          label: 'CVaR(95%)',
          value: metricsResult.cvar_95 !== undefined ? fmtPct(metricsResult.cvar_95) : '-',
          positive: (metricsResult.cvar_95 ?? 0) >= -0.05,
        },
        { label: 'Calmar', value: metricsResult.calmar?.toFixed(2) ?? '-', positive: (metricsResult.calmar ?? 0) >= 1 },
      ]
    : null;

  // 开仓检查
  const handleCheckEntry = () => {
    if (!symbol || checkPrice <= 0 || checkShares <= 0) return;
    checkEntryMutation.mutate({ code: symbol, price: checkPrice, shares: checkShares });
  };

  const entryResult = checkEntryMutation.data;

  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="flex items-center gap-2 rounded-md border border-border bg-deep-space/40 p-2">
        <ShieldAlert className="h-4 w-4 text-down" />
        <div className="flex flex-col">
          <span className="font-display text-xs font-semibold">风险监控</span>
          <span className="font-mono text-[10px] text-text-secondary">选中：{symbol}</span>
        </div>
      </div>

      {/* 风控配置 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">风控配置</span>
          {profileLoading && <Loader2 className="h-3 w-3 animate-spin text-text-secondary" />}
        </div>
        {profileError ? (
          <div className="py-2 text-center text-[10px] text-down">
            加载失败：{profileError instanceof Error ? profileError.message : '未知错误'}
          </div>
        ) : configItems.length > 0 ? (
          <div className="grid grid-cols-2 gap-1.5 font-mono text-[10px]">
            {configItems.map((c) => (
              <div key={c.key} className="flex items-center justify-between rounded bg-deep-space-2/40 px-1.5 py-1">
                <span className="text-text-secondary">{c.label}</span>
                <span className="text-text-primary">{c.value}</span>
              </div>
            ))}
          </div>
        ) : null}
      </section>

      {/* 开仓风控检查 */}
      {symbol && (
        <section className="rounded-md border border-border bg-deep-space/40 p-2">
          <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">开仓风控检查 · {symbol}</h3>
          <div className="flex flex-col gap-1.5 font-mono text-[10px]">
            <label className="flex items-center justify-between gap-2">
              <span className="text-text-secondary">价格</span>
              <input
                type="number"
                value={checkPrice}
                onChange={(e) => setCheckPrice(Number(e.target.value) || 0)}
                className="w-32 rounded border border-border bg-deep-space-2/60 px-1.5 py-0.5 text-text-primary focus:border-down/50 focus:outline-none"
                step={0.01}
                min={0}
              />
            </label>
            <label className="flex items-center justify-between gap-2">
              <span className="text-text-secondary">股数</span>
              <input
                type="number"
                value={checkShares}
                onChange={(e) => setCheckShares(Number(e.target.value) || 0)}
                className="w-32 rounded border border-border bg-deep-space-2/60 px-1.5 py-0.5 text-text-primary focus:border-down/50 focus:outline-none"
                step={100}
                min={0}
              />
            </label>
            <button
              type="button"
              onClick={handleCheckEntry}
              disabled={checkEntryMutation.isPending || checkPrice <= 0 || checkShares <= 0}
              className="mt-1 flex w-full items-center justify-center gap-1 rounded border border-down/40 bg-down/10 px-2 py-1 text-[10px] font-semibold text-down transition-colors hover:bg-down/20 disabled:opacity-50"
            >
              {checkEntryMutation.isPending && <Loader2 className="h-3 w-3 animate-spin" />}
              检查开仓
            </button>
          </div>

          {/* 开仓检查结果 */}
          {entryResult && (
            <div
              className={cn(
                'mt-1.5 rounded border px-2 py-1 text-[10px]',
                entryResult.passed ? 'border-up/40 bg-up/10 text-up' : 'border-down/40 bg-down/10 text-down',
              )}
            >
              {entryResult.passed ? '✓ 开仓检查通过' : `✗ ${entryResult.reason ?? '开仓被拒'}`}
            </div>
          )}
        </section>
      )}

      {/* 风险指标评估 */}
      {metricsItems && (
        <section className="rounded-md border border-down/30 bg-down/5 p-2">
          <div className="mb-1.5 flex items-center justify-between border-b border-down/20 pb-1">
            <span className="font-display text-[10px] font-semibold text-down">风险指标</span>
          </div>
          <div className="grid grid-cols-2 gap-1.5 font-mono text-[10px]">
            {metricsItems.map((m) => (
              <div key={m.label} className="flex items-center justify-between rounded bg-deep-space-2/40 px-1.5 py-1">
                <span className="text-text-secondary">{m.label}</span>
                <span className={cn('font-semibold', m.positive ? 'text-up' : 'text-down')}>{m.value}</span>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* 批量操作 */}
      <div className="flex flex-wrap gap-1.5">
        {['+ 新建规则', '一键调仓', '导出风险报告', '触发告警'].map((op) => (
          <button
            key={op}
            type="button"
            className="h-auto rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-down/50 hover:text-down"
          >
            {op}
          </button>
        ))}
      </div>
    </div>
  );
};

export default FeatureContent;
