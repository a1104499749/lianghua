/**
 * Announcement-related types.
 * Used by announcementService and AnnouncementPanel feature.
 */

export interface Announcement {
  id: string;
  stock_code: string;
  title: string;
  summary: string;
  url?: string;
  published_at: string; // ISO datetime
  source?: string; // 来源（巨潮/交易所等）
}

export interface AnnouncementListResponse {
  code: string;
  total: number;
  items: Announcement[];
}
