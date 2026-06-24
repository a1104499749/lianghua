/**
 * DataHealthDashboard — 数据基础设施健康度综合仪表盘
 *
 * Phase 3b：可观测中心前端（共享组件，非 9th 领域，遵守 8 领域硬约束）。
 *
 * 功能（5 个 Tab）：
 *   1. 总览：综合健康评分 + 关键指标（质量通过率/缓存命中/任务成功）
 *   2. 缓存：L1/L2/整体命中率
 *   3. 质量：校验覆盖率 + 最近质量事件
 *   4. DAG：任务队列 + 注册资产数
 *   5. 告警：告警规则列表 + 最近告警
 *
 * 数据源：orval 生成的 data-health hooks（禁止手写 fetch）
 *   - useGetHealthSnapshotApiV1DataHealthHealthGet
 *   - useGetCacheStatsApiV1DataHealthCacheStatsGet
 *   - useGetQualityCoverageApiV1DataHealthQualityCoverageGet
 *   - useGetQualityEventsApiV1DataHealthQualityEventsGet
 *   - useGetDagStatusApiV1DataHealthDagStatusGet
 *   - useListAlertRulesApiV1DataHealthAlertRulesGet
 *   - useGetAlertsApiV1DataHealthAlertsGet
 *
 * 触发点：StatusBar DH 指示器点击
 */

import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  Skeleton,
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from '@shared/components/ui';
import {
  useGetAlertsApiV1DataHealthAlertsGet,
  useGetCacheStatsApiV1DataHealthCacheStatsGet,
  useGetDagStatusApiV1DataHealthDagStatusGet,
  useGetHealthSnapshotApiV1DataHealthHealthGet,
  useGetQualityCoverageApiV1DataHealthQualityCoverageGet,
  useGetQualityEventsApiV1DataHealthQualityEventsGet,
  useListAlertRulesApiV1DataHealthAlertRulesGet,
} from '@infrastructure/api/generated/lianghuaQuantAPI';
import { cn } from '@shared/utils/cn';
import {
  Activity,
  AlertTriangle,
  Bell,
  CheckCircle2,
  Database,
  Gauge,
  HeartPulse,
  Layers,
  ListChecks,
  XCircle,
} from 'lucide-react';
import type React from 'react';

// ============ 类型定义（与后端 data_health.py 对齐） ============

interface HealthSnapshot {
  health_score?: number;
  metrics?: Record<string, { value?: number; threshold?: number; unit?: string; healthy?: boolean; timestamp?: string }>;
  quality_coverage?: { covered_types?: number; total_types?: number; coverage_rate?: number };
  quality_events_count?: number;
  alerts_count?: number;
}

interface HealthAlerts {
  alerts?: Array<{ level?: string; message?: string; timestamp?: string; metric_name?: string }>;
  count?: number;
}

interface CacheStats {
  l1_hit_rate?: number;
  l2_hit_rate?: number;
  overall_hit_rate?: number;
}

interface QualityCoverage {
  coverage?: Record<string, unknown>;
  covered_types?: number;
  total_types?: number;
  coverage_rate?: number;
}

interface QualityEvent {
  asset_type?: string;
  asset_id?: string;
  validator?: string;
  level?: string;
  message?: string;
  timestamp?: string;
}

interface QualityEventsResponse {
  events?: QualityEvent[];
  count?: number;
}

interface AlertRule {
  name: string;
  level: string;
  metric_name: string;
  condition: string;
  threshold: number;
  message_template: string;
  enabled: boolean;
  cooldown_seconds: number;
}

interface AlertRulesResponse {
  rules?: AlertRule[];
  count?: number;
}

interface DagStatus {
  queue_size?: number;
  queue_items?: Array<{ asset_id: string; priority: string }>;
  registered_assets?: number;
}

// ============ 类型守卫 ============

function isObject(data: unknown): data is Record<string, unknown> {
  return typeof data === 'object' && data !== null;
}

function asHealthSnapshot(data: unknown): HealthSnapshot | undefined {
  if (!isObject(data)) return undefined;
  return data as unknown as HealthSnapshot;
}

function asHealthAlerts(data: unknown): HealthAlerts | undefined {
  if (!isObject(data)) return undefined;
  return data as unknown as HealthAlerts;
}

