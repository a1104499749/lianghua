/**
 * clickLogger — 全局 button/link 点击日志（v1.0）
 *
 * 目的：
 * 1. 用户调试时可在浏览器 console 看到所有交互行为
 * 2. 与后端 API 日志格式对齐（时间戳 + 标签 + 关键信息 + 错误）
 * 3. 零侵入：仅在 main.tsx 启动时 install 一次，通过事件委托捕获
 *
 * 格式：
 *   [14:23:45.123] [CLICK] btn-submit-factor-calc code=SH.600905 status=ok
 *   [14:23:45.456] [CLICK] kline-period-switcher period=K_DAY status=ok
 *   [14:23:46.789] [CLICK] submit-strategy-run status=err msg="K线数据为空"
 *
 * 启用条件：
 * - import.meta.env.DEV === true
 * - 全局 window.__CLICK_LOG_DISABLED__ !== true（开发时可手动禁用）
 *
 * 注意：
 * - 不监听 mousedown/keydown 等其他事件，仅 click（语义清晰、性能好）
 * - 仅在 button/a/role=button 上触发，避免噪声
 * - 自动提取 data-* 属性作为附加信息（如 data-symbol, data-period）
 * - 自动从最近的 [data-feature] 祖先中提取功能名
 */

import { useEffect } from 'react';

const INSTALLED_KEY = '__lianghua_click_logger_installed__';

function nowTime(): string {
  const d = new Date();
  const pad = (n: number, w = 2) => String(n).padStart(w, '0');
  return `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}.${pad(d.getMilliseconds(), 3)}`;
}

function pickFeatureName(el: HTMLElement): string {
  // 1. 优先 data-feature
  const feature = el.closest<HTMLElement>('[data-feature]');
  if (feature) {
    return feature.getAttribute('data-feature') ?? 'unknown';
  }
  // 2. data-testid
  const testId = el.getAttribute('data-testid');
  if (testId) return testId;
  // 3. id
  if (el.id) return `#${el.id}`;
  // 4. className 取第一个有意义 class
  const cls = (el.className || '').toString().split(/\s+/).filter(Boolean);
  return cls[0] ?? el.tagName.toLowerCase();
}

function pickExtraAttrs(el: HTMLElement): Record<string, string> {
  const out: Record<string, string> = {};
  // 仅提取与业务相关的 data-* 字段
  const interestingKeys = [
    'symbol', 'code', 'period', 'kline-type', 'factor', 'strategy',
    'action', 'variant', 'source', 'tab', 'mode', 'name',
  ];
  for (const k of interestingKeys) {
    const v = el.getAttribute(`data-${k}`);
    if (v) out[k] = v;
  }
  // 提取最近的 [data-domain] 上下文
  const domain = el.closest<HTMLElement>('[data-domain]');
  if (domain) {
    const d = domain.getAttribute('data-domain');
    if (d) out['domain'] = d;
  }
  return out;
}

function formatAttrs(attrs: Record<string, string | number | boolean>): string {
  const parts: string[] = [];
  for (const [k, v] of Object.entries(attrs)) {
    if (v === '' || v === null || v === undefined) continue;
    parts.push(`${k}=${v}`);
  }
  return parts.join(' ');
}

function shouldCapture(el: HTMLElement): boolean {
  if (!el) return false;
  const tag = el.tagName;
  if (tag === 'BUTTON') return true;
  if (tag === 'A' && (el as HTMLAnchorElement).href) return true;
  const role = el.getAttribute('role');
  if (role === 'button') return true;
  // shadcn Button 用 forwardRef + button，捕获原生 button 即可
  return false;
}

/**
 * 安装全局点击日志（在 main.tsx 启动时调用一次）
 */
export function installClickLogger(): void {
  if (typeof window === 'undefined') return;
  const w = window as unknown as Record<string, unknown>;
  if (w[INSTALLED_KEY]) return;
  w[INSTALLED_KEY] = true;

  // 仅开发模式启用
  if (!import.meta.env.DEV) {
    console.info('[clickLogger] 已安装（仅 prod，dev 模式不打印）');
    return;
  }

  // 提供手动开关
  (window as unknown as { __CLICK_LOGGER_ENABLED__?: boolean }).__CLICK_LOGGER_ENABLED__ = true;

  // 全局 API：业务代码可手动打印
  (window as unknown as { clickLog: (feature: string, attrs: Record<string, string | number | boolean>, err?: unknown) => void }).clickLog = (
    feature: string,
    attrs: Record<string, string | number | boolean>,
    err?: unknown,
  ) => {
    const status = err ? 'err' : 'ok';
    const extraStr = formatAttrs(attrs);
    if (err) {
      const msg = err instanceof Error ? err.message : String(err);
      console.log(
        `%c[${nowTime()}] [CLICK] ${feature} ${extraStr} status=${status} msg="${msg}"`,
        'color:#ef4444;font-weight:bold',
      );
    } else {
      console.log(
        `%c[${nowTime()}] [CLICK] ${feature} ${extraStr} status=${status}`,
        'color:#22c55e',
      );
    }
  };

  document.addEventListener(
    'click',
    (e: MouseEvent) => {
      const wAny = window as unknown as { __CLICK_LOGGER_ENABLED__?: boolean };
      if (wAny.__CLICK_LOGGER_ENABLED__ === false) return;

      const target = e.target as HTMLElement | null;
      if (!target) return;

      // 找到最近的 button/role=button 祖先
      let el: HTMLElement | null = target;
      let found: HTMLElement | null = null;
      // 限制遍历深度，避免误匹配 body
      for (let i = 0; i < 8 && el; i++) {
        if (shouldCapture(el)) {
          found = el;
          break;
        }
        el = el.parentElement;
      }
      if (!found) return;

      const feature = pickFeatureName(found);
      const extra = pickExtraAttrs(found);
      const text = (found.textContent ?? '').trim().slice(0, 30);
      if (text) extra['text'] = text;
      const tag = found.tagName.toLowerCase();
      extra['tag'] = tag;

      const extraStr = formatAttrs(extra);
      // 区分样式：button 默认绿，disabled/err 红
      const isDisabled = (found as HTMLButtonElement).disabled;
      const color = isDisabled ? '#f59e0b' : '#3b82f6';
      console.log(
        `%c[${nowTime()}] [CLICK] ${feature} ${extraStr}`,
        `color:${color};font-weight:bold`,
      );
    },
    true, // capture 阶段，确保看到所有点击
  );

  console.info(
    '%c[clickLogger] 已启用 — 所有 button/link 点击都会打印到 console',
    'color:#22c55e;font-weight:bold',
  );
}

/**
 * React Hook：在组件挂载时确保 clickLogger 已安装
 * （主要给 App 顶层用，main.tsx 已经调用过 installClickLogger）
 */
export function useClickLogger(): void {
  useEffect(() => {
    installClickLogger();
  }, []);
}

/**
 * 业务侧主动记录（与后端 API 日志格式对齐）
 * 用法：
 *   clickLog('factor-calc-submit', { code, period, factors: 'rsi_14,macd' });
 *   clickLog('kline-period-switch', { period: 'K_WEEK' }, error);
 */
export function clickLog(
  feature: string,
  attrs: Record<string, string | number | boolean>,
  err?: unknown,
): void {
  const w = window as unknown as { clickLog?: (f: string, a: Record<string, string | number | boolean>, e?: unknown) => void };
  w.clickLog?.(feature, attrs, err);
}
