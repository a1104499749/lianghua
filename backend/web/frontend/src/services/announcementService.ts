/**
 * Announcement API service.
 * Fetches stock announcements from the backend API.
 */

import apiClient from './apiClient';
import type { AnnouncementListResponse } from '@/types/announcement';

export const announcementService = {
  /**
   * Fetch announcements for a given stock code.
   * @param code Stock code (e.g. "SH.600519")
   * @param page Page number (1-based), default 1
   * @param pageSize Page size, default 20
   */
  fetchAnnouncements: async (
    code: string,
    page: number = 1,
    pageSize: number = 20,
  ): Promise<AnnouncementListResponse> => {
    return apiClient.get<AnnouncementListResponse>(
      `/api/alert/history`,
      { params: { code, page, page_size: pageSize } },
    );
  },
};

export default announcementService;
