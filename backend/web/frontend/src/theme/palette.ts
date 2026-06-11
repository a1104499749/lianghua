/**
 * Lianghua dark theme palette configuration.
 * Uses COLORS constants from config/constants for consistency.
 */

import { COLORS } from '@/config/constants';
import type { PaletteOptions } from '@mui/material/styles';

/**
 * MUI-compatible palette options using COLORS constants.
 * Note: Chinese stock markets use red for up, green for down.
 */
export const palette: PaletteOptions = {
  mode: 'dark',
  primary: {
    main: COLORS.accentPrimary,
    light: '#60a5fa',
    dark: '#2563eb',
  },
  secondary: {
    main: COLORS.accentSecondary,
  },
  background: {
    default: COLORS.bgPrimary,
    paper: COLORS.bgSecondary,
  },
  text: {
    primary: COLORS.textPrimary,
    secondary: COLORS.textSecondary,
    disabled: COLORS.textMuted,
  },
  divider: COLORS.borderColor,
  success: {
    main: COLORS.colorDown, // Green for down (Chinese convention: 涨红跌绿)
  },
  error: {
    main: COLORS.colorUp, // Red for up (Chinese convention)
  },
  warning: {
    main: '#d29922',
  },
  info: {
    main: '#58a6ff',
  },
};

/**
 * Raw color values for non-MUI usage (inline styles, custom components).
 * Mirrors COLORS constants for convenience.
 */
export const rawColors = {
  bgPrimary: COLORS.bgPrimary,
  bgSecondary: COLORS.bgSecondary,
  bgCard: COLORS.bgCard,
  accentPrimary: COLORS.accentPrimary,
  accentSecondary: COLORS.accentSecondary,
  textPrimary: COLORS.textPrimary,
  textSecondary: COLORS.textSecondary,
  textMuted: COLORS.textMuted,
  borderColor: COLORS.borderColor,
  colorUp: COLORS.colorUp,
  colorDown: COLORS.colorDown,
  colorWarning: '#d29922',
  colorInfo: '#58a6ff',
  accentPurple: '#a78bfa',
  bgTertiary: '#1a1f2e',
  bgHover: '#292e36',
  borderHover: 'rgba(59, 130, 246, 0.4)',
  marketSh: COLORS.marketSH,
  marketSz: COLORS.marketSZ,
  marketHk: COLORS.marketHK,
  marketUs: COLORS.marketUS,
  chartGrid: 'rgba(59, 130, 246, 0.1)',
  chartCrosshair: 'rgba(59, 130, 246, 0.4)',
} as const;

/**
 * Returns the color for a given market identifier.
 */
export const getMarketColor = (market: string): string => {
  const marketColors: Record<string, string> = {
    SH: rawColors.marketSh,
    SZ: rawColors.marketSz,
    HK: rawColors.marketHk,
    US: rawColors.marketUs,
  };
  return marketColors[market] || rawColors.textMuted;
};

/**
 * Returns the background color for a given market badge.
 */
export const getMarketBgColor = (market: string): string => {
  const marketBgs: Record<string, string> = {
    SH: 'rgba(239, 83, 80, 0.15)',
    SZ: 'rgba(38, 166, 154, 0.15)',
    HK: 'rgba(66, 165, 245, 0.15)',
    US: 'rgba(171, 71, 188, 0.15)',
  };
  return marketBgs[market] || 'rgba(110, 118, 129, 0.15)';
};
