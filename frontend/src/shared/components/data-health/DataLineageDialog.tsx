/**
 * DataLineageDialog — 数据血缘/溯源弹窗
 *
 * Phase 2.6：前端数据溯源 UI。
 *
 * 功能：
 *   - 展示资产的上游血缘链路（K 线 → 因子）
 *   - 展示计算引擎、耗时、质量评分、质量问题
 *   - 展示影响分析（下游受影响资产）
 *
 * 数据源：orval 生成的 data-health hooks
 *   - useGetLineageApiV1DataHealthLineageAssetIdGet
 *   - useGetImpactApiV1DataHealthLineageAssetIdImpactGet
 *
 * 响应已由 apiClient 拦截器自动解包 {code, data, message} 信封。
 *
 * 触发点：
 *   - KLineDataActions 的"查看血缘"按钮（K 线资产）
 *   - FeatureContent 因子列表项的"溯源"图标（因子资产）
 */

import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  Skeleton,
} from '@shared/components/ui';
import {
  useGetImpactApiV1DataHealthLineageAssetIdImpactGet,
  useGetLineageApiV1DataHealthLineageAssetIdGet,
} from '@infrastructure/api/generated/lianghuaQuantAPI';
import { cn } from '@shared/utils/cn';
import {
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  Clock,
  Cpu,
  Database,
  Gauge,
  GitBranch,
} from 'lucide-react';
import type React from 'react';

/** 后端 lineage record 结构（与 backend/presentation/api/v1/data_health.py 对齐） */
interface LineageRecord {
  lineage_id: string;
  version: number;
  source_type: string;
  upstream_assets: [string, string][]; // [asset_id, version]
  compute_engine: string;
  computed_at: string;
  compute_duration_ms: number;
  quality_score: number | null;
  quality_issues: unknown[];
}

/** 后端 lineage 响应结构 */
interface LineageResponse {
  asset_id: string;
  records: LineageRecord[];
}

/** 后端 impact 响应结构 */
interface ImpactResponse {
  asset_id: string;
  impacted_assets: string[];
  count: number;
}

/** 类型守卫：判断 lineage 响应 */
function isLineageResponse(data: unknown): data is LineageResponse {
  if (typeof data !== 'object' || data === null) return false;
  const obj = data as Record<string, unknown>;
  return typeof obj.asset_id === 'string' && Array.isArray(obj.records);
}

/** 类型守卫：判断 impact 响应 */
function isImpactResponse(data: unknown): data is ImpactResponse {
  if (typeof data !== 'object' || data === null) return false;
  const obj = data as Record<string, unknown>;
  return typeof obj.asset_id === 'string' && Array.isArray(obj.impacted_assets);
}

/** 解析 asset_id 为人类可读标签 */
function describeAssetId(assetId: string): { type: string; label: string } {
  const parts = assetId.split(':');
  if (parts.length < 2) return { type: '未知', label: assetId };
  const [type, ...rest] = parts;
  switch (type) {
    case 'kline':
      return { type: 'K 线', label: `${rest[0] ?? ''} ${rest[1] ?? ''}`.trim() };
    case 'factor':
      return {
        type: '因子',
        label: `${rest[0] ?? ''} ${rest[1] ?? ''} ${rest[2] ?? '(全部)'}`.trim(),
      };
    default:
      return { type, label: rest.join(' ') };
  }
}

/** 质量评分颜色 */
function qualityScoreColor(score: number | null): string {
  if (score === null) return 'text-text-secondary';
  if (score >= 80) return 'text-up';
  if (score >= 60) return 'text-quantum-blue-light';
  if (score >= 40) return 'text-quantum-orange';
  return 'text-down';
}

export interface DataLineageDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** 资产 ID，如 kline:SH.600519:K_DAY 或 factor:SH.600519:K_DAY:rsi_14 */
  assetId: string;
}

