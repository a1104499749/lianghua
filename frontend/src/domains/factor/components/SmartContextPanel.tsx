/**
 * SmartContextPanel — factor 领域 Smart Context（骨架接口）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §8.1
 *
 * 内容：Factor Analysis Panel
 *   - 因子值时序(mini)
 *   - IC/IR 统计
 *   - 相关性 TOP3
 *   - 当前选中因子详情
 *
 * 关键操作：添加到K线叠加 / 编辑因子 / 批量回测
 */

import type { SmartContextProps } from '@shared/config/smartContextRegistry';
import { cn } from '@shared/utils/cn';
import { FlaskConical } from 'lucide-react';

export const SmartContextPanel: React.FC<SmartContextProps> = ({ symbol, onAction }) => {
  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="flex items-center gap-2 rounded-md border border-border bg-deep-space/40 p-2">
        <FlaskConical className="h-4 w-4 text-quantum-purple" />
        <div className="flex flex-col">
          <span className="font-display text-xs font-semibold">因子分析</span>
          <span className="font-mono text-[10px] text-text-secondary">{symbol}</span>
        </div>
      </div>

      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">IC/IR 统计</h3>
        <dl className="grid grid-cols-2 gap-x-2 gap-y-1 font-mono text-[10px]">
          <MetricRow label="IC 均值" value="0.042" />
          <MetricRow label="IR" value="0.89" />
          <MetricRow label="胜率" value="72%" />
          <MetricRow label="样本数" value="240" />
        </dl>
      </section>

      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">相关性 TOP3</h3>
        <ul className="flex flex-col gap-0.5 font-mono text-[10px]">
          {[
            { name: '动量_10日', corr: 0.85 },
            { name: '均线_多头', corr: 0.72 },
            { name: 'RSI_超卖', corr: -0.45 },
          ].map((item) => (
            <li key={item.name} className="flex items-center justify-between">
              <span className="text-text-primary">{item.name}</span>
              <span className={cn(item.corr >= 0 ? 'color-up' : 'color-down')}>{item.corr.toFixed(2)}</span>
            </li>
          ))}
        </ul>
      </section>

      <div className="flex flex-wrap gap-1.5">
        <button
          type="button"
          onClick={() => onAction?.('add-to-kline-overlay', { symbol, factorId: 'momentum_20' })}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-purple/50 hover:text-quantum-purple"
        >
          + 叠加K线
        </button>
        <button
          type="button"
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-purple/50 hover:text-quantum-purple"
        >
          编辑因子
        </button>
        <button
          type="button"
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-purple/50 hover:text-quantum-purple"
        >
          批量回测
        </button>
      </div>
    </div>
  );
};

interface MetricRowProps {
  label: string;
  value: string;
}

const MetricRow: React.FC<MetricRowProps> = ({ label, value }) => (
  <div className="flex items-center justify-between">
    <dt className="text-text-secondary">{label}</dt>
    <dd className="tabular-nums text-text-primary">{value}</dd>
  </div>
);

export default SmartContextPanel;
