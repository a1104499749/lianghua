/**
 * MUI 调色板（深色主题）
 */

import type { PaletteOptions } from '@mui/material/styles';
import { COLORS } from '@shared/config/constants';

export const rawColors = {
  bgPrimary: COLORS.bgPrimary,
  bgSecondary: COLORS.bgSecondary,
  bgCard: COLORS.bgCard,
  borderColor: COLORS.borderColor,
};

export const palette: PaletteOptions = {
  mode: 'dark',
  primary: {
    main: COLORS.accentPrimary,
  },
  secondary: {
    main: COLORS.accentSecondary,
  },
  background: {
    default: COLORS.bgDefault,
    paper: COLORS.bgPaper,
  },
  text: {
    primary: COLORS.textPrimary,
    secondary: COLORS.textSecondary,
    disabled: COLORS.textMuted,
  },
  divider: COLORS.borderColor,
  success: { main: COLORS.colorDown },
  error: { main: COLORS.colorUp },
  warning: { main: '#f59e0b' },
  info: { main: COLORS.accentPrimary },
};