export const DataLineageDialog: React.FC<DataLineageDialogProps> = ({ open, onOpenChange, assetId }) => {
  // 仅在弹窗打开时查询，避免无效请求
  const lineageQuery = useGetLineageApiV1DataHealthLineageAssetIdGet(assetId, {
    query: { enabled: open && !!assetId },
  });
  const impactQuery = useGetImpactApiV1DataHealthLineageAssetIdImpactGet(assetId, {
    query: { enabled: open && !!assetId },
  });

  const lineageData = lineageQuery.data;
  const impactData = impactQuery.data;
  const records: LineageRecord[] = isLineageResponse(lineageData) ? lineageData.records : [];
  const impactedAssets: string[] = isImpactResponse(impactData) ? impactData.impacted_assets : [];

  const assetInfo = describeAssetId(assetId);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2 font-display">
            <GitBranch className="h-4 w-4 text-quantum-blue" />
            数据溯源
            <span className="ml-1 rounded bg-quantum-blue/20 px-1.5 py-0.5 text-[10px] text-quantum-blue-light">
              {assetInfo.type}
            </span>
            <span className="font-mono text-xs text-text-secondary">{assetInfo.label}</span>
          </DialogTitle>
        </DialogHeader>

        {/* 资产 ID 完整显示 */}
        <div className="rounded-md border border-border bg-deep-space/40 px-3 py-2">
          <div className="flex items-center gap-2 text-[10px] text-text-secondary">
            <Database className="h-3 w-3" />
            <span className="font-mono">{assetId}</span>
          </div>
        </div>

        {/* 血缘记录 */}
        <section className="space-y-2">
          <h3 className="flex items-center gap-1.5 text-xs font-semibold text-text-primary">
            <ArrowUp className="h-3 w-3 text-quantum-blue" />
            上游血缘
          </h3>

          {lineageQuery.isLoading ? (
            <LineageLoadingSkeleton />
          ) : lineageQuery.isError ? (
            <div className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive">
              加载血缘失败：{lineageQuery.error instanceof Error ? lineageQuery.error.message : '未知错误'}
            </div>
          ) : records.length === 0 ? (
            <div className="rounded-md border border-border bg-deep-space/40 px-3 py-4 text-center text-xs text-text-secondary">
              暂无血缘记录（资产尚未经过数据基础设施层计算）
            </div>
          ) : (
            <div className="max-h-[300px] space-y-2 overflow-y-auto scrollbar-thin">
              {records.map((record) => (
                <LineageRecordCard key={record.lineage_id} record={record} />
              ))}
            </div>
          )}
        </section>

        {/* 影响分析 */}
        <section className="space-y-2">
          <h3 className="flex items-center gap-1.5 text-xs font-semibold text-text-primary">
            <ArrowDown className="h-3 w-3 text-quantum-orange" />
            下游影响
          </h3>

          {impactQuery.isLoading ? (
            <Skeleton className="h-12 w-full" />
          ) : impactQuery.isError ? (
            <div className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive">
              加载影响分析失败
            </div>
          ) : impactedAssets.length === 0 ? (
            <div className="rounded-md border border-border bg-deep-space/40 px-3 py-2 text-center text-xs text-text-secondary">
              无下游受影响资产
            </div>
          ) : (
            <div className="flex flex-wrap gap-1.5">
              {impactedAssets.map((id) => {
                const info = describeAssetId(id);
                return (
                  <span
                    key={id}
                    className="inline-flex items-center gap-1 rounded border border-border bg-deep-space/40 px-1.5 py-0.5 text-[10px]"
                    title={id}
                  >
                    <span className="text-quantum-orange">{info.type}</span>
                    <span className="text-text-secondary">{info.label}</span>
                  </span>
                );
              })}
            </div>
          )}
        </section>
      </DialogContent>
    </Dialog>
  );
};

