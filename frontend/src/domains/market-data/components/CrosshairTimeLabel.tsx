/**
 * CrosshairTimeLabel — 底部时间轴上的蓝色胶囊标签
 *
 * 十字光标正下方，时间轴（time scale）上显示日期时间的蓝色胶囊标签。
 * 采用 forwardRef + useImperativeHandle 命令式 DOM 更新，避免 React 重渲染。
 *
 * 设计来源：docs/K线中枢.md §3.7 TimeLabel（底部时间轴标签）设计
 */

import { forwardRef, useImperativeHandle, useRef } from 'react';

/**
 * 周期级别，用于决定时间格式化粒度
 */
export type TimeLabelGranularity = 'day_plus' | 'hour_minute' | 'tick';

export interface CrosshairTimeLabelHandle {
  /**
   * 更新标签内容与位置
   * @param time 时间字符串，为 null 时隐藏标签
   * @param x 十字光标 X 坐标（像素，相对父容器），为 null 时隐藏标签
   */
  update(time: string | null, x: number | null): void;
}

export interface CrosshairTimeLabelProps {
  /** 时间格式化粒度，默认 'hour_minute' */
  granularity?: TimeLabelGranularity;
  className?: string;
}

/**
 * 中文月份名称数组（0-11）
 */
const MONTH_NAMES = [
  '1月', '2月', '3月', '4月', '5月', '6月',
  '7月', '8月', '9月', '10月', '11月', '12月',
];

/**
 * 格式化时间标签
 *
 * 规则：
 * - 日线及以上："25 10月 '24"（日 月 '年）
 * - 小时/分钟："25 10月 '24 14:30"（日 月 '年 时:分）
 * - 分时："14:30"（只显示时间）
 */
function formatTimeLabel(time: string, granularity: TimeLabelGranularity): string {
  // 尝试解析 ISO 格式（YYYY-MM-DDTHH:mm:ss 或 YYYY-MM-DD HH:mm:ss）
  // 也支持 YYYY-MM-DD 纯日期
  let date: Date | null = null;

  // 处理各种时间格式
  const normalized = time.replace(' ', 'T');
  const parsed = new Date(normalized);

  if (!Number.isNaN(parsed.getTime())) {
    date = parsed;
  } else {
    // 尝试从字符串中提取数字
    const match = time.match(/(\d{4})[-/](\d{1,2})[-/](\d{1,2})[ T]?(\d{1,2})?:?(\d{1,2})?/);
    if (match) {
      const [, y, m, d, h = '0', min = '0'] = match;
      date = new Date(Number(y), Number(m) - 1, Number(d), Number(h), Number(min));
    }
  }

  if (!date || Number.isNaN(date.getTime())) {
    return time; // 解析失败直接返回原始字符串
  }

  const day = date.getDate();
  const month = MONTH_NAMES[date.getMonth()];
  const yearShort = `'${String(date.getFullYear()).slice(-2)}`;
  const hours = String(date.getHours()).padStart(2, '0');
  const minutes = String(date.getMinutes()).padStart(2, '0');

  switch (granularity) {
    case 'day_plus':
      // 日线及以上："25 10月 '24"
      return `${day} ${month} ${yearShort}`;
    case 'tick':
      // 分时："14:30"
      return `${hours}:${minutes}`;
    case 'hour_minute':
    default:
      // 小时/分钟："25 10月 '24 14:30"
      return `${day} ${month} ${yearShort} ${hours}:${minutes}`;
  }
}

export const CrosshairTimeLabel = forwardRef<CrosshairTimeLabelHandle, CrosshairTimeLabelProps>(
  ({ granularity = 'hour_minute', className }, ref) => {
    const rootRef = useRef<HTMLDivElement>(null);

    useImperativeHandle(
      ref,
      () => ({
        update(time: string | null, x: number | null) {
          const root = rootRef.current;
          if (!root) return;

          if (!time || x === null) {
            root.style.display = 'none';
            return;
          }
          root.style.display = '';

          // 格式化时间文本
          const formatted = formatTimeLabel(time, granularity);
          root.textContent = formatted;

          // 水平居中于十字线（left = x - offsetWidth / 2）
          const labelWidth = root.offsetWidth;
          root.style.left = `${x - labelWidth / 2}px`;
        },
      }),
      [granularity],
    );

    return (
      <div
        ref={rootRef}
        className={className}
        style={{
          position: 'absolute',
          bottom: 0,
          transform: 'translateY(50%)',
          zIndex: 10,
          pointerEvents: 'none',
          display: 'none',
          backgroundColor: '#3b82f6',
          color: '#ffffff',
          fontSize: 12,
          fontWeight: 600,
          padding: '2px 8px',
          borderRadius: 4,
          whiteSpace: 'nowrap',
          fontFamily: 'ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace',
          lineHeight: 1.4,
        }}
      />
    );
  },
);

CrosshairTimeLabel.displayName = 'CrosshairTimeLabel';

export default CrosshairTimeLabel;
