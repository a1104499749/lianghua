/**
 * QuantumBackground — Quant Terminal Pro 核心差异化组件
 *
 * 依据 docs/ui/06_UI设计方案_Quant_Terminal_Pro.md §6.1
 *   - 200-300 粒子缓慢漂移
 *   - 动态粒子数（根据设备 GPU 性能）
 *   - 页面不可见时暂停
 *   - Web Worker 处理粒子计算（不阻塞主线程）
 *
 * 性能：
 *   - Canvas 2D draw 在主线程（必须，Worker 无 DOM）
 *   - 粒子 update 在 Worker
 *   - requestAnimationFrame 节流
 */

import { cn } from '@shared/utils/cn';
import * as Comlink from 'comlink';
import { useEffect, useRef, useState } from 'react';
import { useTheme } from './ThemeProvider';
import type { ParticleApi } from './particleWorker';

interface QuantumBackgroundProps {
  /** 是否启用（默认 true） */
  enabled?: boolean;
  /** 强制粒子数（覆盖自动检测） */
  particleCount?: number;
  /** 透明度 0-1 */
  opacity?: number;
  className?: string;
}

/** 简易设备性能检测（高端 300 / 中端 200 / 低端 100） */
function detectPerformance(): number {
  if (typeof window === 'undefined') return 200;
  try {
    const canvas = document.createElement('canvas');
    const gl = canvas.getContext('webgl');
    if (!gl) return 100;
    const ext = gl.getExtension('WEBGL_debug_renderer_info');
    if (!ext) return 200;
    const renderer = String(gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) || '');
    if (/Intel|Integrated/i.test(renderer)) return 150;
    if (/NVIDIA|AMD|RTX|GTX|Radeon/i.test(renderer)) return 300;
    return 200;
  } catch {
    return 100;
  }
}

export function QuantumBackground({ enabled = true, particleCount, opacity = 0.3, className }: QuantumBackgroundProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const workerRef = useRef<Worker | null>(null);
  const apiRef = useRef<Comlink.Remote<ParticleApi> | null>(null);
  const rafRef = useRef<number>(0);
  const [count] = useState(() => particleCount ?? detectPerformance());
  const { theme } = useTheme();

  // 粒子颜色 ref：主题切换时只更新 ref，不重新创建 Worker（避免页面闪烁）
  // V3 蓝：#1D7AFC（Quantum Blue）；V5 琥珀：#D4A017
  const particleColorRef = useRef<(opacity: number) => string>(
    () => `rgba(212, 160, 23, 0.3)`,
  );
  useEffect(() => {
    if (theme === 'v3-dark') {
      // V3 蓝调深色主题：使用 Quantum Blue #1D7AFC
      particleColorRef.current = (o: number) => `rgba(29, 122, 252, ${o})`;
    } else {
      // V5 金黑主题（含 light 浅色变体）：使用琥珀 #D4A017
      particleColorRef.current = (o: number) => `rgba(212, 160, 23, ${o})`;
    }
  }, [theme]);

  useEffect(() => {
    if (!enabled) return;
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    // 启动 Worker（Vite 自动处理打包）
    const worker = new Worker(new URL('./particleWorker.ts', import.meta.url), { type: 'module' });
    const api = Comlink.wrap<ParticleApi>(worker);
    workerRef.current = worker;
    apiRef.current = api;

    const resize = () => {
      const dpr = window.devicePixelRatio || 1;
      canvas.width = window.innerWidth * dpr;
      canvas.height = window.innerHeight * dpr;
      canvas.style.width = `${window.innerWidth}px`;
      canvas.style.height = `${window.innerHeight}px`;
      ctx.resetTransform(); // 显式重置变换矩阵，防止隐式累积
      ctx.scale(dpr, dpr);
      void api.resize({ width: window.innerWidth, height: window.innerHeight });
    };

    void api.init({ width: window.innerWidth, height: window.innerHeight, count });
    resize();
    window.addEventListener('resize', resize);

    const render = async () => {
      const state = await api.update();
      ctx.clearRect(0, 0, window.innerWidth, window.innerHeight);
      // 读取 ref 中的最新颜色，主题切换时立即生效
      const colorFn = particleColorRef.current;
      for (const p of state.particles) {
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.size, 0, Math.PI * 2);
        ctx.fillStyle = colorFn(p.opacity);
        ctx.fill();
      }
      rafRef.current = requestAnimationFrame(() => void render());
    };
    rafRef.current = requestAnimationFrame(() => void render());

    const handleVisibility = () => {
      if (document.hidden) {
        cancelAnimationFrame(rafRef.current);
      } else {
        rafRef.current = requestAnimationFrame(() => void render());
      }
    };
    document.addEventListener('visibilitychange', handleVisibility);

    return () => {
      cancelAnimationFrame(rafRef.current);
      window.removeEventListener('resize', resize);
      document.removeEventListener('visibilitychange', handleVisibility);
      worker.terminate();
      workerRef.current = null;
      apiRef.current = null;
    };
  }, [enabled, count]);

  if (!enabled) return null;

  return (
    <canvas ref={canvasRef} className={cn('pointer-events-none fixed inset-0 z-[-1]', className)} style={{ opacity }} />
  );
}
