/**
 * CrosshairLabels — 每个指标独立的 Bar 样式跟随标签
 *
 * 依据 docs/K线中枢.md §3.8
 *
 * 功能：
 *   - 每条指标线与十字光标的交点处，显示一个独立的 Bar 标签
 *   - 一个指标一个标签，分散显示，不遮挡主图 K 线
 *   - 按 pane 分组，每个 pane 内独立做堆叠避让
 *   - 命令式 DOM 更新（forwardRef + useImperativeHandle），不触发 React 重渲染
 *   - DOM 元素复用（recycle），避免抖动
 *   - 边缘翻转：靠近右边界时翻转到十字线左侧
 *   - 平滑过渡：transition: top 0.03s linear
 */

import { forwardRef, useImperativeHandle, useRef } from 'react';

import type { CrosshairLabelItem } from '../engine/types';

// ── 常量 ──────────────────────────────────────────────────────

/** 标签距十字线的水平偏移（px） */
const LABEL_OFFSET_X = 4;
/** 标签高度（px） */
const LABEL_HEIGHT = 20;
/** 标签水平内边距（px） */
const LABEL_PADDING_X = 6;
/** 右边界安全距离（px），小于此值时翻转 */
const EDGE_THRESHOLD = 4;
/** 堆叠避让时标签间最小垂直间距（px） */
const STACK_GAP = 2;

// ── Handle 接口 ───────────────────────────────────────────────

export interface CrosshairLabelsHandle {
  /**
   * 更新所有标签
   * @param labels - 标签数据数组，为空时隐藏所有标签
   */
  update(labels: CrosshairLabelItem[]): void;
}

// ── 工具函数 ──────────────────────────────────────────────────

/**
 * 格式化数值显示。
 * - 整数：原样
 * - 小数：保留 2-4 位有效数字
 * - 大数：自动加千分位
 */
function formatValue(value: number): string {
  if (!Number.isFinite(value)) return '--';

  // 整数直接返回（带千分位）
  if (Number.isInteger(value)) {
    return value.toLocaleString('en-US');
  }

  // 小数：根据数量级决定精度
  const abs = Math.abs(value);
  let digits: number;
  if (abs >= 1000) {
    digits = 2;
  } else if (abs >= 100) {
    digits = 2;
  } else if (abs >= 1) {
    digits = 3;
  } else if (abs >= 0.01) {
    digits = 4;
  } else {
    digits = 6;
  }

  return value.toLocaleString('en-US', {
    minimumFractionDigits: 0,
    maximumFractionDigits: digits,
  });
}

/**
 * 将十六进制颜色转换为 rgba。
 * 支持 #rgb、#rrggbb、#rrggbbaa 格式。
 */
