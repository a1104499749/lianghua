/**
 * Notification types - 通知系统类型定义
 *
 * 设计为模块化、可扩展的通知系统，支持：
 * - 严重程度分级
 * - 自定义操作按钮
 * - 模块/来源标签
 * - 持久/自动消失
 * - 详情展开
 */

import type { ReactNode } from 'react';
import type { ToastType } from './common';

/** 通知严重程度（复用现有 ToastType） */
export type NotificationSeverity = ToastType;

/** 单个通知的 UI 操作按钮 */
export interface NotificationAction {
  /** 按钮文本 */
  label: string;
  /** 按钮点击回调 */
  onClick: () => void;
  /** 按钮颜色：'primary' | 'inherit' | 'success' | 'error' | 'warning' | 'info' */
  color?: 'primary' | 'inherit' | 'success' | 'error' | 'warning' | 'info';
}

/**
 * 单条通知的结构
 */
export interface Notification {
  /** 唯一 ID（自动生成） */
  id: string;
  /** 通知严重程度 */
  severity: NotificationSeverity;
  /** 标题（可选） */
  title?: string;
  /** 消息正文 */
  message: string;
  /** 详情（可点击展开） */
  details?: string;
  /** 来源模块/组件（用于过滤和分组显示） */
  source?: string;
  /** 自动消失时长（毫秒），0 = 不自动消失 */
  durationMs?: number;
  /** 自定义操作按钮 */
  actions?: NotificationAction[];
  /** 创建时间戳 */
  createdAt: number;
  /** 自定义图标（覆盖默认严重程度图标） */
  icon?: ReactNode;
  /** 紧凑模式：仅一行，无详情 */
  compact?: boolean;
  /** 是否已读/已关闭（用户主动关闭后置 true） */
  dismissed?: boolean;
}

/** 创建通知时的可选项（id/createdAt/dismissed 由 store 填充） */
export type CreateNotificationInput = Omit<
  Notification,
  'id' | 'createdAt' | 'dismissed'
> & {
  /** 可选 ID（去重时使用） */
  id?: string;
};

/** 通知在屏幕上的堆叠位置 */
export type NotificationPosition =
  | 'top-right'
  | 'top-center'
  | 'top-left'
  | 'bottom-right'
  | 'bottom-center'
  | 'bottom-left';
