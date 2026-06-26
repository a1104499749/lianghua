/**
 * DagVisualization — DAG 引擎状态可视化（紧凑侧栏版）
 *
 * 数据源：orval hook `useGetDagStatusApiV1DataHealthDagStatusGet`
 *   GET /api/v1/data-health/dag/status
 *   响应: { queue_size, queue_items: [{asset_id, priority}], registered_assets }
 *
 * 设计：
 *   - 将队列任务按资产类型（kline/factor/signal/...）分层展示
 *   - 层间用 SVG 连线表示依赖方向（上游 → 下游）
 *   - 每个节点显示：asset_id（截断）、状态徽章、优先级徽章
 *   - 队列首项标记为 LOADING，其余为 PENDING
 *   - 优先级映射：HIGH→P0, NORMAL→P1, LOW→P2, 其余→P3
 *   - 每 10 秒自动刷新
 *
 * V5 样式：bg-surface-1 / border-border / text-text-* 语义令牌
 */

import { useGetDagStatusApiV1DataHealthDagStatusGet } from '@infrastructure/api/generated/lianghuaQuantAPI';
import { Skeleton } from '@shared/components/ui';
import { cn } from '@shared/utils/cn';
import { Activity, Database, GitBranch } from 'lucide-react';
import type React from 'react';
import { useMemo } from 'react';

// ============ 类型定义（与后端 data_health.py 对齐） ============

interface DagQueueItem {
  asset_id: string;
  priority: string;
}

interface DagStatusData {
  queue_size?: number;
  queue_items?: DagQueueItem[];
  registered_assets?: number;
}

type NodeStatus = 'READY' | 'LOADING' | 'STALE' | 'ERROR' | 'PENDING';
type NodePriority = 'P0' | 'P1' | 'P2' | 'P3';

interface DagNode {
  asset_id: string;
  short_id: string;
  type: string;
  priority: NodePriority;
  status: NodeStatus;
}

// ============ 类型守卫 ============

function isObject(data: unknown): data is Record<string, unknown> {
  return typeof data === 'object' && data !== null;
}

function asDagStatus(data: unknown): DagStatusData | undefined {
  return isObject(data) ? (data as unknown as DagStatusData) : undefined;
}

// ============ 映射函数 ============

/** 后端 priority(HIGH/NORMAL/LOW) → P0-P3 */
function mapPriority(p: string): NodePriority {
  if (p === 'HIGH') return 'P0';
  if (p === 'NORMAL') return 'P1';
  if (p === 'LOW') return 'P2';
  return 'P3';
}

/** 从 asset_id 提取资产类型（前缀） */
function assetType(assetId: string): string {
  return assetId.split(':')[0]?.toLowerCase() || 'asset';
}

/** 截断 asset_id 用于紧凑展示 */
function truncateId(assetId: string, max = 18): string {
  if (assetId.length <= max) return assetId;
  return `${assetId.slice(0, max - 1)}…`;
}

// ============ 样式映射 ============

/** 状态 → 语义令牌颜色 */
const STATUS_STYLES: Record<NodeStatus, { text: string; bg: string; border: string; dot: string; label: string }> = {
  READY: { text: 'text-up', bg: 'bg-up/10', border: 'border-up/30', dot: 'bg-up', label: 'READY' },
  LOADING: { text: 'text-accent', bg: 'bg-accent/10', border: 'border-accent/30', dot: 'bg-accent', label: 'LOAD' },
  STALE: { text: 'text-warning', bg: 'bg-warning/10', border: 'border-warning/30', dot: 'bg-warning', label: 'STALE' },
  ERROR: { text: 'text-down', bg: 'bg-down/10', border: 'border-down/30', dot: 'bg-down', label: 'ERR' },
  PENDING: { text: 'text-text-tertiary', bg: 'bg-surface-3/40', border: 'border-border/50', dot: 'bg-text-tertiary', label: 'PEND' },
};

/** 优先级 → 徽章样式 */
const PRIORITY_STYLES: Record<NodePriority, string> = {
  P0: 'bg-down/20 text-down border-down/30',
  P1: 'bg-warning/20 text-warning border-warning/30',
  P2: 'bg-accent/20 text-accent border-accent/30',
  P3: 'bg-surface-3 text-text-tertiary border-border',
};

