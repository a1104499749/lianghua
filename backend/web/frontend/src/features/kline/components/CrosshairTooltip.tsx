/**
 * CrosshairTooltip - Imperative tooltip for K-line crosshair data.
 *
 * Uses forwardRef + useImperativeHandle to expose an `update()` method
 * that directly manipulates the DOM. This completely avoids React state
 * updates and re-renders when the crosshair moves, which is the root cause
 * fix for the K-line chart left-shift bug.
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
  /** Imperatively update tooltip content and visibility (no React re-render) */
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

const LABELS = ['T', 'O', 'H', 'L', 'C', 'V'] as const;

const CrosshairTooltip = forwardRef<CrosshairTooltipHandle>((_props, ref) => {
  const rootRef = useRef<HTMLDivElement>(null);
  const rowRefs = useRef<(HTMLSpanElement | null)[]>([]);

  useImperativeHandle(ref, () => ({
    update(data: CrosshairDataPoint | null) {
      const root = rootRef.current;
      if (!root) return;

      if (!data) {
        root.style.display = 'none';
        return;
      }

      root.style.display = '';
      const values = [
        data.time_key,
        fmt(data.open),
        fmt(data.high),
        fmt(data.low),
        fmt(data.close),
        fmtVolume(data.volume),
      ];
      for (let i = 0; i < LABELS.length; i++) {
        const el = rowRefs.current[i];
        if (el) el.textContent = values[i];
      }
    },
  }));

  return (
    <Box
      ref={rootRef}
      sx={{
        position: 'absolute',
        left: 28,
        top: -44,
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
      }}
    >
      {LABELS.map((label, i) => (
        <Box
          key={label}
          sx={{
            display: 'flex',
            justifyContent: 'space-between',
            gap: 1.5,
            py: 0.15,
          }}
        >
          <Box
            component="span"
            sx={{ fontSize: 10, color: COLORS.textMuted, fontWeight: 500, minWidth: 14 }}
          >
            {label}
          </Box>
          <Box
            component="span"
            ref={(el: HTMLSpanElement | null) => { rowRefs.current[i] = el; }}
            sx={{
              fontSize: 10,
              fontWeight: 600,
              fontFamily: "'JetBrains Mono', 'Fira Code', monospace",
              color: label === 'T' ? COLORS.accentPrimary : COLORS.textPrimary,
            }}
          >
            --
          </Box>
        </Box>
      ))}
    </Box>
  );
});

CrosshairTooltip.displayName = 'CrosshairTooltip';

export default CrosshairTooltip;
