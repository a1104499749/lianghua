/**
 * shared/components/ui 桶出口
 *
 * 所有 shadcn/ui 风格基础组件 + Quant Terminal Pro 变体。
 * 业务组件用：import { Button, Card, ... } from '@shared/components/ui'
 */

export { Alert, AlertDescription, type AlertProps, AlertTitle, alertVariants } from './Alert';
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
export {
  DropdownMenu,
  DropdownMenuCheckboxItem,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuPortal,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuSub,
  DropdownMenuSubContent,
  DropdownMenuSubTrigger,
  DropdownMenuTrigger,
} from './DropdownMenu';
export { Input, type InputProps } from './Input';
export { Label } from './Label';
export {
  Popover,
  PopoverAnchor,
  PopoverContent,
  PopoverTrigger,
} from './Popover';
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
export { CardSkeleton } from './card-skeleton';
export { FadeIn } from './fade-in';
export { ListSkeleton } from './list-skeleton';
export { Skeleton } from './Skeleton';
export { SkeletonWrapper } from './skeleton-wrapper';
export { Tabs, TabsContent, TabsList, TabsTrigger } from './Tabs';
export { Textarea, type TextareaProps } from './Textarea';
export { type ToastConfig, ToastContainer, type ToastVariant, useToast } from './Toast';
export {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from './Tooltip';
