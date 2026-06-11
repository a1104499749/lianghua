/**
 * LoadingSpinner - Full-screen or inline loading indicator.
 */

import Box from '@mui/material/Box';
import CircularProgress from '@mui/material/CircularProgress';
import Typography from '@mui/material/Typography';
import Backdrop from '@mui/material/Backdrop';
import { COLORS } from '@/config/constants';

interface LoadingSpinnerProps {
  /** If true, renders as full-screen overlay */
  overlay?: boolean;
  /** Loading message */
  message?: string;
  /** Spinner size */
  size?: number;
}

export default function LoadingSpinner({
  overlay = false,
  message = '加载中...',
  size = 40,
}: LoadingSpinnerProps) {
  if (overlay) {
    return (
      <Backdrop
        open
        sx={{
          zIndex: (theme) => theme.zIndex.modal + 1,
          bgcolor: 'rgba(0, 0, 0, 0.6)',
          display: 'flex',
          flexDirection: 'column',
          gap: 2,
        }}
      >
        <CircularProgress size={size} sx={{ color: 'primary.main' }} />
        {message && (
          <Typography variant="body2" sx={{ color: 'text.secondary' }}>
            {message}
          </Typography>
        )}
      </Backdrop>
    );
  }

  return (
    <Box
      sx={{
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        py: 4,
        gap: 2,
      }}
    >
      <CircularProgress size={size} sx={{ color: 'primary.main' }} />
      {message && (
        <Typography variant="body2" sx={{ color: 'text.secondary' }}>
          {message}
        </Typography>
      )}
    </Box>
  );
}