/** 资产类型分层顺序（上游 → 下游） */
const LAYER_ORDER = ['kline', 'factor', 'signal', 'strategy', 'backtest', 'portfolio', 'risk', 'report'];

/** 资产类型 → 显示名 */
const TYPE_LABEL: Record<string, string> = {
  kline: 'K线',
  factor: '因子',
  signal: '信号',
  strategy: '策略',
  backtest: '回测',
  portfolio: '组合',
  risk: '风控',
  report: '报告',
};

// ============ 主组件 ============

export interface DagVisualizationProps {
  className?: string;
}

export const DagVisualization: React.FC<DagVisualizationProps> = ({ className }) => {
  const { data: rawData, isLoading } = useGetDagStatusApiV1DataHealthDagStatusGet<Record<string, unknown>>({
    query: { refetchInterval: 10000, retry: false, refetchOnWindowFocus: false },
  });
  const status = asDagStatus(rawData);

  const queueSize = status?.queue_size ?? 0;
  const registeredAssets = status?.registered_assets ?? 0;
  const hasData = (status?.queue_items?.length ?? 0) > 0;

  // 按资产类型分组并排序
  const layers = useMemo<Array<{ type: string; label: string; nodes: DagNode[] }>>(() => {
    const items = status?.queue_items ?? [];
    const groups = new Map<string, DagNode[]>();
    items.forEach((item, idx) => {
      const type = assetType(item.asset_id);
      const node: DagNode = {
        asset_id: item.asset_id,
        short_id: truncateId(item.asset_id),
        type,
        priority: mapPriority(item.priority),
        // 队列首项视为处理中，其余为待处理
        status: idx === 0 ? 'LOADING' : 'PENDING',
      };
      if (!groups.has(type)) groups.set(type, []);
      groups.get(type)!.push(node);
    });
    return [...groups.entries()]
      .map(([type, nodes]) => ({
        type,
        label: TYPE_LABEL[type] ?? type.toUpperCase(),
        nodes,
      }))
      .sort((a, b) => {
        const ia = LAYER_ORDER.indexOf(a.type);
        const ib = LAYER_ORDER.indexOf(b.type);
        return (ia === -1 ? 99 : ia) - (ib === -1 ? 99 : ib);
      });
  }, [status]);

  return (
    <section
      className={cn(
        'flex flex-col rounded border border-border bg-surface-1 overflow-hidden',
        className,
      )}
    >
      {/* 标题栏 */}
      <div className="flex items-center gap-1.5 px-2.5 py-1.5 border-b border-border bg-surface-2/50">
        <GitBranch className="h-3.5 w-3.5 text-accent shrink-0" />
        <span className="text-[11px] font-semibold text-text-primary">DAG 引擎</span>
        <span className="ml-auto flex items-center gap-1 text-[8px] text-text-tertiary">
          <span className="h-1 w-1 rounded-full bg-accent animate-pulse" />
          10s
        </span>
      </div>

      {/* 统计概览 */}
      <div className="grid grid-cols-2 gap-1.5 p-2 border-b border-border/60">
        <div className="rounded-sm border border-border/60 bg-surface-2/50 px-2 py-1.5">
          <div className="flex items-center gap-1 text-[8px] text-text-tertiary">
            <Activity className="h-2.5 w-2.5" />
            队列
          </div>
          <div className="mt-0.5 font-mono text-sm font-bold text-text-primary tabular-nums">{queueSize}</div>
        </div>
        <div className="rounded-sm border border-border/60 bg-surface-2/50 px-2 py-1.5">
          <div className="flex items-center gap-1 text-[8px] text-text-tertiary">
            <Database className="h-2.5 w-2.5" />
            注册资产
          </div>
          <div className="mt-0.5 font-mono text-sm font-bold text-text-primary tabular-nums">{registeredAssets}</div>
        </div>
      </div>

      {/* DAG 图主体 */}
      <div className="min-h-0 flex-1 overflow-y-auto p-2">
        {isLoading && <DagSkeleton />}

        {!isLoading && !hasData && <DagEmptyState />}

        {!isLoading && hasData && (
          <div className="space-y-0">
            {layers.map((layer, idx) => (
              <div key={layer.type}>
                <DagLayer label={layer.label} nodes={layer.nodes} />
                {idx < layers.length - 1 && <DagConnector />}
              </div>
            ))}
          </div>
        )}
      </div>
    </section>
  );
};

