/**
 * TimeShareSparkline — 自选股行内迷你分时折线（K_1M 收盘价序列）
 *
 * 选型原则：
 *   - 纯 SVG，不引第三方图表库（不增技术栈）
 *   - 仅在 active 行按需拉 K_1M，避免 N+1 拉取所有自选股
 *   - 不写妥协代码：折线基于真实 K_1M 收盘价序列，无数据时显式占位
 */
import { useQuery } from '@tanstack/react-query';
import { useMemo } from 'react';

import { getKlineApiV1MarketDataKlineGet } from '@infrastructure/api/generated/lianghuaQuantAPI';
import type { KLineDataPoint } from '../types';

export interface TimeShareSparklineProps {
  code: string;
  width?: number;
  height?: number;
  /** 当日是否上涨（用于着色） */
  isUp: boolean;
}

const SPARK_W = 64;
const SPARK_H = 22;
const STROKE_W = 1;

export function TimeShareSparkline({
  code,
  width = SPARK_W,
  height = SPARK_H,
  isUp,
}: TimeShareSparklineProps) {
  const { data, isLoading } = useQuery({
    queryKey: ['sparkline-1m', code],
    queryFn: async () => {
      const resp = (await getKlineApiV1MarketDataKlineGet({
        code,
        kline_type: 'K_1M',
        adjust: 'NONE',
        count: 240,
      })) as { rows: KLineDataPoint[] };
      return resp.rows ?? [];
    },
    enabled: Boolean(code),
    staleTime: 60_000,
    gcTime: 5 * 60_000,
    retry: 0,
  });

  const path = useMemo(() => {
    if (!data || data.length < 2) return null;
    const closes = data.map((r) => r.close);
    const min = Math.min(...closes);
    const max = Math.max(...closes);
    const span = max - min || 1;
    const stepX = width / (closes.length - 1);
    const points = closes.map((c, i) => {
      const x = i * stepX;
      // 上方 = max（SVG y 轴向下）
      const y = height - ((c - min) / span) * (height - 2) - 1;
      return `${x.toFixed(2)},${y.toFixed(2)}`;
    });
    return `M ${points.join(' L ')}`;
  }, [data, width, height]);

  const color = isUp ? 'var(--quantum-up, #ef4444)' : 'var(--quantum-down, #22c55e)';

  if (isLoading) {
    return (
      <svg
        width={width}
        height={height}
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label="分时加载中"
      >
        <line
          x1={0}
          y1={height / 2}
          x2={width}
          y2={height / 2}
          stroke="currentColor"
          strokeWidth={0.5}
          strokeDasharray="2 2"
          className="text-text-tertiary"
        />
      </svg>
    );
  }

  if (!path) {
    return (
      <svg
        width={width}
        height={height}
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label="无分时数据"
      >
        <text
          x={width / 2}
          y={height / 2 + 3}
          textAnchor="middle"
          className="fill-text-tertiary"
          fontSize={8}
        >
          --
        </text>
      </svg>
    );
  }

  return (
    <svg
      width={width}
      height={height}
      viewBox={`0 0 ${width} ${height}`}
      role="img"
      aria-label="今日分时"
    >
      <path
        d={path}
        fill="none"
        stroke={color}
        strokeWidth={STROKE_W}
        strokeLinecap="round"
        strokeLinejoin="round"
        opacity={0.9}
      />
    </svg>
  );
}

export default TimeShareSparkline;
