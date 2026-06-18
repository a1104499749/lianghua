/**
 * Toast — 轻量通知系统（基于 Zustand + Radix UI Portal）
 *
 * 用于统一操作反馈：下单成功/回测完成/API 失败/风控预警。
 *
 * 用法：
 *   import { useToast } from '@shared/components/ui';
 *   const { toast } = useToast();
 *   toast({ title: '下单成功', variant: 'success' });
 */

import { cn } from '@shared/utils/cn';
import { CheckCircle2, AlertCircle, AlertTriangle, Info, X } from 'lucide-react';
import * as React from 'react';
import { createPortal } from 'react-dom';
import { create } from 'zustand';

/** Toast 变体 */
export type ToastVariant = 'success' | 'error' | 'warning' | 'info';

/** Toast 配置 */
export interface ToastConfig {
  id?: string;
  title: string;
  description?: string;
  variant?: ToastVariant;
  duration?: number;
}

/** Toast 项 */
interface ToastItem extends Required<Omit<ToastConfig, 'description'>> {
  description?: string;
}

/** Toast Store */
interface ToastStore {
  toasts: ToastItem[];
  add: (config: ToastConfig) => void;
  remove: (id: string) => void;
}

const useToastStore = create<ToastStore>((set) => ({
  toasts: [],
  add: (config) => {
    const id = config.id ?? `toast-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    const item: ToastItem = {
      id,
      title: config.title,
      description: config.description,
      variant: config.variant ?? 'info',
      duration: config.duration ?? 3000,
    };
    set((s) => ({ toasts: [...s.toasts, item] }));
    if (item.duration > 0) {
      setTimeout(() => {
        set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) }));
      }, item.duration);
    }
  },
  remove: (id) => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })),
}));

/** Toast 变体配置 */
const VARIANT_CONFIG: Record<ToastVariant, { icon: React.ElementType; className: string }> = {
  success: { icon: CheckCircle2, className: 'border-up/40 bg-up/10 text-up' },
  error: { icon: AlertCircle, className: 'border-down/40 bg-down/10 text-down' },
  warning: { icon: AlertTriangle, className: 'border-quantum-orange/40 bg-quantum-orange/10 text-quantum-orange' },
  info: { icon: Info, className: 'border-quantum-blue/40 bg-quantum-blue/10 text-quantum-blue' },
};

/** Toast 单项 */
const ToastCard: React.FC<{ toast: ToastItem; onClose: () => void }> = ({ toast, onClose }) => {
  const config = VARIANT_CONFIG[toast.variant];
  const Icon = config.icon;
  return (
    <div
      className={cn(
        'pointer-events-auto flex w-80 items-start gap-2 rounded-md border p-3 shadow-lg backdrop-blur-md',
        'animate-in slide-in-from-right-5 fade-in-0 duration-200',
        config.className,
      )}
    >
      <Icon className="mt-0.5 h-4 w-4 shrink-0" />
      <div className="flex-1 min-w-0">
        <p className="font-display text-xs font-semibold">{toast.title}</p>
        {toast.description && <p className="mt-0.5 text-[10px] opacity-80">{toast.description}</p>}
      </div>
      <button
        type="button"
        onClick={onClose}
        className="shrink-0 rounded p-0.5 opacity-60 transition-opacity hover:opacity-100"
        aria-label="关闭通知"
      >
        <X className="h-3 w-3" />
      </button>
    </div>
  );
};

/** Toast 容器（挂载到 body） */
const ToastContainer: React.FC = () => {
  const toasts = useToastStore((s) => s.toasts);
  const remove = useToastStore((s) => s.remove);

  if (typeof document === 'undefined' || toasts.length === 0) return null;

  return createPortal(
    <div className="fixed bottom-4 right-4 z-[100] flex flex-col gap-2" role="region" aria-label="通知">
      {toasts.map((t) => (
        <ToastCard key={t.id} toast={t} onClose={() => remove(t.id)} />
      ))}
    </div>,
    document.body,
  );
};

/** Toast Hook */
export function useToast() {
  const add = useToastStore((s) => s.add);
  return {
    toast: React.useCallback(
      (config: ToastConfig) => {
        add(config);
      },
      [add],
    ),
  };
}

export { ToastContainer };
