/**
 * particleWorker.ts — Quantum Background 粒子计算 Web Worker
 *
 * 依据 docs/ui/07_渲染架构设计_Quant_Terminal_Pro.md §6.2
 * - 主线程负责渲染（Canvas 2D draw）
 * - Worker 负责粒子位置计算（避免阻塞主线程）
 * - 通过 Comlink 暴露简单 update() API
 *
 * Vite 编译：new Worker(new URL('./particleWorker.ts', import.meta.url), { type: 'module' })
 */
import * as Comlink from 'comlink';

export interface Particle {
  x: number;
  y: number;
  vx: number;
  vy: number;
  size: number;
  opacity: number;
}

export interface ParticleState {
  particles: Particle[];
  width: number;
  height: number;
}

let particles: Particle[] = [];
let width = 1920;
let height = 1080;

function init(count: number) {
  particles = Array.from({ length: count }, () => ({
    x: Math.random() * width,
    y: Math.random() * height,
    vx: (Math.random() - 0.5) * 0.5,
    vy: (Math.random() - 0.5) * 0.5,
    size: Math.random() * 2 + 0.5,
    opacity: Math.random() * 0.5 + 0.1,
  }));
}

const api = {
  /** 初始化（Canvas 尺寸 + 粒子数） */
  init(opts: { width: number; height: number; count: number }) {
    width = opts.width;
    height = opts.height;
    init(opts.count);
  },

  /** 调整 Canvas 尺寸 */
  resize(opts: { width: number; height: number }) {
    width = opts.width;
    height = opts.height;
  },

  /** 单帧更新粒子位置（边界反弹） */
  update(): ParticleState {
    for (const p of particles) {
      p.x += p.vx;
      p.y += p.vy;
      if (p.x < 0 || p.x > width) p.vx *= -1;
      if (p.y < 0 || p.y > height) p.vy *= -1;
    }
    return { particles, width, height };
  },

  /** 获取当前状态（用于调试） */
  getState(): ParticleState {
    return { particles, width, height };
  },
};

export type ParticleApi = typeof api;

Comlink.expose(api);
