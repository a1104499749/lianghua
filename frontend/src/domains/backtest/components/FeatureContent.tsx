/**
 * FeatureContent — backtest 领域 FeatureContent
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §9.4
 *
 * 内容：回测执行与结果面板
 *   - 回测配置（策略选择/初始资金/成交模式）
 *   - 回测结果（总收益/夏普/最大回撤/胜率/交易次数）
 *   - 多策略对比入口
 *
 * 数据层：useRunBacktest（Mutation）+ useStrategyList（策略选项）
 */

import type { FeatureContentProps } from '@shared/config/featureContentRegistry';
import { cn } from '@shared/utils/cn';
import { History, Loader2, Play } from 'lucide-react';
import { useMemo, useState } from 'react';
import { useRunBacktest } from '../hooks';
import type { ExecutionMode } from '../types';
import { useBacktestStore } from '../store/useBacktestStore';

export const FeatureContent: React.FC<FeatureContentProps> = ({ symbol }) => {
  const [strategy, setStrategy] = useState('ma_cross');
  const [initialCapital, setInitialCapital] = useState(1_000_000);
  const [execution, setExecution] = useState<ExecutionMode | 'auto'>('auto');

  const runBacktestMutation = useRunBacktest();
  const klineType = useBacktestStore((s) => s.klineType);

  const result = runBacktestMutation.data;

  // 格式化百分比
  const fmtPct = (v: number) => `${v >= 0 ? '+' : ''}${(v * 100).toFixed(2)}%`;
  // 格式化数字
  const fmtNum = (v: number, digits = 2) => v.toFixed(digits);

  const handleRun = () => {
    if (!symbol) return;
    runBacktestMutation.mutate({
      code: symbol,
      strategy,
      kline_type: klineType,
      initial_capital: initialCapital,
      execution: execution === 'auto' ? null : execution,
    });
  };

  // 指标卡片
  const metrics = useMemo(() => {
    if (!result) return null;
    return [
      { label: '总收益', value: fmtPct(result.total_return), positive: result.total_return >= 0 },
      { label: '夏普', value: fmtNum(result.sharpe), positive: result.sharpe >= 1 },
      { label: '最大回撤', value: fmtPct(result.max_drawdown), positive: result.max_drawdown >= -0.1 },
      { label: '胜率', value: fmtPct(result.win_rate), positive: result.win_rate >= 0.5 },
      { label: '交易次数', value: String(result.total_trades), positive: true },
      { label: '成交模式', value: result.execution_mode, positive: true },
    ];
  }, [result]);

  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="flex items-center gap-2 rounded-md border border-border bg-deep-space/40 p-2">
        <History className="h-4 w-4 text-quantum-blue" />
        <div className="flex flex-col">
          <span className="font-display text-xs font-semibold">回测与优化</span>
          <span className="font-mono text-[10px] text-text-secondary">
            当前股票：{symbol} · 周期 {klineType}
          </span>
        </div>
      </div>

      {/* 回测配置 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">回测配置</h3>
        <div className="flex flex-col gap-1.5 font-mono text-[10px]">
          <label className="flex items-center justify-between gap-2">
            <span className="text-text-secondary">策略</span>
            <input
              type="text"
              value={strategy}
              onChange={(e) => setStrategy(e.target.value)}
              className="w-32 rounded border border-border bg-deep-space-2/60 px-1.5 py-0.5 text-text-primary focus:border-quantum-blue/50 focus:outline-none"
              placeholder="ma_cross"
            />
          </label>
          <label className="flex items-center justify-between gap-2">
            <span className="text-text-secondary">初始资金</span>
            <input
              type="number"
              value={initialCapital}
              onChange={(e) => setInitialCapital(Number(e.target.value) || 0)}
              className="w-32 rounded border border-border bg-deep-space-2/60 px-1.5 py-0.5 text-text-primary focus:border-quantum-blue/50 focus:outline-none"
              step={100000}
              min={0}
            />
          </label>
          <label className="flex items-center justify-between gap-2">
            <span className="text-text-secondary">成交模式</span>
            <select
              value={execution}
              onChange={(e) => setExecution(e.target.value as ExecutionMode | 'auto')}
              className="w-32 rounded border border-border bg-deep-space-2/60 px-1.5 py-0.5 text-text-primary focus:border-quantum-blue/50 focus:outline-none"
            >
              <option value="auto">自动（按周期）</option>
              <option value="T+1">T+1（日线）</option>
              <option value="T+0">T+0（分钟）</option>
            </select>
          </label>
        </div>
        <button
          type="button"
          onClick={handleRun}
          disabled={runBacktestMutation.isPending || !symbol}
          className="mt-2 flex w-full items-center justify-center gap-1 rounded border border-quantum-blue/40 bg-quantum-blue/10 px-2 py-1 text-[10px] font-semibold text-quantum-blue transition-colors hover:bg-quantum-blue/20 disabled:opacity-50"
        >
          {runBacktestMutation.isPending ? (
            <Loader2 className="h-3 w-3 animate-spin" />
          ) : (
            <Play className="h-3 w-3" />
          )}
          执行回测
        </button>
      </section>

      {/* 回测结果 */}
      {metrics && (
        <section className="rounded-md border border-quantum-blue/30 bg-quantum-blue/5 p-2">
          <div className="mb-1.5 flex items-center justify-between border-b border-quantum-blue/20 pb-1">
            <span className="font-display text-[10px] font-semibold text-quantum-blue">回测结果</span>
            <span className="font-mono text-[9px] text-text-secondary">{result?.strategy}</span>
          </div>
          <div className="grid grid-cols-2 gap-1.5 font-mono text-[10px]">
            {metrics.map((m) => (
              <div
                key={m.label}
                className="flex items-center justify-between rounded bg-deep-space-2/40 px-1.5 py-1"
              >
                <span className="text-text-secondary">{m.label}</span>
                <span
                  className={cn(
                    'font-semibold',
                    m.positive ? 'text-up' : 'text-down',
                  )}
                >
                  {m.value}
                </span>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* 错误提示 */}
      {runBacktestMutation.isError && (
        <div className="rounded border border-down/40 bg-down/10 p-1.5 text-[10px] text-down">
          回测失败：{runBacktestMutation.error instanceof Error ? runBacktestMutation.error.message : '未知错误'}
        </div>
      )}

      {/* 批量操作 */}
      <div className="flex flex-wrap gap-1.5">
        {['+ 新建回测', '结果对比', '导出报告', '蒙特卡洛'].map((op) => (
          <button
            key={op}
            type="button"
            className="h-auto rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-blue/50 hover:text-quantum-blue"
          >
            {op}
          </button>
        ))}
      </div>
    </div>
  );
};

export default FeatureContent;
