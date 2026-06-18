/**
 * Textarea — shadcn/ui 多行输入 + Quant Terminal Pro 焦点光晕
 */

import { cn } from '@shared/utils/cn';
import * as React from 'react';

export type TextareaProps = React.TextareaHTMLAttributes<HTMLTextAreaElement>;

const Textarea = React.forwardRef<HTMLTextAreaElement, TextareaProps>(({ className, ...props }, ref) => (
  <textarea
    ref={ref}
    className={cn(
      'flex min-h-[60px] w-full rounded-md border border-input bg-background/50 px-3 py-2 text-sm ring-offset-background',
      'placeholder:text-muted-foreground',
      'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1',
      'focus-visible:border-quantum-blue focus-visible:shadow-[0_0_10px_rgba(0,102,255,0.3)]',
      'disabled:cursor-not-allowed disabled:opacity-50',
      'transition-all duration-150',
      className,
    )}
    {...props}
  />
));
Textarea.displayName = 'Textarea';

export { Textarea };
