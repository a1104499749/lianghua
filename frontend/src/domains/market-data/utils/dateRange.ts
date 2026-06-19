/**
 * K 线默认时间范围工具
 *
 * 日线首次加载默认展示最近一年；其他周期沿用 store 的 count。
 */

function formatDate(d: Date): string {
  const year = d.getFullYear();
  const month = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

/** 获取最近一年的时间范围（含今天） */
export function getOneYearRange(): { start: string; end: string } {
  const end = new Date();
  const start = new Date(end);
  start.setFullYear(start.getFullYear() - 1);
  return { start: formatDate(start), end: formatDate(end) };
}
