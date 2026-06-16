/**
 * Button — shadcn/ui 风格按钮 + Quant Terminal Pro 变体
 *
 * 变体：
 *   default    主按钮（Quantum 蓝渐变 + 蓝色光晕悬停）
 *   secondary  次按钮（玻璃态）
 *   outline    描边按钮
 *   ghost      无背景（hover 时浅色）
 *   destructive 危险操作（Loss Red）
 *   quantum    量子渐变（紫蓝渐变，强光晕）
 *   link       文字链接
 */

import { Slot } from '@radix-ui/react-slot';
import { cn } from '@shared/utils/cn';
import { cva, type VariantProps } from 'class-variance-authority';
import * as React from 'react';

const buttonVariants = cva(
  'inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-md text-sm font-medium ring-offset-background transition-all duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50 [&_svg]:pointer-events-none [&_svg]:size-4 [&_svg]:shrink-0',
  {
    variants: {
      variant: {
        default: 'bg-primary text-primary-foreground hover:bg-primary/90 hover:shadow-glow-blue hover:-translate-y-0.5',
        secondary: 'bg-secondary text-secondary-foreground hover:bg-secondary/80 border border-border',
        outline:
          'border border-input bg-transparent hover:bg-accent/20 hover:text-accent-foreground hover:border-quantum-blue',
        ghost: 'hover:bg-accent/20 hover:text-accent-foreground',
        destructive: 'bg-destructive text-destructive-foreground hover:bg-destructive/90 hover:shadow-glow-red',
        quantum: 'bg-gradient-quantum text-white font-semibold hover:shadow-glow-purple hover:-translate-y-0.5',
        link: 'text-quantum-blue underline-offset-4 hover:underline',
      },
      size: {
        default: 'h-10 px-4 py-2',
        sm: 'h-9 rounded-md px-3 text-xs',
        lg: 'h-11 rounded-md px-8',
        icon: 'h-10 w-10',
      },
    },
    defaultVariants: {
      variant: 'default',
      size: 'default',
    },
  },
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {
  asChild?: boolean;
}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, asChild = false, ...props }, ref) => {
    const Comp = asChild ? Slot : 'button';
    return <Comp className={cn(buttonVariants({ variant, size, className }))} ref={ref} {...props} />;
  },
);
Button.displayName = 'Button';

export { Button, buttonVariants };
