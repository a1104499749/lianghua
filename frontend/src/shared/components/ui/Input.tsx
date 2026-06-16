/**
 * Input — shadcn/ui 输入框 + Quant Terminal Pro 焦点光晕
 */

import { cn } from '@shared/utils/cn';
import * as React from 'react';

export type InputProps = React.InputHTMLAttributes<HTMLInputElement>;

const Input = React.forwardRef<HTMLInputElement, InputProps>(({ className, type, ...props }, ref) => (
  <input
    type={type}
    ref={ref}
    className={cn(
      'flex h-10 w-full rounded-md border border-input bg-background/50 px-3 py-2 text-sm ring-offset-background',
      'placeholder:text-muted-foreground',
      'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1',
      'focus-visible:border-quantum-blue focus-visible:shadow-[0_0_10px_rgba(0,102,255,0.3)]',
      'disabled:cursor-not-allowed disabled:opacity-50',
      'file:border-0 file:bg-transparent file:text-sm file:font-medium',
      'transition-all duration-150',
      className,
    )}
    {...props}
  />
));
Input.displayName = 'Input';

export { Input };
