/**
 * Typography configuration for the Lianghua dark theme.
 */

import type { ThemeOptions } from '@mui/material/styles';

export const typography: ThemeOptions['typography'] = {
  fontFamily: [
    'Inter',
    '-apple-system',
    'BlinkMacSystemFont',
    '"Segoe UI"',
    'Roboto',
    '"Helvetica Neue"',
    'Arial',
    'sans-serif',
  ].join(','),
  fontSize: 14,
  h1: {
    fontSize: '2rem',
    fontWeight: 700,
  },
  h2: {
    fontSize: '1.5rem',
    fontWeight: 600,
  },
  h3: {
    fontSize: '1.125rem',
    fontWeight: 600,
  },
  h4: {
    fontSize: '1rem',
    fontWeight: 600,
  },
  h5: {
    fontSize: '0.875rem',
    fontWeight: 600,
  },
  h6: {
    fontSize: '0.8125rem',
    fontWeight: 600,
  },
  body1: {
    fontSize: '0.875rem',
    lineHeight: 1.5,
  },
  body2: {
    fontSize: '0.8125rem',
    lineHeight: 1.5,
  },
  caption: {
    fontSize: '0.75rem',
  },
  overline: {
    fontSize: '0.6875rem',
    fontWeight: 600,
    textTransform: 'uppercase' as const,
    letterSpacing: '0.5px',
  },
};