function asCacheStats(data: unknown): CacheStats | undefined {
  if (!isObject(data)) return undefined;
  return data as unknown as CacheStats;
}

function asQualityCoverage(data: unknown): QualityCoverage | undefined {
  if (!isObject(data)) return undefined;
  return data as unknown as QualityCoverage;
}

function asQualityEvents(data: unknown): QualityEventsResponse | undefined {
  if (!isObject(data)) return undefined;
  return data as unknown as QualityEventsResponse;
}

function asAlertRules(data: unknown): AlertRulesResponse | undefined {
  if (!isObject(data)) return undefined;
  return data as unknown as AlertRulesResponse;
}

function asDagStatus(data: unknown): DagStatus | undefined {
  if (!isObject(data)) return undefined;
  return data as unknown as DagStatus;
}

// ============ 辅助函数 ============

function scoreColor(score: number | null | undefined): string {
  if (score == null) return 'text-text-tertiary';
  if (score >= 90) return 'text-quantum-growth';
  if (score >= 70) return 'text-yellow-500';
  return 'text-quantum-loss';
}

function scoreBg(score: number | null | undefined): string {
  if (score == null) return 'bg-border';
  if (score >= 90) return 'bg-quantum-growth';
  if (score >= 70) return 'bg-yellow-500';
  return 'bg-quantum-loss';
}

function levelColor(level: string | undefined): string {
  if (level === 'P0_CRITICAL') return 'text-quantum-loss';
  if (level === 'P1_WARNING') return 'text-yellow-500';
  return 'text-quantum-blue-light';
}

function levelDot(level: string | undefined): string {
  if (level === 'P0_CRITICAL') return 'bg-quantum-loss';
  if (level === 'P1_WARNING') return 'bg-yellow-500';
  return 'bg-quantum-blue-light';
}

function fmtPct(v: number | null | undefined): string {
  if (v == null) return '—';
  return `${v.toFixed(1)}%`;
}

function fmtTime(ts: string | undefined): string {
  if (!ts) return '';
  try {
    return new Date(ts).toLocaleTimeString('zh-CN', { hour12: false });
  } catch {
    return ts;
  }
}

// ============ 主组件 ============

export interface DataHealthDashboardProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export const DataHealthDashboard: React.FC<DataHealthDashboardProps> = ({ open, onOpenChange }) => {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-4xl">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2 font-display">
            <HeartPulse className="h-4 w-4 text-quantum-blue" />
            数据基础设施健康度
          </DialogTitle>
        </DialogHeader>
        <Tabs defaultValue="overview" className="w-full">
          <TabsList className="grid w-full grid-cols-5">
            <TabsTrigger value="overview" className="text-[10px]">
              <Gauge className="mr-1 h-3 w-3" />
              总览
            </TabsTrigger>
            <TabsTrigger value="cache" className="text-[10px]">
              <Layers className="mr-1 h-3 w-3" />
              缓存
            </TabsTrigger>
            <TabsTrigger value="quality" className="text-[10px]">
              <CheckCircle2 className="mr-1 h-3 w-3" />
              质量
            </TabsTrigger>
            <TabsTrigger value="dag" className="text-[10px]">
              <Activity className="mr-1 h-3 w-3" />
              DAG
            </TabsTrigger>
            <TabsTrigger value="alerts" className="text-[10px]">
              <Bell className="mr-1 h-3 w-3" />
              告警
            </TabsTrigger>
          </TabsList>

          <TabsContent value="overview" className="mt-3">
            <OverviewTab open={open} />
          </TabsContent>
          <TabsContent value="cache" className="mt-3">
            <CacheTab open={open} />
          </TabsContent>
          <TabsContent value="quality" className="mt-3">
            <QualityTab open={open} />
          </TabsContent>
          <TabsContent value="dag" className="mt-3">
            <DagTab open={open} />
          </TabsContent>
          <TabsContent value="alerts" className="mt-3">
            <AlertsTab open={open} />
          </TabsContent>
        </Tabs>
      </DialogContent>
    </Dialog>
  );
};

// ============ Tab 1: 总览 ============

