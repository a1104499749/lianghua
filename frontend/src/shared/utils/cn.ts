/**
 * src/shared/utils/cn.ts — shadcn 风格的 className 合并工具
 *
 * 组合 clsx（条件 className） + tailwind-merge（去重 Tailwind 类）
 * 用法：cn("p-2 hover:bg-blue-500", isActive && "bg-blue-500", className)
 */
import { type ClassValue, clsx } from 'clsx';
import { twMerge } from 'tailwind-merge';

export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}
