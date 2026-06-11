/**
 * AnnouncementPanel - Stock announcement list display.
 * Shows paginated announcements with loading/empty/error states.
 *
 * TODO: 替换为真实 API 后端就绪后移除 mock 数据
 */

import { useEffect, useState } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Card from '@mui/material/Card';
import CardContent from '@mui/material/CardContent';
import CardActionArea from '@mui/material/CardActionArea';
import Chip from '@mui/material/Chip';
import Skeleton from '@mui/material/Skeleton';
import Pagination from '@mui/material/Pagination';
import OpenInNewIcon from '@mui/icons-material/OpenInNew';
import { COLORS } from '@/config/constants';
import { useAppStore } from '@/stores/useAppStore';
import { useStockStore } from '@/stores/useStockStore';
import announcementService from '@/services/announcementService';
import type { Announcement } from '@/types/announcement';

const PAGE_SIZE = 10;

export default function AnnouncementPanel() {
  const currentStock = useStockStore((s) => s.currentStock);
  const announcements = useAppStore((s) => s.announcements);
  const announcementsLoading = useAppStore((s) => s.announcementsLoading);
  const setAnnouncements = useAppStore((s) => s.setAnnouncements);
  const setAnnouncementsLoading = useAppStore((s) => s.setAnnouncementsLoading);
  const addToast = useAppStore((s) => s.addToast);

  const [page, setPage] = useState(1);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!currentStock) return;

    const load = async () => {
      setAnnouncementsLoading(true);
      setError(null);
      try {
        const data = await announcementService.fetchAnnouncements(currentStock, 1, 100);
        setAnnouncements(data.items);
      } catch (err) {
        const msg = err instanceof Error ? err.message : '加载公告失败';
        setError(msg);
        addToast(msg, 'error');
      } finally {
        setAnnouncementsLoading(false);
      }
    };

    load();
  }, [currentStock, setAnnouncements, setAnnouncementsLoading, addToast]);

  const totalPages = Math.max(1, Math.ceil(announcements.length / PAGE_SIZE));
  const paged = announcements.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);

  // Loading state
  if (announcementsLoading) {
    return (
      <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
        <Typography variant="h6" sx={{ fontSize: 14, fontWeight: 600 }}>
          公告
        </Typography>
        {[1, 2, 3].map((i) => (
          <Card key={i} sx={{ bgcolor: COLORS.bgCard, border: `1px solid ${COLORS.borderColor}` }}>
            <CardContent sx={{ p: 1.5, '&:last-child': { pb: 1.5 } }}>
              <Skeleton variant="text" width="70%" height={20} />
              <Skeleton variant="text" width="100%" height={14} sx={{ mt: 0.5 }} />
              <Skeleton variant="text" width="40%" height={12} sx={{ mt: 0.5 }} />
            </CardContent>
          </Card>
        ))}
      </Box>
    );
  }

  // Error state
  if (error) {
    return (
      <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
        <Typography variant="h6" sx={{ fontSize: 14, fontWeight: 600 }}>
          公告
        </Typography>
        <Box sx={{ textAlign: 'center', py: 4 }}>
          <Typography variant="body2" sx={{ color: COLORS.colorUp, fontSize: 12 }}>
            {error}
          </Typography>
        </Box>
      </Box>
    );
  }

  // Empty state
  if (announcements.length === 0) {
    return (
      <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
        <Typography variant="h6" sx={{ fontSize: 14, fontWeight: 600 }}>
          公告
        </Typography>
        <Box sx={{ textAlign: 'center', py: 4 }}>
          <Typography variant="body2" sx={{ color: COLORS.textMuted, fontSize: 12 }}>
            暂无公告
          </Typography>
        </Box>
      </Box>
    );
  }

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <Typography variant="h6" sx={{ fontSize: 14, fontWeight: 600 }}>
          公告
        </Typography>
        <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
          共 {announcements.length} 条
        </Typography>
      </Box>

      {paged.map((ann) => (
        <AnnouncementCard key={ann.id} announcement={ann} />
      ))}

      {totalPages > 1 && (
        <Pagination
          count={totalPages}
          page={page}
          onChange={(_, v) => setPage(v)}
          size="small"
          sx={{
            display: 'flex',
            justifyContent: 'center',
            '& .MuiPaginationItem-root': { fontSize: 11, color: COLORS.textSecondary },
          }}
        />
      )}
    </Box>
  );
}

function AnnouncementCard({ announcement }: { announcement: Announcement }) {
  const publishedDate = new Date(announcement.published_at).toLocaleDateString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  });

  return (
    <Card
      sx={{
        bgcolor: COLORS.bgCard,
        border: `1px solid ${COLORS.borderColor}`,
        borderRadius: 1,
        '&:hover': { borderColor: COLORS.accentPrimary },
        transition: 'border-color 0.2s',
      }}
    >
      <CardActionArea
        onClick={() => {
          if (announcement.url) {
            window.open(announcement.url, '_blank', 'noopener');
          }
        }}
        sx={{ display: 'block' }}
      >
        <CardContent sx={{ p: 1.5, '&:last-child': { pb: 1.5 } }}>
          <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 1 }}>
            <Typography
              sx={{
                fontSize: 13,
                fontWeight: 600,
                color: announcement.url ? COLORS.accentPrimary : COLORS.textPrimary,
                lineHeight: 1.4,
                flex: 1,
              }}
            >
              {announcement.title}
              {announcement.url && (
                <OpenInNewIcon sx={{ fontSize: 12, ml: 0.5, verticalAlign: 'middle', opacity: 0.6 }} />
              )}
            </Typography>
          </Box>

          <Typography
            sx={{
              fontSize: 11.5,
              color: COLORS.textSecondary,
              mt: 0.75,
              lineHeight: 1.5,
              display: '-webkit-box',
              WebkitLineClamp: 2,
              WebkitBoxOrient: 'vertical',
              overflow: 'hidden',
            }}
          >
            {announcement.summary}
          </Typography>

          <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mt: 1 }}>
            <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>
              {publishedDate}
            </Typography>
            {announcement.source && (
              <Chip
                label={announcement.source}
                size="small"
                sx={{
                  height: 18,
                  fontSize: 9,
                  bgcolor: `${COLORS.accentSecondary}22`,
                  color: COLORS.accentSecondary,
                  fontWeight: 500,
                }}
              />
            )}
          </Box>
        </CardContent>
      </CardActionArea>
    </Card>
  );
}
