/**
 * User note types.
 * Notes are stored locally in localStorage via zustand persist.
 * Notes can be attached to specific K-line dates and displayed on the chart.
 */

export interface Note {
  id: string; // uuid
  stock_code: string;
  content: string; // markdown 内容
  title: string;
  created_at: string; // ISO datetime
  updated_at: string;
  time_key?: string; // Optional: K-line date this note is attached to (YYYY-MM-DD)
  show_on_chart?: boolean; // 是否在 K 线图上显示 marker（默认 true）
  chart_marker?: {
    color: string;
    position: 'aboveBar' | 'belowBar' | 'inBar';
    shape: 'arrowUp' | 'arrowDown' | 'circle' | 'square';
  };
}
