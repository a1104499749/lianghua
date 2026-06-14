/**
 * LazyBoundary - 动态导入 (React.lazy) 错误边界
 *
 * 解决问题：
 * Vite 开发模式下，模块懒加载失败（HMR 失效、服务端 500、模块语法错误等）会
 * 抛出 "Failed to fetch dynamically imported module"，从而白屏整个应用。
 *
 * 用法：
 *   const BacktestPanel = withLazyBoundary(
 *     () => import('@/features/backtest/components/BacktestPanel')
 *   );
 *
 * 失败时显示局部占位 + 重试按钮，不影响其它面板的渲染。
 */

import { Component, Suspense, lazy, type ComponentType, type ErrorInfo, type ReactNode } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Button from '@mui/material/Button';
import Alert from '@mui/material/Alert';
import { COLORS } from '@/config/constants';
import { notify } from '@/stores/useNotificationStore';

interface BoundaryState {
  hasError: boolean;
  error: Error | null;
  /** 用于触发重试：每次 +1 让 lazy 重新加载 */
  retryKey: number;
}

class InnerBoundary extends Component<
  { children: ReactNode; name: string; onRetry: () => void },
  BoundaryState
> {
  state: BoundaryState = { hasError: false, error: null, retryKey: 0 };

  static getDerivedStateFromError(error: Error): Partial<BoundaryState> {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, _info: ErrorInfo): void {
    console.error(`[LazyBoundary:${this.props.name}] import failed`, error);
    notify.error(
      `模块加载失败：${this.props.name}`,
      {
        source: 'lazy-boundary',
        title: '动态导入失败',
        details: import.meta.env.DEV ? `${error.message}\n\n${error.stack ?? ''}` : error.message,
        durationMs: 0,
        actions: [
          {
            label: '重试',
            onClick: this.props.onRetry,
          },
        ],
      },
    );
  }

  handleRetry = (): void => {
    this.setState((s) => ({ hasError: false, error: null, retryKey: s.retryKey + 1 }));
    this.props.onRetry();
  };

  render(): ReactNode {
    if (this.state.hasError) {
      return (
        <Box
          sx={{
            m: 2,
            p: 2,
            border: `1px dashed ${COLORS.borderColor}`,
            borderRadius: 1,
            bgcolor: COLORS.bgSecondary,
          }}
        >
          <Alert severity="warning" variant="outlined" sx={{ mb: 1.5 }}>
            <Typography variant="body2" sx={{ fontWeight: 600 }}>
              {this.props.name} 加载失败
            </Typography>
            <Typography variant="caption" sx={{ color: COLORS.textSecondary, display: 'block', mt: 0.5 }}>
              {this.state.error?.message || '未知错误'}
            </Typography>
          </Alert>
          <Button size="small" variant="contained" onClick={this.handleRetry}>
            重新加载
          </Button>
        </Box>
      );
    }
    return this.props.children;
  }
}

function FallbackLoader() {
  return (
    <Box
      sx={{
        m: 2,
        p: 3,
        textAlign: 'center',
        color: COLORS.textSecondary,
        fontSize: 13,
      }}
    >
      加载中…
    </Box>
  );
}

/**
 * 包裹 React.lazy 的高阶函数：自动加 ErrorBoundary + Suspense。
 */
export function withLazyBoundary<T extends ComponentType<unknown>>(
  loader: () => Promise<{ default: T }>,
  displayName = 'Module',
): T {
  const LazyComponent = lazy(loader);
  const Wrapped: ComponentType<any> = (props) => {
    // 用 key 强制 remount 即可重试
    const [retryKey, setRetryKey] = useRetryKey();
    // 把 LazyComponent 强制转换为 any-Component，规避泛型推断带来的 prop 约束问题
    const Comp = LazyComponent as unknown as ComponentType<any>;
    return (
      <InnerBoundary name={displayName} onRetry={() => setRetryKey((k) => k + 1)}>
        <Suspense key={retryKey} fallback={<FallbackLoader />}>
          <Comp {...props} />
        </Suspense>
      </InnerBoundary>
    );
  };
  Wrapped.displayName = `withLazyBoundary(${displayName})`;
  return Wrapped as unknown as T;
}

// 轻量本地 hook，避免引入 useState 模板
import { useState } from 'react';
function useRetryKey() {
  return useState(0);
}
