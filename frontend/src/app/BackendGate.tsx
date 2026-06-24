/**
 * BackendGate — 后端就绪门控
 *
 * 启动时轮询 /api/v1/meta/health，就绪后渲染子组件。
 * 等待中显示加载动画，超时显示重试按钮。
 * 避免 localStorage 缓存为空时所有 API 同时失败。
 */

import { useEffect, useState } from 'react';

const HEALTH_URL = '/api/v1/meta/health';
const MAX_ATTEMPTS = 30;
const INTERVAL_MS = 1000;

type GateState = 'checking' | 'ready' | 'timeout';

async function checkBackend(): Promise<boolean> {
  try {
    const resp = await fetch(HEALTH_URL, { signal: AbortSignal.timeout(2000) });
    return resp.ok;
  } catch {
    return false;
  }
}

export function BackendGate({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<GateState>('checking');

  useEffect(() => {
    let attempts = 0;
    let timer: ReturnType<typeof setTimeout> | undefined;

    const poll = async () => {
      attempts++;
      if (await checkBackend()) {
        setState('ready');
        return;
      }
      if (attempts >= MAX_ATTEMPTS) {
        setState('timeout');
        return;
      }
      timer = setTimeout(poll, INTERVAL_MS);
    };

    poll();
    return () => {
      if (timer) clearTimeout(timer);
    };
  }, []);

  if (state === 'ready') return <>{children}</>;

  if (state === 'timeout') {
    return (
      <div className="flex h-screen items-center justify-center bg-deep-space text-text-secondary">
        <div className="text-center">
          <p className="mb-4 text-sm">后端服务未就绪</p>
          <button
            type="button"
            onClick={() => location.reload()}
            className="rounded border border-quantum-blue/40 bg-quantum-blue/10 px-4 py-2 text-xs text-quantum-blue hover:bg-quantum-blue/20"
          >
            重新连接
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="flex h-screen items-center justify-center bg-deep-space">
      <div className="flex flex-col items-center gap-3">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-quantum-blue/30 border-t-quantum-blue" />
        <p className="text-xs text-text-secondary">后端启动中…</p>
      </div>
    </div>
  );
}
