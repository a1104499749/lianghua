/**
 * NotificationProvider - 通知系统 Provider
 *
 * 职责：
 * 1. 在 App 根级挂载 NotificationBar，保证全应用可见；
 * 2. 注册全局未捕获错误监听，统一路由到通知；
 * 3. 集中管理连接/网络异常的统一兜底（可选扩展）。
 */

import { useEffect, type ReactNode } from 'react';
import NotificationBar from './NotificationBar';
import { notify } from '@/stores/useNotificationStore';
import { installGlobalErrorHandlers } from './globalErrorHandlers';

interface NotificationProviderProps {
  children: ReactNode;
}

export function NotificationProvider({ children }: NotificationProviderProps) {
  useEffect(() => {
    installGlobalErrorHandlers();
  }, []);

  return (
    <>
      {children}
      <NotificationBar />
    </>
  );
}

export { notify };
export default NotificationProvider;
