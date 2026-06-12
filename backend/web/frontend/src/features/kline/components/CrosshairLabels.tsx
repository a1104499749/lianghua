/**
 * CrosshairLabels — HTML overlay labels that follow the cursor at indicator cross points.
 *
 * Displays semi-transparent (50%) value labels next to each indicator line
 * at the crosshair intersection point. Uses imperative DOM updates for
 * performance (no React re-renders on crosshair move).
 *
 * Supports:
 * - Main chart overlay indicators (MA, EMA, BOLL, etc.)
 * - Sub-chart independent indicators (MACD, RSI, KDJ, etc.)
 * - Overlay stock comparison lines
 */

import React, { forwardRef, useImperativeHandle, useRef } from 'react';

export interface CrosshairLabelItem {
  /** Display name, e.g. "MA5" or "MACD-DIF" */
  label: string;
  /** Numeric value at crosshair position */
  value: number;
  /** Label / line color (hex) */
  color: string;
  /** X position in chart container (px) */
  x: number;
  /** Y position in chart container (px) — from priceToCoordinate() */
  y: number;
}

export interface CrosshairLabelsHandle {
  /** Update label positions and visibility (imperative, zero re-renders) */
  update(labels: CrosshairLabelItem[]): void;
}

/** Format a numeric value */
function fmt(value: number, decimals = 2): string {
  return value.toFixed(decimals);
}

/** Label offset from the crosshair vertical line (px) */
const LABEL_OFFSET_X = 10;
/** Estimated label height for stacking when overlapping */
const LABEL_HEIGHT = 18;

const CrosshairLabels = forwardRef<CrosshairLabelsHandle>((_props, ref) => {
  const rootRef = useRef<HTMLDivElement>(null);

  useImperativeHandle(ref, () => ({
    update(labels: CrosshairLabelItem[]) {
      const root = rootRef.current;
      if (!root) return;

      if (labels.length === 0) {
        root.style.display = 'none';
        return;
      }
      root.style.display = '';

      // ── Build / update label DOM elements ──
      // We recycle existing child divs to avoid DOM thrashing
      const existing = Array.from(root.children) as HTMLDivElement[];
      const needed = labels.length;

      // Create extra elements if needed
      for (let i = existing.length; i < needed; i++) {
        const el = document.createElement('div');
        el.style.position = 'absolute';
        el.style.pointerEvents = 'none';
        el.style.whiteSpace = 'nowrap';
        el.style.fontSize = '11px';
        el.style.fontWeight = '600';
        el.style.fontFamily = "'JetBrains Mono', 'Fira Code', monospace";
        el.style.lineHeight = `${LABEL_HEIGHT}px`;
        el.style.padding = '0 6px';
        el.style.borderRadius = '3px';
        el.style.color = '#fff';
        el.style.zIndex = '100';
        el.style.transition = 'left 0.03s ease-out, top 0.03s ease-out';
        root.appendChild(el);
      }

      // Hide surplus elements
      for (let i = needed; i < existing.length; i++) {
        existing[i].style.display = 'none';
      }

      // ── Simple vertical stacking to avoid overlap ──
      // Sort labels by Y so we can stack close ones
      const sorted = labels
        .map((l, idx) => ({ ...l, originalIndex: idx }))
        .sort((a, b) => a.y - b.y);

      const occupiedRanges: { min: number; max: number }[] = [];

      for (let i = 0; i < sorted.length; i++) {
        const item = sorted[i];
        const el = root.children[i] as HTMLDivElement;
        el.style.display = '';

        // Determine Y with stacking to avoid overlap
        let y = item.y - LABEL_HEIGHT / 2;
        for (const range of occupiedRanges) {
          if (y + LABEL_HEIGHT > range.min && y < range.max) {
            // Overlap — shift down
            y = range.max;
          }
        }
        occupiedRanges.push({ min: y, max: y + LABEL_HEIGHT });
        occupiedRanges.sort((a, b) => a.min - b.min);

        // Hex color → rgba with 0.5 alpha for semi-transparent background
        const bgColor = hexToRgba(item.color, 0.5);
        const borderColor = item.color;

        el.textContent = `${item.label}: ${fmt(item.value)}`;
        el.style.left = `${item.x + LABEL_OFFSET_X}px`;
        el.style.top = `${y}px`;
        el.style.backgroundColor = bgColor;
        el.style.border = `1px solid ${borderColor}`;
      }
    },
  }));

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
        zIndex: 50,
        display: 'none',
      }}
    />
  );
});

CrosshairLabels.displayName = 'CrosshairLabels';

/** Convert hex color (#RRGGBB) to rgba string with given alpha */
function hexToRgba(hex: string, alpha: number): string {
  // Remove # prefix
  const clean = hex.replace('#', '');
  // Handle shorthand (#RGB)
  const full =
    clean.length === 3
      ? clean
          .split('')
          .map((c) => c + c)
          .join('')
      : clean;
  const r = parseInt(full.substring(0, 2), 16);
  const g = parseInt(full.substring(2, 4), 16);
  const b = parseInt(full.substring(4, 6), 16);
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

export default CrosshairLabels;