/** 单条血缘记录卡片 */
const LineageRecordCard: React.FC<{ record: LineageRecord }> = ({ record }) => {
  const upstreamList = record.upstream_assets ?? [];
  const qualityIssues = Array.isArray(record.quality_issues) ? record.quality_issues : [];
  const hasQualityIssues = qualityIssues.length > 0;

  return (
    <div className="rounded-md border border-border bg-deep-space/40 p-2.5">
      {/* 头部：版本 + 计算引擎 + 耗时 */}
      <div className="mb-2 flex flex-wrap items-center gap-2 text-[10px]">
        <span className="rounded bg-quantum-blue/20 px-1.5 py-0.5 font-mono text-quantum-blue-light">
          v{record.version}
        </span>
        <span className="flex items-center gap-0.5 text-text-secondary">
          <Cpu className="h-2.5 w-2.5" />
          {record.compute_engine || 'unknown'}
        </span>
        <span className="flex items-center gap-0.5 text-text-secondary">
          <Clock className="h-2.5 w-2.5" />
          {record.compute_duration_ms != null
            ? `${record.compute_duration_ms}ms`
            : '-'}
        </span>
        <span className="flex items-center gap-0.5 text-text-secondary">
          <Gauge className="h-2.5 w-2.5" />
          <span className={qualityScoreColor(record.quality_score)}>
            {record.quality_score != null ? record.quality_score.toFixed(1) : 'N/A'}
          </span>
        </span>
        <span className="ml-auto font-mono text-text-secondary">
          {record.computed_at ? new Date(record.computed_at).toLocaleString('zh-CN') : '-'}
        </span>
      </div>

      {/* 上游资产 */}
      {upstreamList.length > 0 && (
        <div className="mb-1.5">
          <div className="mb-1 text-[9px] text-text-secondary">上游资产：</div>
          <div className="flex flex-wrap gap-1">
            {upstreamList.map(([upstreamId, upstreamVersion]) => {
              const info = describeAssetId(upstreamId);
              return (
                <span
                  key={upstreamId}
                  className="inline-flex items-center gap-1 rounded border border-border bg-deep-space-2/40 px-1.5 py-0.5 text-[9px]"
                  title={upstreamId}
                >
                  <span className="text-quantum-blue">{info.type}</span>
                  <span className="text-text-primary">{info.label}</span>
                  {upstreamVersion && (
                    <span className="font-mono text-text-secondary">v{upstreamVersion}</span>
                  )}
                </span>
              );
            })}
          </div>
        </div>
      )}

      {/* 质量问题 */}
      {hasQualityIssues && (
        <div className="mt-1.5 rounded border border-quantum-orange/30 bg-quantum-orange/5 px-2 py-1">
          <div className="flex items-center gap-1 text-[9px] text-quantum-orange">
            <AlertTriangle className="h-2.5 w-2.5" />
            质量问题（{qualityIssues.length}）
          </div>
          <ul className="mt-1 space-y-0.5">
            {qualityIssues.slice(0, 3).map((issue, i) => {
              const issueObj = issue as Record<string, unknown>;
              const level = String(issueObj.level ?? '');
              const category = String(issueObj.category ?? '');
              const message = String(issueObj.message ?? JSON.stringify(issue));
              return (
                <li key={i} className="text-[9px] text-text-secondary">
                  <span
                    className={cn(
                      'mr-1 rounded px-1',
                      level === 'error' && 'bg-down/20 text-down',
                      level === 'warning' && 'bg-quantum-orange/20 text-quantum-orange',
                    )}
                  >
                    {level || category}
                  </span>
                  {message}
                </li>
              );
            })}
            {qualityIssues.length > 3 && (
              <li className="text-[9px] text-text-secondary">
                ...还有 {qualityIssues.length - 3} 个问题
              </li>
            )}
          </ul>
        </div>
      )}
    </div>
  );
};

/** 血缘加载骨架 */
const LineageLoadingSkeleton: React.FC = () => (
  <div className="space-y-2">
    {Array.from({ length: 2 }).map((_, i) => (
      <div key={i} className="rounded-md border border-border bg-deep-space/40 p-2.5">
        <div className="mb-2 flex gap-2">
          <Skeleton className="h-4 w-10" />
          <Skeleton className="h-4 w-16" />
          <Skeleton className="h-4 w-12" />
          <Skeleton className="h-4 w-14" />
        </div>
        <Skeleton className="h-3 w-full" />
        <Skeleton className="mt-1 h-3 w-2/3" />
      </div>
    ))}
  </div>
);

export default DataLineageDialog;
