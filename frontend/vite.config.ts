import { defineConfig, type Plugin } from 'vite';
import react from '@vitejs/plugin-react';
import path from 'node:path';

/**
 * 静默 WS 代理瞬态错误（ECONNABORTED/ECONNRESET）。
 * Vite 内部会在 proxyReqWs 中注册 socket.on('error') 打印日志，
 * configure 回调无法覆盖它，只能通过插件在服务创建后拦截。
 */
function suppressWsProxyErrors(): Plugin {
  return {
    name: 'suppress-ws-errors',
    configureServer(server) {
      const _origError = console.error;
      console.error = function (...args: unknown[]) {
        const msg = args[0];
        if (typeof msg === 'string' && msg.includes('ws proxy socket error')) {
          return;
        }
        return _origError.apply(console, args);
      };
    },
  };
}

export default defineConfig({
  plugins: [react(), suppressWsProxyErrors()],
  // FastAPI serves React SPA at /react/ (per backend/web/main.py StaticFiles mount)
  base: '/react/',
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
      '@app': path.resolve(__dirname, './src/app'),
      '@domains': path.resolve(__dirname, './src/domains'),
      '@shared': path.resolve(__dirname, './src/shared'),
      '@infrastructure': path.resolve(__dirname, './src/infrastructure'),
    },
  },
  server: {
    port: 3000,
    strictPort: true,
    proxy: {
      '/api': {
        target: `http://127.0.0.1:${process.env.VITE_BACKEND_PORT || 5023}`,
        changeOrigin: true,
      },
      '/ws': {
        target: `ws://127.0.0.1:${process.env.VITE_BACKEND_PORT || 5023}`,
        ws: true,
        changeOrigin: true,
      },
    },
  },
  build: {
    // Vite build → FastAPI serves from backend/presentation/static/react/
    outDir: '../backend/presentation/static/react',
    emptyOutDir: true,
    sourcemap: true,
    rollupOptions: {
      output: {
        manualChunks: {
          'vendor-react': ['react', 'react-dom', 'react-router-dom'],
          'vendor-charts': ['chart.js', 'react-chartjs-2', 'lightweight-charts'],
          'vendor-query': ['@tanstack/react-query', 'axios'],
          'vendor-state': ['zustand'],
        },
      },
    },
  },
});
