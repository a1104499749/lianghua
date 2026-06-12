/**
 * React错误边界组件
 * 捕获子组件树中的JavaScript错误，渲染降级UI而不是崩溃
 */
import { Component, ErrorInfo, ReactNode } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Button from '@mui/material/Button';
import { COLORS } from '@/config/constants';

interface Props {
  children: ReactNode;
  fallback?: ReactNode;
  onReset?: () => void;
}

interface State {
  hasError: boolean;
  error: Error | null;
}

class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error('ErrorBoundary caught an error:', error, errorInfo);
  }

  handleReset = () => {
    this.setState({ hasError: false, error: null });
    this.props.onReset?.();
  };

  render() {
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
            p: 4,
            minHeight: 200,
            bgcolor: COLORS.bgSecondary,
            borderRadius: 1,
            border: `1px solid ${COLORS.borderColor}`,
          }}
        >
          <Typography variant="h6" sx={{ color: COLORS.colorUp, mb: 2, fontSize: 14 }}>
            组件加载出错
          </Typography>
          <Typography variant="body2" sx={{ color: COLORS.textMuted, mb: 2, fontSize: 12 }}>
            {this.state.error?.message || '发生了未知错误'}
          </Typography>
          <Button
            size="small"
            variant="outlined"
            onClick={this.handleReset}
            sx={{
              borderColor: COLORS.accentPrimary,
              color: COLORS.accentPrimary,
              '&:hover': { borderColor: COLORS.accentPrimary, bgcolor: `${COLORS.accentPrimary}15` },
            }}
          >
            重试
          </Button>
        </Box>
      );
    }

    return this.props.children;
  }
}

export default ErrorBoundary;
