/**
 * ErrorBoundary — 全局错误边界
 *
 * 依据 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §4
 * 捕获子组件树渲染异常，展示降级 UI（避免白屏）。
 */

import { Button } from '@shared/components/ui';
import { Component, type ErrorInfo, type ReactNode } from 'react';

interface Props {
  children: ReactNode;
  fallback?: ReactNode;
}

interface State {
  hasError: boolean;
  error: Error | null;
}

export class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo): void {
    console.error('[ErrorBoundary] unhandled error:', error, errorInfo);
  }

  handleReset = (): void => {
    this.setState({ hasError: false, error: null });
  };

  render(): ReactNode {
    if (!this.state.hasError) {
      return this.props.children;
    }

    if (this.props.fallback) {
      return this.props.fallback;
    }

    return (
      <div className="flex h-screen w-screen items-center justify-center bg-background p-8">
        <div className="max-w-md space-y-4 text-center">
          <h1 className="text-2xl font-bold text-foreground">页面出错了</h1>
          <p className="text-sm text-muted-foreground">
            {this.state.error?.message ?? '未知错误'}
          </p>
          <div className="flex justify-center gap-2">
            <Button onClick={this.handleReset} variant="default">
              重试
            </Button>
            <Button
              onClick={() => window.location.reload()}
              variant="outline"
            >
              刷新页面
            </Button>
          </div>
        </div>
      </div>
    );
  }
}
