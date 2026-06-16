/**
 * shared/components/ui 桶出口
 *
 * 所有 shadcn/ui 风格基础组件 + Quant Terminal Pro 变体。
 * 业务组件用：import { Button, Card, ... } from '@shared/components/ui'
 */

export { Badge, type BadgeProps, badgeVariants } from './Badge';
export { Button, type ButtonProps, buttonVariants } from './Button';
export {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from './Card';
export {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogOverlay,
  DialogPortal,
  DialogTitle,
  DialogTrigger,
} from './Dialog';
export { Input, type InputProps } from './Input';
export { Label } from './Label';
export {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectLabel,
  SelectScrollDownButton,
  SelectScrollUpButton,
  SelectSeparator,
  SelectTrigger,
  SelectValue,
} from './Select';
export { Separator } from './Separator';
export { Skeleton } from './Skeleton';
export { Tabs, TabsContent, TabsList, TabsTrigger } from './Tabs';
export {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from './Tooltip';