function OverviewTab({ open }: { open: boolean }) {
  const { data: rawSnapshot, isLoading } = useGetHealthSnapshotApiV1DataHealthHealthGet<Record<string, unknown>>({
    query: { enabled: open, refetchInterval: 5000, retry: false },
  });
  const snapshot = asHealthSnapshot(rawSnapshot);

  if (isLoading) {
    return <Skeleton className="h-48 w-full" />;
  }

  const score = snapshot?.health_score;
  const metrics = snapshot?.metrics ?? {};
  const metricList = [
    { key: 'quality_pass_rate', label: '质量通过率', unit: '%', threshold: 99 },
    { key: 'l1_hit_rate', label: 'L1 缓存命中', unit: '%', threshold: 90 },
    { key: 'l2_hit_rate', label: 'L2 缓存命中', unit: '%', threshold: 80 },
    { key: 'overall_hit_rate', label: '整体缓存命中', unit: '%', threshold: 95 },
    { key: 'task_success_rate', label: '任务成功率', unit: '%', threshold: 99 },
  ];

  return (
    <div className="space-y-3">
      {/* 健康评分大数字 */}
      <div className="flex items-center justify-between rounded-md border border-border bg-deep-space/40 px-4 py-3">
        <div className="flex items-center gap-3">
          <HeartPulse className={cn('h-8 w-8', score != null && score < 90 && 'animate-pulse', scoreColor(score))} />
          <div>
            <div className="text-[10px] text-text-secondary">综合健康度</div>
            <div className={cn('font-mono text-3xl font-bold', scoreColor(score))}>
              {score != null ? Math.round(score) : '—'}
            </div>
          </div>
        </div>
        <div className="flex-1 px-4">
          <div className="h-2 overflow-hidden rounded-full bg-border">
            <div
              className={cn('h-full rounded-full transition-all', scoreBg(score))}
              style={{ width: `${score ?? 0}%` }}
            />
          </div>
          <div className="mt-1 flex justify-between text-[9px] text-text-tertiary">
            <span>0</span>
            <span>70（警告）</span>
            <span>90（健康）</span>
            <span>100</span>
          </div>
        </div>
      </div>

      {/* 关键指标网格 */}
      <div>
        <div className="mb-2 flex items-center gap-1.5 text-[10px] font-medium text-text-secondary">
          <ListChecks className="h-3 w-3" />
          关键指标
        </div>
        <div className="grid grid-cols-5 gap-2">
          {metricList.map((m) => {
            const val = metrics[m.key]?.value;
            const healthy = val != null && val >= m.threshold;
            return (
              <div
                key={m.key}
                className={cn(
                  'flex flex-col items-center rounded border bg-deep-space/40 px-2 py-2',
                  healthy ? 'border-quantum-growth/30' : 'border-yellow-500/30',
                )}
              >
                <span className="text-[9px] text-text-tertiary">{m.label}</span>
                <span
                  className={cn(
                    'mt-1 font-mono text-sm font-bold',
                    healthy ? 'text-quantum-growth' : 'text-yellow-500',
                    val == null && 'text-text-tertiary',
                  )}
                >
                  {val != null ? val.toFixed(1) : '—'}
                </span>
                <span className="text-[8px] text-text-tertiary">阈值 {m.threshold}{m.unit}</span>
              </div>
            );
          })}
        </div>
      </div>

      {/* 质量覆盖率摘要 */}
      {snapshot?.quality_coverage && (
        <div className="rounded-md border border-border bg-deep-space/40 px-3 py-2">
          <div className="flex items-center justify-between text-[10px]">
            <span className="text-text-secondary">质量校验覆盖率</span>
            <span className="font-mono text-text-primary">
              {snapshot.quality_coverage.covered_types ?? 0} / {snapshot.quality_coverage.total_types ?? 8} 类型
              {' · '}
              <span className={cn((snapshot.quality_coverage.coverage_rate ?? 0) >= 100 ? 'text-quantum-growth' : 'text-yellow-500')}>
                {fmtPct(snapshot.quality_coverage.coverage_rate)}
              </span>
            </span>
          </div>
        </div>
      )}
    </div>
  );
}

// ============ Tab 2: 缓存 ============

