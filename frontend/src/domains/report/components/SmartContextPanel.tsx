/**
 * SmartContextPanel — report 领域 Smart Context（接入真实 API）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §8.7
 *
 * 内容：Report Library
 *   - 关键指标（总报告/PnL/持仓/交易 计数）
 *   - 最近生成 TOP3（标题/类型/时间）
 *   - 操作按钮
 *
 * 关键操作：查看报告 / 订阅邮件 / 导出 PDF
 */

import type { SmartContextProps } from '@shared/config/smartContextRegistry';
import { FileText, Loader2 } from 'lucide-react';
import { useReportList } from '../hooks';

export const SmartContextPanel: React.FC<SmartContextProps> = ({ symbol, onAction }) => {
  const { data: resp, isLoading, error } = useReportList();

  const reports = resp?.reports ?? [];
  const topReports = reports.slice(0, 3);
  const totalCount = resp?.count ?? reports.length;
  const pnlCount = reports.filter((r) => r.report_type === 'pnl').length;
  const positionCount = reports.filter((r) => r.report_type === 'position').length;
  const tradeCount = reports.filter((r) => r.report_type === 'trade').length;

  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="flex items-center gap-2 rounded-md border border-border bg-deep-space/40 p-2">
        <FileText className="h-4 w-4 text-quantum-pink" />
        <div className="flex flex-col">
          <span className="font-display text-xs font-semibold">报告库</span>
          <span className="font-mono text-[10px] text-text-secondary">{symbol}</span>
        </div>
      </div>

      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">关键指标</span>
          {isLoading && <Loader2 className="h-3 w-3 animate-spin text-text-secondary" />}
        </div>
        {error ? (
          <div className="py-2 text-center text-[10px] text-down">
            加载失败：{error instanceof Error ? error.message : '未知错误'}
          </div>
        ) : resp ? (
          <div className="grid grid-cols-4 gap-1.5 font-mono text-[10px]">
            <div className="flex flex-col items-center rounded bg-deep-space-2/40 px-1 py-1">
              <span className="text-sm font-semibold text-text-primary">{totalCount}</span>
              <span className="text-[9px] text-text-secondary">总报告</span>
            </div>
            <div className="flex flex-col items-center rounded bg-deep-space-2/40 px-1 py-1">
              <span className="text-sm font-semibold text-text-primary">{pnlCount}</span>
              <span className="text-[9px] text-text-secondary">PnL</span>
            </div>
            <div className="flex flex-col items-center rounded bg-deep-space-2/40 px-1 py-1">
              <span className="text-sm font-semibold text-text-primary">{positionCount}</span>
              <span className="text-[9px] text-text-secondary">持仓</span>
            </div>
            <div className="flex flex-col items-center rounded bg-deep-space-2/40 px-1 py-1">
              <span className="text-sm font-semibold text-text-primary">{tradeCount}</span>
              <span className="text-[9px] text-text-secondary">交易</span>
            </div>
          </div>
        ) : (
          <div className="py-2 text-center text-[10px] text-text-secondary">暂无数据</div>
        )}
      </section>

      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">最近生成 TOP3</span>
        </div>
        {error ? null : topReports.length > 0 ? (
          <ul className="flex flex-col gap-0.5 font-mono text-[10px]">
            {topReports.map((r, idx) => {
              const time = r.created_at
                ? new Date(r.created_at).toLocaleString('zh-CN', {
                    month: '2-digit',
                    day: '2-digit',
                    hour: '2-digit',
                    minute: '2-digit',
                  })
                : '--';
              return (
                <li key={r.report_id ?? idx} className="flex items-center justify-between gap-1">
                  <span className="flex-1 truncate text-text-primary">{r.title}</span>
                  <span className="rounded bg-white/10 px-1 text-text-secondary">{r.report_type}</span>
                  <span className="text-text-secondary">{time}</span>
                </li>
              );
            })}
          </ul>
        ) : (
          <div className="py-2 text-center text-[10px] text-text-secondary">暂无数据</div>
        )}
      </section>

      <div className="flex flex-wrap gap-1.5">
        <button
          type="button"
          onClick={() => onAction?.('navigate-to-domain', { domain: 'report', symbol })}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-pink/50 hover:text-quantum-pink"
        >
          查看报告
        </button>
        <button
          type="button"
          onClick={() => onAction?.('subscribe-email', { symbol })}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-pink/50 hover:text-quantum-pink"
        >
          订阅邮件
        </button>
        <button
          type="button"
          onClick={() => onAction?.('export-pdf', { symbol })}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-pink/50 hover:text-quantum-pink"
        >
          导出 PDF
        </button>
      </div>
    </div>
  );
};

export default SmartContextPanel;
