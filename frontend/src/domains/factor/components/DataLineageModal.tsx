/**
 * DataLineageModal — 数据溯源弹窗
 *
 * Phase 2 核心组件，展示因子数据的完整血缘链路：
 *   - 基本信息：因子名、版本、计算时间、耗时、计算引擎
 *   - 数据血缘链路：从数据源到因子值的完整链路
 *   - 处理步骤：分步展示数据处理流程
 *   - 质量评分：进度条 + 颜色分级
 *   - 操作按钮：版本对比、回滚、复制血缘ID
 */

import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  Button,
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from '@shared/components/ui';
import { cn } from '@shared/utils/cn';
import {
  ArrowUp,
  CheckCircle2,
  Copy,
  Database,
  GitCompare,
  History,
  LineChart,
  Sparkles,
} from 'lucide-react';
import { useMemo, useState } from 'react';

// ── 类型定义 ──────────────────────────────────────────────

export interface LineageNode {
  /** 节点 ID */
  id: string;
  /** 节点名称 */
  label: string;
  /** 节点类型：'source' | 'intermediate' | 'result' */
  type: 'source' | 'intermediate' | 'result';
  /** 节点描述 */
  description?: string;
}

export interface ProcessingStep {
  /** 步骤序号 */
  step: number;
  /** 步骤名称 */
  name: string;
  /** 步骤描述 */
  description?: string;
}

export interface DataLineageModalProps {
  /** 是否打开 */
  open: boolean;
  /** 关闭回调 */
  onOpenChange: (open: boolean) => void;
  /** 因子名称 */
  factorName: string;
  /** 版本号 */
  version: string;
  /** 计算时间（ISO 字符串） */
  computeTime: string;
  /** 计算耗时（毫秒） */
  durationMs: number;
  /** 计算引擎 */
  engine: string;
  /** 质量评分（0-100） */
  qualityScore: number;
  /** 血缘链路节点（从源到结果，数组顺序即为链路方向） */
  lineageNodes: LineageNode[];
  /** 处理步骤 */
  steps: ProcessingStep[];
  /** 版本对比按钮点击回调（Phase 3 实现） */
  onVersionCompare?: () => void;
  /** 回滚按钮点击回调（Phase 3 实现） */
  onRollback?: () => void;
  /** 血缘 ID（用于复制） */
  lineageId: string;
}

// ── 质量评分颜色 ──────────────────────────────────────

export function getQualityColor(score: number): {
  bar: string; text: string; label: string; icon: string } {
  if (score >= 90) {
    return {
      bar: 'bg-quantum-growth',
      text: 'text-quantum-growth',
      label: '优秀',
      icon: '✓',
    };
  }
  if (score >= 70) {
    return {
      bar: 'bg-yellow-500',
      text: 'text-yellow-500',
      label: '良好',
      icon: '○',
    };
  }
  if (score >= 60) {
    return {
      bar: 'bg-orange-500',
      text: 'text-orange-500',
      label: '一般',
      icon: '△',
    };
  }
  return {
    bar: 'bg-quantum-loss',
    text: 'text-quantum-loss',
    label: '不合格',
    icon: '!',
  };
}

// ── 组件 ──────────────────────────────────────────────

