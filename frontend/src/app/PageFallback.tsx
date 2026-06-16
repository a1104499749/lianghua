/**
 * PageFallback — Suspense fallback for lazy-loaded 8 domain pages.
 *
 * 依据 docs/ui/07_渲染架构设计_Quant_Terminal_Pro.md §3
 *   - 路由级代码分割时显示品牌化加载态
 *   - Quantum 渐变进度条 + 标题 + 副标签
 */

import { QuantumText } from '@shared/components/quantum';
import { Skeleton } from '@shared/components/ui';

export interface PageFallbackProps {
  label?: string;
  /** 高度（覆盖整个视口） */
  fullHeight?: boolean;
}

export function PageFallback({ label = '加载中…', fullHeight = true }: PageFallbackProps) {
  return (
    <div
      className={`flex w-full ${fullHeight ? 'h-[calc(100vh-88px)]' : ''} flex-col items-center justify-center gap-4 p-8`}
    >
      <QuantumText as="h2" animated className="font-display text-2xl font-semibold">
        QuantTerminal
      </QuantumText>
      <p className="text-sm text-text-secondary">{label}</p>
      <div className="flex w-64 flex-col gap-2">
        <Skeleton className="h-2 w-full" />
        <Skeleton className="h-2 w-3/4" />
        <Skeleton className="h-2 w-1/2" />
      </div>
    </div>
  );
}

export default PageFallback;
