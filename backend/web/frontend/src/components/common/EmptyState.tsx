/**
 * EmptyState - Placeholder component for empty data states.
 * Displays an icon, title, and optional description/action button.
 */

import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Button from '@mui/material/Button';
import { COLORS } from '@/config/constants';

interface EmptyStateProps {
  /** Emoji or icon character */
  icon?: string;
  /** Primary message */
  title: string;
  /** Secondary description */
  description?: string;
  /** Optional action button text */
  actionText?: string;
  /** Optional action button callback */
  onAction?: () => void;
}

export default function EmptyState({
  icon = '📭',
  title,
  description,
  actionText,
  onAction,
}: EmptyStateProps) {
  return (
    <Box
      sx={{
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        py: 6,
        px: 2,
        textAlign: 'center',
      }}
    >
      <Typography sx={{ fontSize: 48, mb: 2 }}>
        {icon}
      </Typography>
      <Typography
        variant="body1"
        sx={{ color: COLORS.textSecondary, fontWeight: 500, mb: 0.5 }}
      >
        {title}
      </Typography>
      {description && (
        <Typography
          variant="body2"
          sx={{ color: COLORS.textMuted, fontSize: 13, maxWidth: 280 }}
        >
          {description}
        </Typography>
      )}
      {actionText && onAction && (
        <Button
          variant="outlined"
          size="small"
          onClick={onAction}
          sx={{ mt: 2 }}
        >
          {actionText}
        </Button>
      )}
    </Box>
  );
}
