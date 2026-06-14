/**
 * NotificationBar - 全局通知栏（悬浮 + 顶栏时间线版）
 *
 * v1.3 设计要点：
 * 1. 默认悬浮位置：Header 下沿（top ≈ 64px），水平居中；
 * 2. 宽度：约占视口 1/3（最大 520px，最小 360px）；
 * 3. 卡片化：每条通知是一张带严重程度色条的卡片；
 * 4. 时间线动画：最新一条进入"当前"位置（高亮，左侧），旧条目向右滑动并逐级降低透明度；
 * 5. 拖拽定位：顶部"⋮⋮"手柄可拖动到视口任意位置，松手后写入 localStorage；
 * 6. 切换路由不卸载（位于 App 根级 Provider 内）。
 */

import { useEffect, useState, useRef, useCallback } from 'react';
import IconButton from '@mui/material/IconButton';
import Box from '@mui/material/Box';
import Button from '@mui/material/Button';
import Collapse from '@mui/material/Collapse';
import Stack from '@mui/material/Stack';
import Tooltip from '@mui/material/Tooltip';
import Typography from '@mui/material/Typography';
import { useNotificationStore } from '@/stores/useNotificationStore';
import type { Notification } from '@/types/notification';
import { COLORS, LAYOUT } from '@/config/constants';
import { useDraggable, type Position } from '@/hooks/useDraggable';

const POSITION_STORAGE_KEY = 'lianghua:notificationBar:position';

interface NotificationBarProps {
  /** 占视口宽度的比例（0-1），默认 1/3 */
  widthRatio?: number;
  /** 最小/最大宽度约束 */
  minWidth?: number;
  maxWidth?: number;
  /** 卡片之间的间距（px） */
  gap?: number;
  /** 同时可见的最大卡片数 */
  visibleCount?: number;
}

/* ---------- 严重程度 → 边框/高亮色映射 ---------- */
const SEVERITY_THEME: Record<
  Notification['severity'],
  { color: string; bg: string; icon: string; label: string }
> = {
  success: { color: '#3fb950', bg: 'rgba(63,185,80,0.18)', icon: '✓', label: '成功' },
  error: { color: '#f85149', bg: 'rgba(248,81,73,0.18)', icon: '✕', label: '错误' },
  warning: { color: '#d29922', bg: 'rgba(210,153,34,0.18)', icon: '!', label: '警告' },
  info: { color: '#58a6ff', bg: 'rgba(88,166,255,0.18)', icon: 'i', label: '提示' },
};