function CacheTab({ open }: { open: boolean }) {
  const { data: rawStats, isLoading } = useGetCacheStatsApiV1DataHealthCacheStatsGet<Record<string, unknown>>({
    query: { enabled: open, refetchInterval: 5000, retry: false },
  });
  const stats = asCacheStats(rawStats);

  if (isLoading) {
    return <Skeleton className="h-32 w-full" />;
  }

  const cacheLevels = [
    { key: 'l1_hit_rate', label: 'L1 内存缓存', threshold: 90, desc: '热点数据，亚毫秒响应' },
    { key: 'l2_hit_rate', label: 'L2 磁盘缓存', threshold: 80, desc: 'SQLite 持久化缓存' },
    { key: 'overall_hit_rate', label: '整体命中率', threshold: 95, desc: 'L1 + L2 综合命中' },
  ];

  return (
    <div className="space-y-2">
      <div className="mb-2 flex items-center gap-1.5 text-[10px] font-medium text-text-secondary">
        <Layers className="h-3 w-3" />
        分层缓存命中率
      </div>
      {cacheLevels.map((c) => {
        const val = stats?.[c.key as keyof CacheStats] as number | undefined;
        const healthy = val != null && val >= c.threshold;
        return (
          <div key={c.key} className="rounded-md border border-border bg-deep-space/40 px-3 py-2">
            <div className="flex items-center justify-between">
              <div>
                <span className="text-[10px] font-medium text-text-primary">{c.label}</span>
                <span className="ml-2 text-[9px] text-text-tertiary">{c.desc}</span>
              </div>
              <span
                className={cn(
                  'font-mono text-sm font-bold',
                  healthy ? 'text-quantum-growth' : 'text-yellow-500',
                  val == null && 'text-text-tertiary',
                )}
              >
                {fmtPct(val)}
              </span>
            </div>
            <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-border">
              <div
                className={cn('h-full rounded-full transition-all', healthy ? 'bg-quantum-growth' : 'bg-yellow-500')}
                style={{ width: `${val ?? 0}%` }}
              />
            </div>
            <div className="mt-0.5 text-[8px] text-text-tertiary">目标阈值: {c.threshold}%</div>
          </div>
        );
      })}
    </div>
  );
}

// ============ Tab 3: 质量 ============

