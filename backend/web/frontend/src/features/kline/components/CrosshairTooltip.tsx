/**
 * CrosshairTooltip - Imperative tooltip for K-line crosshair data.
 *
 * Uses forwardRef + useImperativeHandle to expose an `update()` method
 * that directly manipulates the DOM. This completely avoids React state
 * updates and re-renders when the crosshair moves, which is the root cause
 * fix for the K-line chart left-shift bug.
 *
 * Positioning: The tooltip follows the cursor position, flipping to the
 * opposite side when near chart edges to avoid clipping.
 */

import React, {
  forwardRef,
  useImperativeHandle,
  useRef,
} from 'react';
import Box from '@mui/material/Box';
import { COLORS } from '@/config/constants';
import type { CrosshairDataPoint } from '@/types/kline';

export interface CrosshairTooltipHandle {
  /** Imperatively update tooltip content, position, and visibility (no React re-render) */
  update(data: CrosshairDataPoint | null): void;
}

/** Format a numeric value */
function fmt(value: number, decimals = 2): string {
  return value.toFixed(decimals);
}

/** Format volume value */
function fmtVolume(value: number): string {
  const wan = value / 10000;
  if (wan >= 10000) return `${(wan / 10000).toFixed(2)}亿`;
  return `${wan.toFixed(1)}万`;
}

/** Tooltip offset from cursor position (px) */
const TOOLTIP_OFFSET_X = 16;
const TOOLTIP_OFFSET_Y = 16;
/** Estimated tooltip width/height for edge detection (px) */
const EST_TOOLTIP_WIDTH = 160;
const EST_TOOLTIP_HEIGHT = 160;

const CrosshairTooltip = forwardRef<CrosshairTooltipHandle>((_props, ref) => {
  const rootRef = useRef<HTMLDivElement>(null);
  const contentRef = useRef<HTMLDivElement>(null);

  useImperativeHandle(ref, () => ({
    update(data: CrosshairDataPoint | null) {
      const root = rootRef.current;
      const content = contentRef.current;
      if (!root || !content) return;

      if (!data) {
        root.style.display = 'none';
        return;
      }

      root.style.display = '';

      // ── Dynamic positioning: follow cursor, flip at edges ──
      if (data.cursorPoint) {
        const containerWidth = root.parentElement?.clientWidth || 800;
        const containerHeight = root.parentElement?.clientHeight || 500;
        const { x, y } = data.cursorPoint;

        // Horizontal: prefer right side of cursor, flip left if near right edge
        let left: number;
        if (x + TOOLTIP_OFFSET_X + EST_TOOLTIP_WIDTH < containerWidth) {
          left = x + TOOLTIP_OFFSET_X;
        } else {
          left = x - TOOLTIP_OFFSET_X - EST_TOOLTIP_WIDTH;
        }
        left = Math.max(4, Math.min(left, containerWidth - EST_TOOLTIP_WIDTH - 4));

        // Vertical: prefer below cursor, flip above if near bottom edge
        let top: number;
        if (y + TOOLTIP_OFFSET_Y + EST_TOOLTIP_HEIGHT < containerHeight) {
          top = y + TOOLTIP_OFFSET_Y;
        } else {
          top = y - TOOLTIP_OFFSET_Y - EST_TOOLTIP_HEIGHT;
        }
        top = Math.max(4, Math.min(top, containerHeight - 40));

        root.style.left = `${left}px`;
        root.style.top = `${top}px`;
      }

      // Determine if we're on the main chart (has OHLCV) or sub-chart (only indicators)
      const hasOHLCV = !isNaN(data.open) && !isNaN(data.close);

      // Build rows dynamically
      const rows: { label: string; value: string; color?: string }[] = [];

      if (hasOHLCV) {
        // Main chart: show OHLCV + indicators
        rows.push(
          { label: 'T', value: data.time_key, color: COLORS.accentPrimary },
          { label: 'O', value: fmt(data.open) },
          { label: 'H', value: fmt(data.high) },
          { label: 'L', value: fmt(data.low) },
          { label: 'C', value: fmt(data.close) },
          { label: 'V', value: fmtVolume(data.volume) },
        );
      } else if (data.time_key) {
        // Sub-chart: show time + indicators only
        rows.push({ label: 'T', value: data.time_key, color: COLORS.accentPrimary });
      }

      if (data.indicators && data.indicators.length > 0) {
        for (const ind of data.indicators) {
          rows.push({ label: ind.label, value: fmt(ind.value), color: ind.color });
        }
      }

      // Render rows
      content.innerHTML = '';
      for (const row of rows) {
        const rowEl = document.createElement('div');
        rowEl.style.display = 'flex';
        rowEl.style.justifyContent = 'space-between';
        rowEl.style.gap = '12px';
        rowEl.style.padding = '1px 0';

        const labelEl = document.createElement('span');
        labelEl.style.fontSize = '10px';
        labelEl.style.color = COLORS.textMuted;
        labelEl.style.fontWeight = '500';
        labelEl.style.minWidth = '14px';
        labelEl.textContent = row.label;

        const valueEl = document.createElement('span');
        valueEl.style.fontSize = '10px';
        valueEl.style.fontWeight = '600';
        valueEl.style.fontFamily = "'JetBrains Mono', 'Fira Code', monospace";
        valueEl.style.color = row.color ?? COLORS.textPrimary;
        valueEl.textContent = row.value;

        rowEl.appendChild(labelEl);
        rowEl.appendChild(valueEl);
        content.appendChild(rowEl);
      }
    },
  }));

  return (
    <Box
      ref={rootRef}
      sx={{
        position: 'absolute',
        left: 28,
        top: 28,
        zIndex: 999,
        pointerEvents: 'none',
        display: 'none',
        backgroundColor: 'rgba(0, 0, 0, 0.85)',
        color: COLORS.textPrimary,
        borderRadius: '4px',
        px: 1,
        py: 0.75,
        border: `1px solid ${COLORS.borderColor}`,
        backdropFilter: 'blur(4px)',
        minWidth: 120,
        transition: 'left 0.05s ease-out, top 0.05s ease-out',
      }}
    >
      <div ref={contentRef} />
    </Box>
  );
});

CrosshairTooltip.displayName = 'CrosshairTooltip';

export default CrosshairTooltip;
