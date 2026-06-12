/**
 * StatCard - 通用统计卡片组件
 * 实现组件复用，统一统计展示样式
 * 支持：标题、网格布局、自定义列数、分组展示
 */
import { ReactNode } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Divider from '@mui/material/Divider';
import { COLORS } from '@/config/constants';

export interface StatItem {
  label: string;
  value: string | number;
  positive?: boolean; // true=绿色(下跌/负收益), false=红色(上涨/正收益), undefined=中性
  formatter?: (value: any) => string;
}

export interface StatCardProps {
  title: string;
  items: StatItem[];
  columns?: number; // 列数，默认2
  showDivider?: boolean;
  headerAction?: ReactNode;
  gap?: number;
}

/**
 * 通用统计项渲染
 */
export function StatItemRow({ label, value, positive }: StatItem) {
  let color: string = COLORS.textPrimary;
  if (positive === true) color = COLORS.colorDown; // 绿色 - 下跌/负收益
  if (positive === false) color = COLORS.colorUp; // 红色 - 上涨/正收益

  const displayValue = typeof value === 'number' 
    ? (Number.isInteger(value) ? String(value) : value.toFixed(2))
    : String(value);

  return (
    <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', py: 0.25 }}>
      <Typography variant="body2" sx={{ color: COLORS.textMuted, fontSize: 11 }}>
        {label}
      </Typography>
      <Typography variant="body2" sx={{ color, fontSize: 11, fontWeight: 500 }}>
        {displayValue}
      </Typography>
    </Box>
  );
}

/**
 * 通用统计卡片组件
 * 用法：
 * <StatCard
 *   title="价格统计"
 *   items={[
 *     { label: '当前价格', value: 10.5 },
 *     { label: '最高价', value: 12.3, positive: true },
 *   ]}
 * />
 */
export default function StatCard({
  title,
  items,
  columns = 2,
  showDivider = true,
  headerAction,
  gap = 1,
}: StatCardProps) {
  if (!items || items.length === 0) return null;

  return (
    <>
      {showDivider && <Divider sx={{ my: 0.5 }} />}
      
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 0.5 }}>
        <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12, fontWeight: 500 }}>
          {title}
        </Typography>
        {headerAction}
      </Box>

      <Box
        sx={{
          display: 'grid',
          gridTemplateColumns: `repeat(${columns}, 1fr)`,
          gap: gap,
        }}
      >
        {items.map((item, index) => (
          <StatItemRow key={`${item.label}-${index}`} {...item} />
        ))}
      </Box>
    </>
  );
}

/**
 * 格式化成交量
 */
export function formatVolume(vol: number): string {
  if (!vol && vol !== 0) return '-';
  if (vol >= 100000000) return `${(vol / 100000000).toFixed(2)}亿`;
  if (vol >= 10000) return `${(vol / 10000).toFixed(2)}万`;
  return vol.toFixed(0);
}

/**
 * 格式化百分比
 */
export function formatPercent(value: number, decimals: number = 2): string {
  if (!value && value !== 0) return '-';
  return `${value.toFixed(decimals)}%`;
}

/**
 * 格式化价格
 */
export function formatPrice(value: number, decimals: number = 2): string {
  if (!value && value !== 0) return '-';
  return value.toFixed(decimals);
}