import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import path from 'path';

export default defineConfig({
  plugins: [react()],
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
        changeOrigin: true, // WebSocket 代理需要修改 Origin，否则握手失败
        // 忽略 ECONNABORTED / ECONNRESET（浏览器偶尔关闭一个 WS 重连时产生）
        configure: (proxy) => {
          proxy.on('error', (err: Error & { code?: string }) => {
            if (err.code === 'ECONNABORTED' || err.code === 'ECONNRESET') return;
            console.error('[vite] ws proxy error:', err);
          });
          // 处理 WebSocket 代理错误
          proxy.on('proxyReqWs', (proxyReq, req, socket) => {
            socket.on('error', (err: Error & { code?: string }) => {
              if (err.code === 'ECONNABORTED' || err.code === 'ECONNRESET') return;
              console.error('[vite] ws socket error:', err);
            });
          });
        },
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