function QualityTab({ open }: { open: boolean }) {
  const { data: rawCoverage, isLoading: covLoading } = useGetQualityCoverageApiV1DataHealthQualityCoverageGet<Record<string, unknown>>({
    query: { enabled: open, retry: false },
  });
  const { data: rawEvents, isLoading: evLoading } = useGetQualityEventsApiV1DataHealthQualityEventsGet<Record<string, unknown>>(
    { limit: 20 },
    { query: { enabled: open, refetchInterval: 10000, retry: false } },
  );
  const coverage = asQualityCoverage(rawCoverage);
  const eventsResp = asQualityEvents(rawEvents);
  const events = eventsResp?.events ?? [];

  if (covLoading || evLoading) {
    return <Skeleton className="h-48 w-full" />;
  }

  return (
    <div className="space-y-3">
      {/* 覆盖率 */}
      <div className="rounded-md border border-border bg-deep-space/40 px-3 py-2">
        <div className="mb-1 flex items-center gap-1.5 text-[10px] font-medium text-text-secondary">
          <CheckCircle2 className="h-3 w-3" />
          质量校验覆盖率
        </div>
        <div className="flex items-center justify-between">
          <span className="font-mono text-sm text-text-primary">
            {coverage?.covered_types ?? 0} / {coverage?.total_types ?? 8} 数据类型
          </span>
          <span
            className={cn(
              'font-mono text-sm font-bold',
              (coverage?.coverage_rate ?? 0) >= 100 ? 'text-quantum-growth' : 'text-yellow-500',
            )}
          >
            {fmtPct(coverage?.coverage_rate)}
          </span>
        </div>
        <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-border">
          <div
            className={cn(
              'h-full rounded-full transition-all',
              (coverage?.coverage_rate ?? 0) >= 100 ? 'bg-quantum-growth' : 'bg-yellow-500',
            )}
            style={{ width: `${coverage?.coverage_rate ?? 0}%` }}
          />
        </div>
      </div>

      {/* 质量事件 */}
      <div>
        <div className="mb-2 flex items-center gap-1.5 text-[10px] font-medium text-text-secondary">
          <AlertTriangle className="h-3 w-3" />
          最近质量事件 {eventsResp?.count != null && eventsResp.count > 0 ? `(${eventsResp.count})` : ''}
        </div>
        {events.length === 0 ? (
          <div className="rounded-md border border-border bg-deep-space/40 px-3 py-4 text-center text-[10px] text-text-tertiary">
            无质量事件
          </div>
        ) : (
          <ul className="max-h-60 space-y-1 overflow-y-auto scrollbar-thin">
            {events.map((ev, i) => (
              <li
                key={i}
                className="flex items-start gap-2 rounded border border-border/50 bg-deep-space/40 px-2 py-1.5 text-[10px]"
              >
                <span
                  className={cn(
                    'mt-0.5 h-1.5 w-1.5 shrink-0 rounded-full',
                    ev.level === 'error' && 'bg-quantum-loss',
                    ev.level === 'warning' && 'bg-yellow-500',
                    (!ev.level || ev.level === 'info') && 'bg-quantum-blue-light',
                  )}
                />
                <div className="flex-1">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-text-secondary">
                      {ev.asset_type ?? '—'} · {ev.validator ?? '—'}
                    </span>
                    <span className="text-[8px] text-text-tertiary">{fmtTime(ev.timestamp)}</span>
                  </div>
                  <p className="text-text-primary">{ev.message ?? '—'}</p>
                  {ev.asset_id && (
                    <p className="mt-0.5 font-mono text-[8px] text-text-tertiary">{ev.asset_id}</p>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

// ============ Tab 4: DAG ============

function DagTab({ open }: { open: boolean }) {
  const { data: rawStatus, isLoading } = useGetDagStatusApiV1DataHealthDagStatusGet<Record<string, unknown>>({
    query: { enabled: open, refetchInterval: 3000, retry: false },
  });
  const status = asDagStatus(rawStatus);

  if (isLoading) {
    return <Skeleton className="h-32 w-full" />;
  }

  const queueItems = status?.queue_items ?? [];

  return (
    <div className="space-y-3">
      {/* DAG 概览 */}
      <div className="grid grid-cols-2 gap-2">
        <div className="rounded-md border border-border bg-deep-space/40 px-3 py-2">
          <div className="flex items-center gap-1.5 text-[9px] text-text-tertiary">
            <Activity className="h-3 w-3" />
            队列大小
          </div>
          <div className="mt-1 font-mono text-xl font-bold text-text-primary">{status?.queue_size ?? 0}</div>
        </div>
        <div className="rounded-md border border-border bg-deep-space/40 px-3 py-2">
          <div className="flex items-center gap-1.5 text-[9px] text-text-tertiary">
            <Database className="h-3 w-3" />
            注册资产数
          </div>
          <div className="mt-1 font-mono text-xl font-bold text-text-primary">{status?.registered_assets ?? 0}</div>
        </div>
      </div>

      {/* 队列详情 */}
      <div>
        <div className="mb-2 flex items-center gap-1.5 text-[10px] font-medium text-text-secondary">
          <ListChecks className="h-3 w-3" />
          任务队列
        </div>
        {queueItems.length === 0 ? (
          <div className="rounded-md border border-border bg-deep-space/40 px-3 py-4 text-center text-[10px] text-text-tertiary">
            队列为空
          </div>
        ) : (
          <ul className="max-h-48 space-y-1 overflow-y-auto scrollbar-thin">
            {queueItems.map((item, i) => (
              <li
                key={i}
                className="flex items-center justify-between rounded border border-border/50 bg-deep-space/40 px-2 py-1.5 text-[10px]"
              >
                <span className="font-mono text-text-primary">{item.asset_id}</span>
                <span
                  className={cn(
                    'rounded px-1.5 py-0.5 font-mono text-[9px]',
                    item.priority === 'HIGH' && 'bg-quantum-loss/20 text-quantum-loss',
                    item.priority === 'NORMAL' && 'bg-quantum-blue/20 text-quantum-blue-light',
                    item.priority === 'LOW' && 'bg-border text-text-tertiary',
                  )}
                >
                  {item.priority}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

// ============ Tab 5: 告警 ============

function AlertsTab({ open }: { open: boolean }) {
  const { data: rawRules, isLoading: rulesLoading } = useListAlertRulesApiV1DataHealthAlertRulesGet<Record<string, unknown>>({
    query: { enabled: open, retry: false },
  });
  const { data: rawAlerts, isLoading: alertsLoading } = useGetAlertsApiV1DataHealthAlertsGet<Record<string, unknown>>(
    { limit: 20 },
    { query: { enabled: open, refetchInterval: 10000, retry: false } },
  );
  const rulesResp = asAlertRules(rawRules);
  const alertsResp = asHealthAlerts(rawAlerts);
  const rules = rulesResp?.rules ?? [];
  const alerts = alertsResp?.alerts ?? [];

  if (rulesLoading || alertsLoading) {
    return <Skeleton className="h-48 w-full" />;
  }

  return (
    <div className="space-y-3">
      {/* 告警规则 */}
      <div>
        <div className="mb-2 flex items-center gap-1.5 text-[10px] font-medium text-text-secondary">
          <Bell className="h-3 w-3" />
          告警规则 {rulesResp?.count != null && rulesResp.count > 0 ? `(${rulesResp.count})` : ''}
        </div>
        {rules.length === 0 ? (
          <div className="rounded-md border border-border bg-deep-space/40 px-3 py-4 text-center text-[10px] text-text-tertiary">
            无告警规则
          </div>
        ) : (
          <ul className="space-y-1">
            {rules.map((rule) => (
              <li
                key={rule.name}
                className="flex items-center justify-between rounded border border-border/50 bg-deep-space/40 px-2 py-1.5 text-[10px]"
              >
                <div className="flex items-center gap-2">
                  <span
                    className={cn(
                      'h-1.5 w-1.5 rounded-full',
                      rule.level === 'P0_CRITICAL' && 'bg-quantum-loss',
                      rule.level === 'P1_WARNING' && 'bg-yellow-500',
                      rule.level === 'P2_INFO' && 'bg-quantum-blue-light',
                    )}
                  />
                  <span className="font-mono text-text-primary">{rule.name}</span>
                  <span className="text-[8px] text-text-tertiary">
                    {rule.metric_name} {rule.condition} {rule.threshold}
                  </span>
                </div>
                <div className="flex items-center gap-1">
                  {rule.enabled ? (
                    <CheckCircle2 className="h-3 w-3 text-quantum-growth" />
                  ) : (
                    <XCircle className="h-3 w-3 text-text-tertiary" />
                  )}
                  <span className="text-[8px] text-text-tertiary">{rule.cooldown_seconds}s</span>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>

      {/* 最近告警 */}
      <div>
        <div className="mb-2 flex items-center gap-1.5 text-[10px] font-medium text-text-secondary">
          <AlertTriangle className="h-3 w-3" />
          最近告警 {alertsResp?.count != null && alertsResp.count > 0 ? `(${alertsResp.count})` : ''}
        </div>
        {alerts.length === 0 ? (
          <div className="rounded-md border border-border bg-deep-space/40 px-3 py-4 text-center text-[10px] text-text-tertiary">
            无告警
          </div>
        ) : (
          <ul className="max-h-48 space-y-1 overflow-y-auto scrollbar-thin">
            {alerts.map((a, i) => (
              <li
                key={i}
                className="flex items-start gap-2 rounded border border-border/50 bg-deep-space/40 px-2 py-1.5 text-[10px]"
              >
                <span className={cn('mt-0.5 h-1.5 w-1.5 shrink-0 rounded-full', levelDot(a.level))} />
                <div className="flex-1">
                  <div className="flex items-center justify-between">
                    <span className={cn('font-mono text-[9px]', levelColor(a.level))}>{a.level ?? '—'}</span>
                    <span className="text-[8px] text-text-tertiary">{fmtTime(a.timestamp)}</span>
                  </div>
                  <p className="text-text-primary">{a.message ?? '—'}</p>
                  {a.metric_name && (
                    <p className="mt-0.5 font-mono text-[8px] text-text-tertiary">指标: {a.metric_name}</p>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

export default DataHealthDashboard;