/* ---------- 单卡片组件 ---------- */
function NotificationCard({
  notification,
  onDismiss,
  slotIndex,
  cardWidth,
}: {
  notification: Notification;
  onDismiss: (id: string) => void;
  slotIndex: number;
  cardWidth: number;
}) {
  const [expanded, setExpanded] = useState(false);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const dismissRef = useRef(onDismiss);
  dismissRef.current = onDismiss;

  const handleClose = useCallback(() => {
    if (timerRef.current) clearTimeout(timerRef.current);
    dismissRef.current(notification.id);
  }, [notification.id]);

  // 鼠标悬停暂停倒计时
  const pauseTimer = useCallback(() => {
    if (timerRef.current) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
  }, []);

  // 自动消失
  useEffect(() => {
    const dur = notification.durationMs ?? 5000;
    if (dur > 0) {
      timerRef.current = setTimeout(handleClose, dur);
      return () => {
        if (timerRef.current) clearTimeout(timerRef.current);
      };
    }
    return undefined;
  }, [handleClose, notification.durationMs]);

  const theme = SEVERITY_THEME[notification.severity];
  const hasDetails = !!notification.details;
  const hasActions = (notification.actions?.length ?? 0) > 0;
  const hasExpandable = hasDetails || hasActions;

  const isCurrent = slotIndex === 0;
  const opacity = Math.max(0.45, 1 - slotIndex * 0.18);
  const scale = isCurrent ? 1 : 0.94;
  const translateX = slotIndex * 12;
  const blur = slotIndex >= 2 ? 0.5 : 0;
  const shadowIntensity = isCurrent ? 8 : 4;
  const cardHeight = isCurrent ? 'auto' : 64;

  return (
    <Box
      onMouseEnter={pauseTimer}
      sx={{
        width: cardWidth,
        minWidth: cardWidth,
        maxWidth: cardWidth,
        flexShrink: 0,
        opacity,
        transform: `translateX(${translateX}px) scale(${scale})`,
        transition:
          'transform 0.45s cubic-bezier(0.22, 1, 0.36, 1), opacity 0.35s ease, box-shadow 0.35s ease, filter 0.35s ease',
        zIndex: 100 - slotIndex,
        filter: blur > 0 ? `blur(${blur}px)` : 'none',
        pointerEvents: 'auto',
      }}
    >
      <Box
        sx={{
          position: 'relative',
          bgcolor: isCurrent ? COLORS.bgCard : COLORS.bgSecondary,
          border: `1px solid ${isCurrent ? theme.color : COLORS.borderColor}`,
          borderLeft: `4px solid ${theme.color}`,
          borderRadius: 1.25,
          boxShadow: isCurrent ? `0 6px 20px rgba(0,0,0,0.45), 0 0 0 1px ${theme.bg}` : shadowIntensity,
          overflow: 'hidden',
          height: cardHeight,
          minHeight: 64,
        }}
      >
        {/* 头部 */}
        <Box
          sx={{
            display: 'flex',
            alignItems: 'center',
            gap: 1,
            px: 1.25,
            py: 0.75,
            borderBottom: expanded ? `1px solid ${COLORS.borderColor}` : 'none',
          }}
        >
          <Box
            sx={{
              width: 22,
              height: 22,
              borderRadius: '50%',
              bgcolor: theme.color,
              color: '#0d1117',
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              fontWeight: 700,
              fontSize: 13,
              flexShrink: 0,
            }}
          >
            {theme.icon}
          </Box>

          <Box sx={{ flex: 1, minWidth: 0 }}>
            <Typography
              variant="body2"
              sx={{
                fontSize: 13,
                fontWeight: 600,
                color: isCurrent ? COLORS.textPrimary : COLORS.textSecondary,
                whiteSpace: 'nowrap',
                overflow: 'hidden',
                textOverflow: 'ellipsis',
                lineHeight: 1.3,
              }}
              title={notification.title || theme.label}
            >
              {notification.title || theme.label}
            </Typography>
            {!isCurrent && (
              <Typography
                variant="caption"
                sx={{
                  fontSize: 11,
                  color: COLORS.textMuted,
                  whiteSpace: 'nowrap',
                  overflow: 'hidden',
                  textOverflow: 'ellipsis',
                  display: 'block',
                  lineHeight: 1.2,
                }}
                title={notification.message}
              >
                {notification.message}
              </Typography>
            )}
          </Box>

          <Stack direction="row" spacing={0.25} alignItems="center" sx={{ flexShrink: 0 }}>
            {hasExpandable && isCurrent && (
              <IconButton
                size="small"
                aria-label="expand"
                onClick={() => setExpanded((v) => !v)}
                sx={{ color: COLORS.textSecondary, p: 0.25 }}
              >
                <Box
                  component="span"
                  sx={{
                    fontSize: 12,
                    transition: 'transform 0.2s',
                    transform: expanded ? 'rotate(180deg)' : 'rotate(0deg)',
                    display: 'inline-block',
                    lineHeight: 1,
                  }}
                >
                  ⌄
                </Box>
              </IconButton>
            )}
            <IconButton
              size="small"
              aria-label="close"
              onClick={handleClose}
              sx={{ color: COLORS.textSecondary, p: 0.25 }}
            >
              <Box component="span" sx={{ fontSize: 12, lineHeight: 1 }}>✕</Box>
            </IconButton>
          </Stack>
        </Box>

        {isCurrent && (
          <Box sx={{ px: 1.25, py: 0.75 }}>
            <Typography
              variant="body2"
              sx={{
                fontSize: 12.5,
                lineHeight: 1.5,
                color: COLORS.textPrimary,
                wordBreak: 'break-word',
              }}
            >
              {notification.message}
            </Typography>

            <Collapse in={expanded} unmountOnExit>
              <Box sx={{ mt: 0.75, pt: 0.75, borderTop: `1px dashed ${COLORS.borderColor}` }}>
                {hasDetails && (
                  <Box
                    component="pre"
                    sx={{
                      m: 0,
                      mb: hasActions ? 0.75 : 0,
                      p: 0.75,
                      bgcolor: 'rgba(0,0,0,0.3)',
                      borderRadius: 0.5,
                      overflow: 'auto',
                      maxHeight: 140,
                      fontSize: 11,
                      fontFamily: 'monospace',
                      whiteSpace: 'pre-wrap',
                      wordBreak: 'break-all',
                      color: COLORS.textSecondary,
                    }}
                  >
                    {notification.details}
                  </Box>
                )}

                {hasActions && (
                  <Stack direction="row" spacing={0.5} justifyContent="flex-end" flexWrap="wrap">
                    {notification.actions!.map((act, i) => (
                      <Button
                        key={i}
                        size="small"
                        variant="outlined"
                        onClick={() => {
                          act.onClick();
                          handleClose();
                        }}
                        sx={{
                          fontSize: 11,
                          py: 0.15,
                          px: 0.85,
                          minWidth: 0,
                          color: theme.color,
                          borderColor: theme.bg,
                          '&:hover': {
                            borderColor: theme.color,
                            bgcolor: theme.bg,
                          },
                        }}
                      >
                        {act.label}
                      </Button>
                    ))}
                  </Stack>
                )}
              </Box>
            </Collapse>

            <Box
              sx={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                mt: 0.5,
                fontSize: 10.5,
                color: COLORS.textMuted,
              }}
            >
              {notification.source && <span>{notification.source}</span>}
              <span>{new Date(notification.createdAt).toLocaleTimeString('zh-CN', { hour12: false })}</span>
            </Box>
          </Box>
        )}
      </Box>
    </Box>
  );
}

