/**
 * ChartCard - Card container for chart content.
 * Provides unified header with title and optional actions.
 */

import React from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import { rawColors } from '../../theme/palette';

interface ChartCardProps {
  title: string;
  action?: React.ReactNode;
  children: React.ReactNode;
  height?: number | string;
  sx?: object;
}

const ChartCard: React.FC<ChartCardProps> = ({
  title,
  action,
  children,
  height = 'auto',
  sx = {},
}) => {
  return (
    <Box
      sx={{
        bgcolor: rawColors.bgSecondary,
        border: `1px solid ${rawColors.borderColor}`,
        borderRadius: 1,
        overflow: 'hidden',
        display: 'flex',
        flexDirection: 'column',
        height,
        ...sx,
      }}
    >
      <Box
        sx={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          px: 2,
          py: 1.5,
          borderBottom: `1px solid ${rawColors.borderColor}`,
          bgcolor: rawColors.bgTertiary,
        }}
      >
        <Typography variant="h6" sx={{ fontSize: 14, fontWeight: 600 }}>
          {title}
        </Typography>
        {action && <Box>{action}</Box>}
      </Box>
      <Box sx={{ flex: 1, p: 2, overflow: 'auto' }}>{children}</Box>
    </Box>
  );
};

export default ChartCard;