// ============ 子组件 ============

/** DAG 分层（一行：类型标签 + 节点列表） */
interface DagLayerProps {
  label: string;
  nodes: DagNode[];
}

const DagLayer: React.FC<DagLayerProps> = ({ label, nodes }) => (
  <div className="flex items-start gap-1.5">
    {/* 左侧类型标签列 */}
    <div className="shrink-0 w-10 pt-1">
      <span className="inline-block w-full rounded-sm bg-accent/10 border border-accent/20 px-1 py-0.5 text-center text-[8px] font-semibold text-accent leading-none">
        {label}
      </span>
      <div className="mt-1 text-center font-mono text-[7px] text-text-muted">{nodes.length}</div>
    </div>
    {/* 右侧节点列表 */}
    <div className="min-w-0 flex-1 space-y-1">
      {nodes.map((node, i) => (
        <DagNodeCard key={`${node.asset_id}-${i}`} node={node} />
      ))}
    </div>
  </div>
);

/** 单个 DAG 节点卡片 */
interface DagNodeCardProps {
  node: DagNode;
}

const DagNodeCard: React.FC<DagNodeCardProps> = ({ node }) => {
  const s = STATUS_STYLES[node.status];
  return (
    <div className={cn('rounded-sm border px-1.5 py-1 flex items-center gap-1.5', s.bg, s.border)}>
      {/* 状态圆点 */}
      <span className={cn('h-1.5 w-1.5 rounded-full shrink-0', s.dot, node.status === 'LOADING' && 'animate-pulse')} />
      {/* asset_id（截断） */}
      <span className="min-w-0 flex-1 font-mono text-[9px] text-text-primary truncate" title={node.asset_id}>
        {node.short_id}
      </span>
      {/* 状态徽章 */}
      <span className={cn('shrink-0 rounded-sm border px-1 py-px text-[7px] font-bold leading-none', s.bg, s.border, s.text)}>
        {s.label}
      </span>
      {/* 优先级徽章 */}
      <span className={cn('shrink-0 rounded-sm border px-1 py-px text-[7px] font-bold leading-none', PRIORITY_STYLES[node.priority])}>
        {node.priority}
      </span>
    </div>
  );
};

/** 分层间连线（上游 → 下游，SVG 向下箭头） */
const DagConnector: React.FC = () => (
  <div className="flex justify-center py-1" aria-hidden="true">
    <svg width="12" height="14" viewBox="0 0 12 14" fill="none" className="text-text-muted">
      <line x1="6" y1="0" x2="6" y2="9" stroke="currentColor" strokeWidth="1" strokeDasharray="2 2" />
      <path d="M3 8 L6 12 L9 8" stroke="currentColor" strokeWidth="1" fill="none" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  </div>
);

/** 加载骨架屏 */
const DagSkeleton: React.FC = () => (
  <div className="space-y-2">
    {[0, 1, 2].map((i) => (
      <div key={i} className="flex items-start gap-1.5">
        <div className="w-10 shrink-0">
          <Skeleton className="h-4 w-full" />
        </div>
        <div className="flex-1 space-y-1">
          <Skeleton className="h-5 w-full" />
          <Skeleton className="h-5 w-3/4" />
        </div>
      </div>
    ))}
  </div>
);

/** 空状态 */
const DagEmptyState: React.FC = () => (
  <div className="rounded-sm border border-dashed border-border/40 bg-surface-2/30 px-3 py-6 text-center">
    <GitBranch className="mx-auto h-5 w-5 text-text-muted mb-1.5" />
    <div className="text-[10px] text-text-tertiary">队列为空</div>
    <div className="text-[8px] text-text-muted mt-0.5">无待处理 DAG 任务</div>
  </div>
);

export default DagVisualization;
