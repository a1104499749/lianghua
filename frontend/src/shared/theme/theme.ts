/**
 * MUI 主题定义（深色）
 */

import { createTheme } from '@mui/material/styles';
import { palette, rawColors } from './palette';
import { typography } from './typography';

export const theme = createTheme({
  palette,
  typography,
  shape: {
    borderRadius: 8,
  },
  components: {
    MuiCssBaseline: {
      styleOverrides: {
        body: {
          backgroundColor: rawColors.bgPrimary,
        },
      },
    },
    MuiCard: {
      styleOverrides: {
        root: {
          backgroundColor: rawColors.bgCard,
          borderRadius: 8,
          border: `1px solid ${rawColors.borderColor}`,
        },
      },
    },
    MuiPaper: {
      styleOverrides: {
        root: {
          backgroundImage: 'none',
        },
      },
    },
    MuiButton: {
      styleOverrides: {
        root: {
          textTransform: 'none',
          fontWeight: 500,
          borderRadius: 6,
        },
      },
    },
    MuiTab: {
      styleOverrides: {
        root: {
          textTransform: 'none',
          minHeight: 40,
        },
      },
    },
    MuiTableCell: {
      styleOverrides: {
        root: {
          borderBottom: `1px solid ${rawColors.borderColor}`,
        },
        head: {
          fontWeight: 600,
          color: rawColors.bgPrimary,
        },
      },
    },
  },
});

export default theme;
