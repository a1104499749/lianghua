/**
 * ErrorBoundary - React 错误边界，捕获子树渲染错误
 *
 * v1.1 改进：
 * - 默认不白屏，而是通过全局 NotificationBar 弹出可关闭的错误提示；
 * - 保留 fallback 插槽，调用方可指定自定义回退 UI；
 * - 提供 "重试" 操作按钮，点了就清空错误状态重渲子树；
 * - 错误本身进入 console.error 便于调试，但不打断用户体验。
 */

import { Component, type ErrorInfo, type ReactNode } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Button from '@mui/material/Button';
import { COLORS } from '@/config/constants';
import { notify } from '@/stores/useNotificationStore';

interface ErrorBoundaryProps {
  children: ReactNode;
  /** 可选：自定义回退 UI。可以是 ReactNode（向后兼容），或 (err, reset) => ReactNode */
  fallback?: ReactNode | ((err: Error, reset: () => void) => ReactNode);
  /** 可选：本边界的语义名（用于错误定位） */
  name?: string;
  /** 可选：是否在捕获后清空 children（强制卸载）。默认 false */
  isolateOnError?: boolean;
}

interface ErrorBoundaryState {
  hasError: boolean;
  error: Error | null;
  errorInfo: ErrorInfo | null;
}

export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = { hasError: false, error: null, errorInfo: null };

  static getDerivedStateFromError(error: Error): Partial<ErrorBoundaryState> {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo): void {
    console.error(`[ErrorBoundary:${this.props.name ?? 'root'}]`, error, errorInfo);
    this.setState({ errorInfo });

    // 推送全局通知（非阻塞）
    notify.error(error.message || '组件渲染出错', {
      source: this.props.name ?? 'error-boundary',
      title: this.props.name ? `${this.props.name} 出错` : '应用出错了',
      details: import.meta.env.DEV
        ? `${error.stack ?? ''}\n\n组件栈：\n${errorInfo.componentStack ?? ''}`
        : undefined,
      durationMs: 0, // 持久通知，让用户决定何时关闭
      actions: [
        {
          label: '重试',
          onClick: () => this.handleReset(),
        },
        {
          label: '刷新页面',
          color: 'inherit',
          onClick: () => window.location.reload(),
        },
      ],
    });
  }

  handleReset = (): void => {
    this.setState({ hasError: false, error: null, errorInfo: null });
  };

  render(): ReactNode {
    if (this.state.hasError) {
      if (this.props.fallback && this.state.error) {
        const fb = this.props.fallback;
        return typeof fb === 'function'
          ? fb(this.state.error, this.handleReset)
          : fb;
      }

      // 无自定义 fallback 时：渲染一个不可见的占位，让上层 NotificationBar 接管
      // 配合 isolateOnError=true 时显示一个"区域已隔离"的轻量占位
      if (this.props.isolateOnError) {
        return (
          <Box
            sx={{
              p: 2,
              m: 1,
              border: `1px dashed ${COLORS.borderColor}`,
              borderRadius: 1,
              bgcolor: COLORS.bgSecondary,
            }}
          >
            <Typography variant="body2" sx={{ mb: 1, color: COLORS.textSecondary }}>
              {this.props.name ?? '此区域'} 出现异常，已被隔离
            </Typography>
            <Button size="small" variant="outlined" onClick={this.handleReset}>
              重试
            </Button>
          </Box>
        );
      }

      // 默认占位（不白屏）
      return (
        <Box
          sx={{
            position: 'fixed',
            inset: 0,
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            justifyContent: 'center',
            bgcolor: COLORS.bgPrimary,
            color: COLORS.textPrimary,
            p: 4,
            zIndex: 9000,
          }}
        >
          <Typography sx={{ fontSize: 48, mb: 2 }}>⚠️</Typography>
          <Typography variant="h5" sx={{ mb: 1 }}>
            {this.props.name ? `${this.props.name} 出现错误` : '应用出错了'}
          </Typography>
          <Typography
            variant="body2"
            sx={{ color: COLORS.textSecondary, mb: 3, textAlign: 'center', maxWidth: 600 }}
          >
            {this.state.error?.message || '发生了未知错误'}
          </Typography>
          <Button variant="contained" onClick={this.handleReset}>
            重试
          </Button>
        </Box>
      );
    }

    return this.props.children;
  }
}

export default ErrorBoundary;
