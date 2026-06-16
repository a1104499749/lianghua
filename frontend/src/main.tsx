/**
 * V3 entry — wires up the foundational infrastructure.
 *
 * 顺序：
 *   1. React Query Provider
 *   2. MUI Theme Provider
 *   3. BrowserRouter (Vite + react-router-dom)
 *
 * 注意：V3 §4.3.1 用的是 Next.js App Router，
 * 但本项目用 Vite + react-router-dom（README/V2 沿用），
 * 所以路由放在 src/app/pages/ 下，layout 在 src/app/AppLayout.tsx。
 */

import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { QueryClientProvider } from '@tanstack/react-query';
import { ThemeProvider } from '@mui/material/styles';
import CssBaseline from '@mui/material/CssBaseline';
import { BrowserRouter } from 'react-router-dom';

import { queryClient } from '@infrastructure/cache/queryClient';
import { theme } from '@shared/theme/theme';
import { AppLayout } from '@app/AppLayout';

const rootEl = document.getElementById('root');
if (rootEl) {
  createRoot(rootEl).render(
    <StrictMode>
      <QueryClientProvider client={queryClient}>
        <ThemeProvider theme={theme}>
          <CssBaseline />
          <BrowserRouter>
            <AppLayout />
          </BrowserRouter>
        </ThemeProvider>
      </QueryClientProvider>
    </StrictMode>,
  );
}
