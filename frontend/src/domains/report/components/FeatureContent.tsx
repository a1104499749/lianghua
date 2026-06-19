/**
 * FeatureContent — report 领域 FeatureContent
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §9.7
 *
 * 内容：报告库与生成面板
 *   - 报告类型筛选（全部/PnL/持仓/交易）
 *   - 报告列表（标题/类型/创建时间/摘要）
 *   - 报告 HTML 预览（按需加载）
 *
 * 数据层：useReportList + useReportHtml
 */

import type { FeatureContentProps } from '@shared/config/featureContentRegistry';
import { cn } from '@shared/utils/cn';
import { FileText, Loader2, X } from 'lucide-react';
import { useState } from 'react';
import { useReportHtml, useReportList } from '../hooks';
import type { ReportMeta, ReportType } from '../types';

/** 报告类型筛选选项 */
const REPORT_TYPE_FILTERS: Array<{ label: string; value: ReportType | '' }> = [
  { label: '全部', value: '' },
  { label: 'PnL', value: 'pnl' },
  { label: '持仓', value: 'position' },
  { label: '交易', value: 'trade' },
  { label: '回测', value: 'backtest' },
  { label: '组合', value: 'portfolio' },
];

/** 报告类型中文标签 + 颜色 */
const REPORT_TYPE_META: Record<ReportType, { label: string; color: string }> = {
  pnl: { label: 'PnL', color: 'bg-quantum-pink/20 text-quantum-pink' },
  position: { label: '持仓', color: 'bg-quantum-cyan/20 text-quantum-cyan' },
  trade: { label: '交易', color: 'bg-up/20 text-up' },
  backtest: { label: '回测', color: 'bg-quantum-orange/20 text-quantum-orange' },
  portfolio: { label: '组合', color: 'bg-text-secondary/20 text-text-secondary' },
};

/** 格式化时间（ISO → MM-dd HH:mm） */
function fmtTime(iso: string): string {
  try {
    const d = new Date(iso);
    const mm = String(d.getMonth() + 1).padStart(2, '0');
    const dd = String(d.getDate()).padStart(2, '0');
    const hh = String(d.getHours()).padStart(2, '0');
    const mi = String(d.getMinutes()).padStart(2, '0');
    return `${mm}-${dd} ${hh}:${mi}`;
  } catch {
    return iso;
  }
}

export const FeatureContent: React.FC<FeatureContentProps> = ({ symbol }) => {
  const [filterType, setFilterType] = useState<ReportType | ''>('');
  const [selectedReportId, setSelectedReportId] = useState<string | null>(null);

  // 数据层
  const {
    data: reportsResp,
    isLoading,
    error,
  } = useReportList({
    report_type: filterType,
    limit: 50,
  });
  const { data: htmlResp, isLoading: htmlLoading, error: htmlError } = useReportHtml(selectedReportId);

  const reports = reportsResp?.reports ?? [];

  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="flex items-center gap-2 rounded-md border border-border bg-deep-space/40 p-2">
        <FileText className="h-4 w-4 text-quantum-pink" />
        <div className="flex flex-col">
          <span className="font-display text-xs font-semibold">报告库</span>
          <span className="font-mono text-[10px] text-text-secondary">
            选中：{symbol ?? '全部'} · 共 {reportsResp?.count ?? 0} 份
          </span>
        </div>
      </div>

      {/* 报告类型筛选 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">报告类型</h3>
        <div className="flex flex-wrap gap-1.5 font-mono text-[10px]">
          {REPORT_TYPE_FILTERS.map((f) => (
            <button
              key={f.value || 'all'}
              type="button"
              onClick={() => setFilterType(f.value)}
              className={cn(
                'rounded px-1.5 py-0.5 transition-colors',
                filterType === f.value
                  ? 'bg-quantum-pink/20 text-quantum-pink'
                  : 'border border-border text-text-secondary hover:text-quantum-pink',
              )}
            >
              {f.label}
            </button>
          ))}
        </div>
      </section>

      {/* 报告列表 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1.5 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">报告列表</span>
          {isLoading && <Loader2 className="h-3 w-3 animate-spin text-text-secondary" />}
        </div>
        {error ? (
          <div className="py-2 text-center text-[10px] text-down">
            加载失败：{error instanceof Error ? error.message : '未知错误'}
          </div>
        ) : reports.length > 0 ? (
          <div className="flex flex-col gap-1">
            {reports.map((r: ReportMeta) => {
              const meta = REPORT_TYPE_META[r.report_type];
              const isSelected = selectedReportId === r.report_id;
              return (
                <button
                  key={r.report_id}
                  type="button"
                  onClick={() => setSelectedReportId(isSelected ? null : r.report_id)}
                  className={cn(
                    'flex items-center justify-between rounded bg-deep-space-2/40 px-2 py-1 font-mono text-[10px] text-left transition-colors',
                    isSelected && 'border border-quantum-pink/50 bg-quantum-pink/10',
                  )}
                >
                  <span className="flex-1 truncate text-text-primary">{r.title}</span>
                  <span className={cn('ml-1 rounded px-1', meta.color)}>{meta.label}</span>
                  <span className="ml-1 text-text-secondary">{fmtTime(r.created_at)}</span>
                </button>
              );
            })}
          </div>
        ) : (
          <div className="py-2 text-center text-[10px] text-text-secondary">暂无报告</div>
        )}
      </section>

      {/* 报告 HTML 预览 */}
      {selectedReportId && (
        <section className="rounded-md border border-quantum-pink/30 bg-deep-space/40 p-2">
          <div className="mb-1.5 flex items-center justify-between border-b border-quantum-pink/20 pb-1">
            <span className="font-display text-[10px] font-semibold text-quantum-pink">报告预览</span>
            <div className="flex items-center gap-1">
              {htmlLoading && <Loader2 className="h-3 w-3 animate-spin text-quantum-pink" />}
              <button
                type="button"
                onClick={() => setSelectedReportId(null)}
                className="text-text-secondary hover:text-text-primary"
                aria-label="关闭预览"
              >
                <X className="h-3 w-3" />
              </button>
            </div>
          </div>
          {htmlError ? (
            <div className="py-2 text-center text-[10px] text-down">
              加载失败：{htmlError instanceof Error ? htmlError.message : '未知错误'}
            </div>
          ) : htmlResp?.html ? (
            <iframe
              srcDoc={htmlResp.html}
              title="报告预览"
              className="h-64 w-full rounded border border-border bg-white"
            />
          ) : (
            <div className="py-2 text-center text-[10px] text-text-secondary">加载中…</div>
          )}
        </section>
      )}

      {/* 批量操作 */}
      <div className="flex flex-wrap gap-1.5">
        {['+ 新建报告', '导出 PDF', '订阅邮件', '版本对比'].map((op) => (
          <button
            key={op}
            type="button"
            className="h-auto rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-pink/50 hover:text-quantum-pink"
          >
            {op}
          </button>
        ))}
      </div>
    </div>
  );
};

export default FeatureContent;
