/**
 * 公用组件导出入口
 * 实现模块化开发，统一组件导出
 */

export { default as ChartCard } from './ChartCard';
export { default as ConfirmDialog } from './ConfirmDialog';
export { default as DataTable } from './DataTable';
export { default as EmptyState } from './EmptyState';
export { default as ErrorBoundary } from './ErrorBoundary';
export { default as LoadingSpinner } from './LoadingSpinner';
export { default as NotificationBar } from './NotificationBar';
export { NotificationProvider } from './NotificationProvider';
export { withLazyBoundary } from './LazyBoundary';
export { default as StatCard, formatVolume, formatPercent, formatPrice, StatItemRow } from './StatCard';
export { default as TabPanel } from './TabPanel';
export type { StatItem, StatCardProps } from './StatCard';
export { notify, useNotificationStore, useNotifyError } from '@/stores/useNotificationStore';
export type { Notification, NotificationSeverity, CreateNotificationInput, NotificationAction, NotificationPosition } from '@/types/notification';