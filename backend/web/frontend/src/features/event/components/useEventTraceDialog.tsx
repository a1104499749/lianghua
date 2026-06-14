/**
 * useEventTraceDialog - 全局事件追溯弹窗 Hook
 *
 * 监听 useEventStore.focusedEvent，自动渲染 EventTraceDialog
 * 任意模块设置 focusedEvent → 全局弹窗自动弹出
 */

import { useEventStore } from '@/stores/useEventStore';
import EventTraceDialog from '@/components/common/EventTraceDialog';

export interface UseEventTraceDialogOptions {
  /** 定位到K线回调 */
  onLocateKLine?: (timeKey: string) => void;
  /** 叠加到K线回调（按 feature_id） */
  onOverlayToChart?: (featureId: string) => void;
}

/**
 * 全局事件追溯弹窗 Hook
 *
 * 用法：
 * ```tsx
 * const { renderDialog } = useEventTraceDialog({ onLocateKLine: (t) => {...} });
 * return (
 *   <>
 *     <YourChart />
 *     {renderDialog()}
 *   </>
 * );
 * ```
 */
export function useEventTraceDialog(options: UseEventTraceDialogOptions = {}) {
  const focusedEvent = useEventStore((s) => s.focusedEvent);
  const focusEvent = useEventStore((s) => s.focusEvent);

  const renderDialog = () => (
    <EventTraceDialog
      event={focusedEvent}
      onClose={() => focusEvent(null)}
      onLocateKLine={options.onLocateKLine}
      onOverlayToChart={options.onOverlayToChart as never}
    />
  );

  return {
    /** 渲染弹窗的函数（返回 JSX） */
    renderDialog,
    /** 当前是否有焦点事件 */
    open: !!focusedEvent,
    /** 主动关闭 */
    close: () => focusEvent(null),
  };
}

export default useEventTraceDialog;
