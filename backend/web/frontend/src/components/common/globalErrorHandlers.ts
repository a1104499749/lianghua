/**
 * installGlobalErrorHandlers - 注册全局未捕获错误监听
 *
 * 监听三类未处理错误，统一路由到 NotificationBar：
 * 1. window.onerror
 * 2. unhandledrejection (Promise 异常)
 * 3. vite-plugin-checker 等注入到 console 的错误（可选）
 *
 * 放在 NotificationProvider 内调用即可。
 */

import { notify } from '@/stores/useNotificationStore';

let installed = false;

export function installGlobalErrorHandlers(): void {
  if (installed || typeof window === 'undefined') return;
  installed = true;

  // 同步异常
  window.addEventListener('error', (event) => {
    if (!event.error && !event.message) return;
    notify.error(event.message || '未捕获的错误', {
      source: 'window.error',
      title: '运行时错误',
      details: import.meta.env.DEV
        ? `${event.error?.stack ?? ''}\n@${event.filename ?? ''}:${event.lineno ?? ''}:${event.colno ?? ''}`
        : undefined,
      durationMs: 8000,
    });
  });

  // Promise 异常
  window.addEventListener('unhandledrejection', (event) => {
    const reason = event.reason as { message?: string; stack?: string } | undefined;
    notify.error(reason?.message || '未处理的 Promise 异常', {
      source: 'unhandledrejection',
      title: '异步错误',
      details: import.meta.env.DEV ? reason?.stack : undefined,
      durationMs: 8000,
    });
  });
}