function hexToRgba(hex: string, alpha: number): string {
  let h = hex.replace('#', '');

  // 支持 #rgb 简写
  if (h.length === 3) {
    h = h
      .split('')
      .map((c) => c + c)
      .join('');
  }

  // 至少需要 6 位
  if (h.length < 6) {
    return `rgba(0, 0, 0, ${alpha})`;
  }

  const r = parseInt(h.slice(0, 2), 16);
  const g = parseInt(h.slice(2, 4), 16);
  const b = parseInt(h.slice(4, 6), 16);

  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

// ── 组件 ──────────────────────────────────────────────────────

export const CrosshairLabels = forwardRef<CrosshairLabelsHandle>((_props, ref) => {
  const rootRef = useRef<HTMLDivElement>(null);

  useImperativeHandle(
    ref,
    () => ({
      update(labels: CrosshairLabelItem[]) {
        const root = rootRef.current;
        if (!root) return;

        // 空数据 → 全部隐藏
        if (labels.length === 0) {
          root.style.display = 'none';
          const children = root.children;
          for (let i = 0; i < children.length; i++) {
            (children[i] as HTMLDivElement).style.display = 'none';
          }
          return;
        }
        root.style.display = '';

        const containerWidth = root.clientWidth;

        // ── DOM 元素复用（recycle） ──
        const existing = Array.from(root.children) as HTMLDivElement[];
        const needed = labels.length;

        // 不足则创建
        for (let i = existing.length; i < needed; i++) {
          const el = document.createElement('div');
          el.style.position = 'absolute';
          el.style.display = 'flex';
          el.style.alignItems = 'center';
          el.style.gap = '6px';
          el.style.height = `${LABEL_HEIGHT}px`;
          el.style.padding = `0 ${LABEL_PADDING_X}px`;
          el.style.fontSize = '11px';
          el.style.fontFamily =
            "'Inter', system-ui, -apple-system, sans-serif";
          el.style.fontWeight = '500';
          el.style.whiteSpace = 'nowrap';
          el.style.borderRadius = '0 3px 3px 0';
          el.style.boxShadow = '0 1px 3px rgba(0, 0, 0, 0.3)';
          el.style.transition = 'top 0.03s linear';
          el.style.pointerEvents = 'none';
          el.style.color = '#ffffff';

          // 两部分：label 名 + 数值
          const nameSpan = document.createElement('span');
          nameSpan.style.opacity = '0.9';
          nameSpan.style.fontWeight = '400';
          el.appendChild(nameSpan);

          const valueSpan = document.createElement('span');
          valueSpan.style.fontWeight = '600';
          valueSpan.style.fontFamily =
            "'JetBrains Mono', 'Fira Code', ui-monospace, monospace";
          el.appendChild(valueSpan);

          root.appendChild(el);
        }

        // 多余则隐藏
        for (let i = needed; i < existing.length; i++) {
          existing[i].style.display = 'none';
        }

        // ── 按 pane 分组 ──
        const byPane = new Map<number, CrosshairLabelItem[]>();
        for (const l of labels) {
          if (!byPane.has(l.paneIndex)) {
            byPane.set(l.paneIndex, []);
          }
          byPane.get(l.paneIndex)!.push(l);
        }

        // ── 逐个 pane 渲染（独立堆叠避让）──
        let globalIndex = 0;

        // 按 pane 索引升序处理
        const sortedPaneIndices = Array.from(byPane.keys()).sort((a, b) => a - b);

        for (const paneIndex of sortedPaneIndices) {
          const paneLabels = byPane.get(paneIndex)!;
          // 同一 pane 内按 Y 坐标升序排列（从上到下）
          const sorted = [...paneLabels].sort((a, b) => a.y - b.y);

          // 已占用的垂直区间（用于堆叠避让）
          const occupiedRanges: { min: number; max: number }[] = [];

          for (const item of sorted) {
            const el = root.children[globalIndex] as HTMLDivElement;
            const nameSpan = el.firstChild as HTMLSpanElement;
            const valueSpan = el.lastChild as HTMLSpanElement;

            el.style.display = '';

            // 设置文本内容
            nameSpan.textContent = `${item.label}:`;
            valueSpan.textContent = formatValue(item.value);

            // 计算 Y（堆叠避让：重叠则向下错开）
            let y = item.y - LABEL_HEIGHT / 2;
            for (const range of occupiedRanges) {
              if (y + LABEL_HEIGHT > range.min && y < range.max + STACK_GAP) {
                y = range.max + STACK_GAP; // 向下错开
              }
            }
            occupiedRanges.push({ min: y, max: y + LABEL_HEIGHT });
            // 保持按 min 排序以便下一次检测
            occupiedRanges.sort((a, b) => a.min - b.min);

            // 背景色 = 线条颜色半透明
            el.style.backgroundColor = hexToRgba(item.color, 0.85);

            // 判断是否需要翻转（靠近右边界）
            const labelWidth = el.offsetWidth || 80; // 估算宽度，首次渲染后会校正
            const willOverflow =
              item.x + LABEL_OFFSET_X + labelWidth > containerWidth - EDGE_THRESHOLD;

            if (willOverflow) {
              // 翻转到左侧
              el.style.left = `${item.x - LABEL_OFFSET_X - labelWidth}px`;
              el.style.borderRadius = '3px 0 0 3px';
              el.style.borderLeft = 'none';
              el.style.borderRight = `2px solid ${item.color}`;
            } else {
              // 默认在右侧
              el.style.left = `${item.x + LABEL_OFFSET_X}px`;
              el.style.borderRadius = '0 3px 3px 0';
              el.style.borderLeft = `2px solid ${item.color}`;
              el.style.borderRight = 'none';
            }

            // 设置 top（带 transition 平滑过渡）
            el.style.top = `${y}px`;

            globalIndex++;
          }
        }
      },
    }),
    [],
  );

  return (
    <div
      ref={rootRef}
      style={{
        position: 'absolute',
        top: 0,
        left: 0,
        width: '100%',
        height: '100%',
        pointerEvents: 'none',
        zIndex: 20,
        display: 'none',
      }}
    />
  );
});

CrosshairLabels.displayName = 'CrosshairLabels';

export default CrosshairLabels;