/* ---------- 主容器：悬浮 + 可拖拽 ---------- */
export default function NotificationBar({
  widthRatio = 1 / 3,
  minWidth = 360,
  maxWidth = 520,
  gap = 10,
  visibleCount = 4,
}: NotificationBarProps) {
  const notifications = useNotificationStore((s) => s.notifications);
  const dismiss = useNotificationStore((s) => s.dismiss);
  const clear = useNotificationStore((s) => s.clear);

  // 视口宽度
  const [viewportWidth, setViewportWidth] = useState<number>(() =>
    typeof window !== 'undefined' ? window.innerWidth : maxWidth,
  );
  useEffect(() => {
    if (typeof window === 'undefined') return undefined;
    const onResize = () => setViewportWidth(window.innerWidth);
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, []);

  // 读取持久化位置
  const [storedPos, setStoredPos] = useState<Position | null>(() => {
    if (typeof window === 'undefined') return null;
    try {
      const raw = localStorage.getItem(POSITION_STORAGE_KEY);
      if (!raw) return null;
      const parsed = JSON.parse(raw);
      if (
        parsed && typeof parsed.x === 'number' && typeof parsed.y === 'number'
      ) {
        return parsed as Position;
      }
    } catch {
      // 忽略
    }
    return null;
  });

  // 默认位置：顶部居中（Header 下沿）
  const getDefaultPos = useCallback((): Position => {
    if (typeof window === 'undefined') return { x: 0, y: LAYOUT.headerHeight + 6 };
    const w = Math.min(Math.max(window.innerWidth * widthRatio, minWidth), maxWidth);
    return { x: Math.max(8, (window.innerWidth - w) / 2), y: LAYOUT.headerHeight + 6 };
  }, [widthRatio, minWidth, maxWidth]);

  const initialPos = storedPos ?? getDefaultPos();
  const { position, isDragging, dragHandleProps, reset } = useDraggable({
    initial: initialPos,
    onPersist: (p) => {
      try {
        localStorage.setItem(POSITION_STORAGE_KEY, JSON.stringify(p));
      } catch {
        // ignore
      }
    },
    edgePadding: 8,
  });

  const handleResetPosition = useCallback(() => {
    const def = getDefaultPos();
    reset(def);
    setStoredPos(null);
    try {
      localStorage.removeItem(POSITION_STORAGE_KEY);
    } catch {
      // ignore
    }
  }, [getDefaultPos, reset]);

  // 限流
  const visible = notifications.slice(0, visibleCount);

  const containerMax = Math.min(
    Math.max(viewportWidth * widthRatio, minWidth),
    maxWidth,
  );
  const currentWidth = Math.max(180, containerMax - 60);
  const olderWidth = Math.max(
    140,
    (containerMax - currentWidth - gap * (visibleCount - 1)) / Math.max(1, visibleCount - 1),
  );

  if (visible.length === 0) return null;

  return (
    <Box
      sx={{
        position: 'fixed',
        top: 0,
        left: 0,
        transform: `translate(${position.x}px, ${position.y}px)`,
        zIndex: 9999,
        display: 'flex',
        flexDirection: 'column',
        gap: 0.5,
        pointerEvents: 'none',
        maxWidth: containerMax,
        // 拖拽时整体浮起
        transition: isDragging ? 'none' : 'box-shadow 0.2s',
        boxShadow: isDragging
          ? '0 12px 40px rgba(0,0,0,0.5), 0 0 0 2px rgba(88,166,255,0.4)'
          : 'none',
        borderRadius: 1.5,
      }}
    >
      {/* 顶部工具栏：拖拽手柄 + 标题 + 操作 */}
      <Box
        {...dragHandleProps}
        sx={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 1,
          px: 1,
          py: 0.4,
          bgcolor: 'rgba(13,17,23,0.85)',
          backdropFilter: 'blur(6px)',
          border: `1px solid ${COLORS.borderColor}`,
          borderRadius: 1.25,
          pointerEvents: 'auto',
          userSelect: 'none',
          fontSize: 11,
          color: COLORS.textMuted,
          transition: 'color 0.2s, border-color 0.2s',
          '&:hover': {
            color: COLORS.textSecondary,
            borderColor: COLORS.accentPrimary,
          },
        }}
      >
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.75 }}>
          {/* 拖拽手柄图标 */}
          <Box
            component="span"
            sx={{
              fontSize: 12,
              lineHeight: 1,
              letterSpacing: '-2px',
              opacity: 0.7,
            }}
          >
            ⋮⋮
          </Box>
          <span>通知时间线 · {visible.length} 条</span>
        </Box>

        <Stack direction="row" spacing={0.25} sx={{ pointerEvents: 'auto' }}>
          <Tooltip title="恢复默认位置">
            <IconButton
              size="small"
              onClick={(e) => {
                e.stopPropagation();
                handleResetPosition();
              }}
              onMouseDown={(e) => e.stopPropagation()}
              sx={{ color: 'inherit', p: 0.25 }}
            >
              <Box component="span" sx={{ fontSize: 11, lineHeight: 1 }}>↺</Box>
            </IconButton>
          </Tooltip>
          {notifications.length > 0 && (
            <Tooltip title="清空所有">
              <IconButton
                size="small"
                onClick={(e) => {
                  e.stopPropagation();
                  clear();
                }}
                onMouseDown={(e) => e.stopPropagation()}
                sx={{ color: 'inherit', p: 0.25 }}
              >
                <Box component="span" sx={{ fontSize: 11, lineHeight: 1 }}>🗑</Box>
              </IconButton>
            </Tooltip>
          )}
        </Stack>
      </Box>

      {/* 卡片行 */}
      <Box
        sx={{
          display: 'flex',
          flexDirection: 'row',
          alignItems: 'flex-start',
          gap: `${gap}px`,
          pointerEvents: 'none', // 容器不拦截，子项再开
        }}
      >
        {visible.map((n, i) => (
          <NotificationCard
            key={n.id}
            notification={n}
            onDismiss={dismiss}
            slotIndex={i}
            cardWidth={i === 0 ? currentWidth : olderWidth}
          />
        ))}
      </Box>
    </Box>
  );
}