export const DataLineageModal: React.FC<DataLineageModalProps> = ({
  open,
  onOpenChange,
  factorName,
  version,
  computeTime,
  durationMs,
  engine,
  qualityScore,
  lineageNodes,
  steps,
  onVersionCompare,
  onRollback,
  lineageId,
}) => {
  const [copied, setCopied] = useState(false);

  const quality = useMemo(() => getQualityColor(qualityScore), [qualityScore]);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(lineageId);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // 静默失败
    }
  };

  const formatTime = (iso: string): string => {
    try {
      return new Date(iso).toLocaleString('zh-CN', {
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
        hour12: false,
      });
    } catch {
      return iso;
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        className="w-[90vw] max-w-xl p-0 sm:max-w-lg"
        data-testid="data-lineage-modal"
      >
        <DialogHeader className="border-b border-border px-6 pb-3 pt-4">
          <DialogTitle className="flex items-center gap-2 text-base">
            <Database className="h-4 w-4 text-quantum-blue-light" />
            <span>数据溯源</span>
          </DialogTitle>
        </DialogHeader>

        <div className="max-h-[70vh] space-y-4 overflow-y-auto px-6 py-4">
          {/* ── 基本信息 ── */}
          <div
            className="space-y-2"
            data-testid="lineage-basic-info"
          >
            <div className="flex items-center justify-between">
              <span className="text-[11px] text-text-secondary">因子</span>
              <span
                className="font-mono text-[11px] font-medium text-text-primary"
                data-testid="lineage-factor-name"
              >
                {factorName}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-[11px] text-text-secondary">版本</span>
              <span
                className="font-mono text-[11px] text-text-primary"
                data-testid="lineage-version"
              >
                {version}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-[11px] text-text-secondary">计算时间</span>
              <span className="font-mono text-[11px] text-text-primary">
                {formatTime(computeTime)}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-[11px] text-text-secondary">耗时</span>
              <span className="font-mono text-[11px] text-text-primary">
                {durationMs}ms
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-[11px] text-text-secondary">计算引擎</span>
              <span
                className="font-mono text-[11px] text-text-primary"
                data-testid="lineage-engine"
              >
                {engine}
              </span>
            </div>
          </div>

          {/* ── 质量评分 ── */}
          <div
            className="rounded-md border border-border bg-deep-space/40 p-3"
            data-testid="lineage-quality-score"
          >
            <div className="mb-2 flex items-center justify-between">
              <span className="text-[11px] font-medium text-text-secondary">质量评分</span>
              <div className="flex items-center gap-1">
                <span
                  className={cn('font-mono text-sm font-bold', quality.text)}
                  data-testid="quality-score-value"
                >
                  {qualityScore}
                </span>
                <span className="text-[10px] text-text-secondary">/100</span>
                <CheckCircle2
                  className={cn('ml-1 h-3.5 w-3.5', quality.text)}
                  data-testid="quality-icon"
                />
              </div>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-border/50">
              <div
                className={cn('h-full rounded-full transition-all', quality.bar)}
                style={{ width: `${qualityScore}%` }}
                data-testid="quality-score-bar"
              />
            </div>
            <div className="mt-1 text-right">
              <span className={cn('text-[9px]', quality.text)}>
              {quality.label}
            </span>
            </div>
          </div>

          {/* ── 数据血缘链路 ── */}
          <div data-testid="lineage-chain">
            <h4 className="mb-2 text-[11px] font-medium text-text-secondary">
              数据血缘链路
            </h4>
            <div className="space-y-1">
              {lineageNodes.map((node, index) => (
                <div key={node.id}>
                  <LineageNodeItem node={node} />
                  {index < lineageNodes.length - 1 && (
                    <div className="ml-5 flex h-4 items-center justify-start">
                      <ArrowUp className="h-3 w-3 text-text-tertiary rotate-180" />
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>

          {/* ── 处理步骤 ── */}
          <div data-testid="lineage-steps">
            <h4 className="mb-2 text-[11px] font-medium text-text-secondary">
              处理步骤
            </h4>
            <ol className="space-y-2">
              {steps.map((step) => (
                <li
                  key={step.step}
                  className="flex gap-2"
                  data-testid={`processing-step-${step.step}`}
                >
                  <span className="flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-quantum-blue/20 text-[9px] font-bold text-quantum-blue-light">
                    {step.step}
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="text-[11px] font-medium text-text-primary">
                      {step.name}
                    </div>
                    {step.description && (
                      <div className="text-[10px] text-text-tertiary">
                        {step.description}
                      </div>
                    )}
                  </div>
                </li>
              ))}
            </ol>
          </div>
        </div>

        {/* ── 底部操作按钮 ── */}
        <div className="flex items-center justify-between gap-2 border-t border-border px-6 py-3">
          <div className="flex gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={onVersionCompare}
              className="h-7 gap-1 px-2.5 text-[10px]"
              data-testid="btn-version-compare"
            >
              <GitCompare className="h-3 w-3" />
              版本对比
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={onRollback}
              className="h-7 gap-1 px-2.5 text-[10px]"
              data-testid="btn-rollback"
            >
              <History className="h-3 w-3" />
              回滚
            </Button>
          </div>
          <TooltipProvider>
            <Tooltip>
              <TooltipTrigger asChild>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={handleCopy}
                  className="h-7 gap-1 px-2.5 text-[10px]"
                  data-testid="btn-copy-lineage-id"
                >
                  {copied ? (
                    <CheckCircle2 className="h-3 w-3 text-quantum-growth" />
                  ) : (
                    <Copy className="h-3 w-3" />
                  )}
                  {copied ? '已复制' : '复制血缘ID'}
                </Button>
              </TooltipTrigger>
              <TooltipContent>
                <p className="text-[10px]">点击复制血缘ID</p>
              </TooltipContent>
            </Tooltip>
          </TooltipProvider>
        </div>
      </DialogContent>
    </Dialog>
  );
};

// ── 子组件：血缘节点 ──────────────────────────────────

interface LineageNodeItemProps {
  node: LineageNode;
}

const LineageNodeItem: React.FC<LineageNodeItemProps> = ({ node }) => {
  const iconMap = {
    source: <Database className="h-3.5 w-3.5" />,
    intermediate: <LineChart className="h-3.5 w-3.5" />,
    result: <Sparkles className="h-3.5 w-3.5" />,
  };

  const colorMap = {
    source: 'text-quantum-blue-light bg-quantum-blue/20',
    intermediate: 'text-quantum-purple bg-quantum-purple/20',
    result: 'text-quantum-growth bg-quantum-growth/20',
  };

  return (
    <div
      className="flex items-center gap-2 rounded-md border border-border bg-deep-space/30 px-3 py-2"
      data-testid={`lineage-node-${node.id}`}
    >
      <div className={cn('flex h-7 w-7 shrink-0 items-center justify-center rounded-md', colorMap[node.type])}>
        {iconMap[node.type]}
      </div>
      <div className="min-w-0 flex-1">
        <div className="truncate text-[11px] font-medium text-text-primary">
          {node.label}
        </div>
        {node.description && (
          <div className="truncate text-[10px] text-text-tertiary">
            {node.description}
          </div>
        )}
      </div>
    </div>
  );
};

export default DataLineageModal;
