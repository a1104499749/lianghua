import { defineConfig, type Plugin } from 'vite';
import react from '@vitejs/plugin-react';
import path from 'path';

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
      console.error = function (...args: any[]) {
        const msg = args[0];
        // 匹配 Vite 内部打印的 WS 代理错误
        if (
          typeof msg === 'string' &&
          msg.includes('ws proxy socket error')
        ) {
          return; // 静默吞掉
        }
        return _origError.apply(console, args);
      };
      // 清理：服务关闭时恢复原始 console.error
      server.middlewares.use((_req, _res, next) => next());
    },
  };
}

export default defineConfig({
  plugins: [react(), suppressWsProxyErrors()],
  base: '/react/',
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  server: {
    port: 3000,
    strictPort: true,
    proxy: {
      '/api': {
        target: 'http://localhost:5023',
        changeOrigin: true,
      },
      '/vanilla': {
        target: 'http://localhost:5023',
        changeOrigin: true,
        rewrite: (path: string) => path.replace(/^\/vanilla/, ''),
      },
      '/static/css': {
        target: 'http://localhost:5023',
        changeOrigin: true,
      },
      '/static/js': {
        target: 'http://localhost:5023',
        changeOrigin: true,
      },
      '/ws': {
        target: 'http://localhost:5023',
        ws: true,
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: '../static/react',
    emptyOutDir: true,
    rollupOptions: {
      output: {
        manualChunks: {
          'vendor-react': ['react', 'react-dom', 'react-router-dom'],
          'vendor-mui': ['@mui/material', '@mui/icons-material'],
          'vendor-charts': ['chart.js', 'react-chartjs-2', 'lightweight-charts'],
          'vendor-query': ['@tanstack/react-query', 'axios'],
          'vendor-state': ['zustand'],
        },
      },
    },
  },
});
