/**
 * ErrorBoundary - React error boundary to prevent component crashes.
 * Catches JavaScript errors in child component tree and displays fallback UI.
 */

import { Component, type ErrorInfo, type ReactNode } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Button from '@mui/material/Button';
import { COLORS } from '@/config/constants';

interface ErrorBoundaryProps {
  children: ReactNode;
  /** Optional fallback UI to render instead of default error screen */
  fallback?: ReactNode;
}

interface ErrorBoundaryState {
  hasError: boolean;
  error: Error | null;
  errorInfo: ErrorInfo | null;
}

export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  constructor(props: ErrorBoundaryProps) {
    super(props);
    this.state = { hasError: false, error: null, errorInfo: null };
  }

  static getDerivedStateFromError(error: Error): Partial<ErrorBoundaryState> {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo): void {
    console.error('[ErrorBoundary] Caught error:', error, errorInfo);
    this.setState({ errorInfo });
  }

  handleReset = (): void => {
    this.setState({ hasError: false, error: null, errorInfo: null });
  };

  render(): ReactNode {
    if (this.state.hasError) {
      if (this.props.fallback) {
        return this.props.fallback;
      }

      return (
        <Box
          sx={{
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            justifyContent: 'center',
            minHeight: '100vh',
            bgcolor: COLORS.bgPrimary,
            color: COLORS.textPrimary,
            p: 4,
          }}
        >
          <Typography sx={{ fontSize: 48, mb: 2 }}>
            {'⚠️'}
          </Typography>
          <Typography variant="h4" sx={{ mb: 1 }}>
            应用出错了
          </Typography>
          <Typography
            variant="body1"
            sx={{ color: COLORS.textSecondary, mb: 3, textAlign: 'center', maxWidth: 600 }}
          >
            {this.state.error?.message || '发生了未知错误'}
          </Typography>
          <Button variant="contained" onClick={this.handleReset}>
            重试
          </Button>
          {process.env.NODE_ENV === 'development' && this.state.errorInfo && (
            <Box
              component="pre"
              sx={{
                mt: 4,
                p: 2,
                bgcolor: COLORS.bgCard,
                borderRadius: 1,
                overflow: 'auto',
                maxHeight: 300,
                fontSize: 12,
                fontFamily: 'monospace',
                color: COLORS.textMuted,
                maxWidth: '100%',
              }}
            >
              {this.state.errorInfo.componentStack}
            </Box>
          )}
        </Box>
      );
    }

    return this.props.children;
  }
}

export default ErrorBoundary;
