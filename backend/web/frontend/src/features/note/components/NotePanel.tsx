/**
 * NotePanel - User notes editor with split layout.
 * Left: note list with create/delete. Right: editor with auto-save.
 * Notes are filtered by current stock code and persisted via localStorage.
 */

import { useState, useEffect, useRef, useCallback } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import TextField from '@mui/material/TextField';
import Button from '@mui/material/Button';
import IconButton from '@mui/material/IconButton';
import Chip from '@mui/material/Chip';
import Dialog from '@mui/material/Dialog';
import DialogTitle from '@mui/material/DialogTitle';
import DialogContent from '@mui/material/DialogContent';
import DialogActions from '@mui/material/DialogActions';
import Skeleton from '@mui/material/Skeleton';
import AddIcon from '@mui/icons-material/Add';
import DeleteIcon from '@mui/icons-material/Delete';
import EditIcon from '@mui/icons-material/Edit';
import { COLORS } from '@/config/constants';
import { useNoteStore } from '@/stores/useNoteStore';
import { useStockStore } from '@/stores/useStockStore';
import { noteStorage } from '@/lib/storage/noteStorage';
import type { Note } from '@/types/note';

/**
 * Format a date relative to now, in Chinese.
 */
function relativeTime(isoStr: string): string {
  const now = Date.now();
  const then = new Date(isoStr).getTime();
  const diffMs = now - then;
  const diffMin = Math.floor(diffMs / 60_000);
  const diffHour = Math.floor(diffMs / 3_600_000);
  const diffDay = Math.floor(diffMs / 86_400_000);

  if (diffMin < 1) return '刚刚';
  if (diffMin < 60) return `${diffMin} 分钟前`;
  if (diffHour < 24) return `${diffHour} 小时前`;
  if (diffDay < 30) return `${diffDay} 天前`;
  return new Date(isoStr).toLocaleDateString('zh-CN');
}

export default function NotePanel() {
  const currentStock = useStockStore((s) => s.currentStock);
  const notes = useNoteStore((s) => s.notes);
  const selectedNoteId = useNoteStore((s) => s.selectedNoteId);
  const setSelectedNoteId = useNoteStore((s) => s.setSelectedNoteId);
  const addNote = useNoteStore((s) => s.addNote);
  const updateNote = useNoteStore((s) => s.updateNote);
  const removeNote = useNoteStore((s) => s.removeNote);
  const notesLoading = useNoteStore((s) => s.notesLoading);

  const [title, setTitle] = useState('');
  const [content, setContent] = useState('');
  const [deleteTarget, setDeleteTarget] = useState<Note | null>(null);
  const [editorDirty, setEditorDirty] = useState(false);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Load notes for current stock on mount
  useEffect(() => {
    if (!currentStock) return;
    const stockNotes = noteStorage.getNotes(currentStock);
    useNoteStore.getState().setNotes(stockNotes);
    setSelectedNoteId(null);
    setTitle('');
    setContent('');
  }, [currentStock, setSelectedNoteId]);

  // Filter notes by current stock
  const stockNotes = notes.filter((n) => n.stock_code === currentStock);
  const selectedNote = stockNotes.find((n) => n.id === selectedNoteId) ?? null;

  // Populate editor when selected note changes
  useEffect(() => {
    if (selectedNote) {
      setTitle(selectedNote.title);
      setContent(selectedNote.content);
    }
    setEditorDirty(false);
  }, [selectedNote?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  /**
   * Debounced auto-save: fires 1 second after last edit.
   */
  const scheduleSave = useCallback(
    (newTitle: string, newContent: string) => {
      setEditorDirty(true);
      if (debounceRef.current) clearTimeout(debounceRef.current);

      debounceRef.current = setTimeout(() => {
        if (!currentStock) return;

        if (selectedNoteId && selectedNote) {
          // Update existing note
          try {
            const updated = noteStorage.updateNote(selectedNoteId, newContent, newTitle);
            updateNote(updated);
            setEditorDirty(false);
          } catch (err) {
            console.error('[NotePanel] Failed to update note:', err);
          }
        }
      }, 1000);
    },
    [currentStock, selectedNoteId, selectedNote, updateNote],
  );

  // Cleanup debounce on unmount
  useEffect(() => {
    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
  }, []);

  const handleCreate = () => {
    if (!currentStock) return;
    const newNote = noteStorage.saveNote({
      stock_code: currentStock,
      title: '新建笔记',
      content: '',
    });
    addNote(newNote);
    setSelectedNoteId(newNote.id);
  };

  const handleDeleteConfirm = () => {
    if (!deleteTarget) return;
    noteStorage.deleteNote(deleteTarget.id);
    removeNote(deleteTarget.id);
    if (selectedNoteId === deleteTarget.id) {
      setSelectedNoteId(null);
      setTitle('');
      setContent('');
    }
    setDeleteTarget(null);
  };

  const handleTitleChange = (value: string) => {
    setTitle(value);
    scheduleSave(value, content);
  };

  const handleContentChange = (value: string) => {
    setContent(value);
    scheduleSave(title, value);
  };

  // Loading state
  if (notesLoading) {
    return (
      <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
        <Typography variant="h6" sx={{ fontSize: 14, fontWeight: 600 }}>
          笔记
        </Typography>
        <Skeleton variant="rectangular" height={48} />
        <Skeleton variant="rectangular" height={48} />
        <Skeleton variant="rectangular" height={200} />
      </Box>
    );
  }

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5, height: '100%' }}>
      {/* Header */}
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <Typography variant="h6" sx={{ fontSize: 14, fontWeight: 600 }}>
          笔记
        </Typography>
        <Button
          size="small"
          startIcon={<AddIcon sx={{ fontSize: 16 }} />}
          onClick={handleCreate}
          disabled={!currentStock}
          sx={{ fontSize: 11, textTransform: 'none' }}
        >
          新建
        </Button>
      </Box>

      {/* Note list */}
      <Box
        sx={{
          maxHeight: 160,
          overflowY: 'auto',
          display: 'flex',
          flexDirection: 'column',
          gap: 0.5,
        }}
      >
        {stockNotes.length === 0 ? (
          <Box sx={{ textAlign: 'center', py: 2 }}>
            <Typography variant="body2" sx={{ color: COLORS.textMuted, fontSize: 12 }}>
              暂无笔记，点击新建开始记录
            </Typography>
          </Box>
        ) : (
          stockNotes.map((note) => (
            <Box
              key={note.id}
              onClick={() => setSelectedNoteId(note.id)}
              sx={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                p: 1,
                borderRadius: 1,
                cursor: 'pointer',
                bgcolor: selectedNoteId === note.id ? `${COLORS.accentPrimary}18` : COLORS.bgCard,
                border: `1px solid ${selectedNoteId === note.id ? COLORS.accentPrimary : COLORS.borderColor}`,
                '&:hover': { borderColor: COLORS.accentPrimary },
                transition: 'all 0.15s',
              }}
            >
              <Box sx={{ flex: 1, minWidth: 0 }}>
                <Typography
                  sx={{
                    fontSize: 12,
                    fontWeight: 500,
                    color: COLORS.textPrimary,
                    overflow: 'hidden',
                    textOverflow: 'ellipsis',
                    whiteSpace: 'nowrap',
                  }}
                >
                  {note.title}
                </Typography>
                <Typography sx={{ fontSize: 10, color: COLORS.textMuted, mt: 0.25 }}>
                  {relativeTime(note.updated_at)}
                </Typography>
              </Box>
              <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5, ml: 1 }}>
                <IconButton
                  size="small"
                  onClick={(e) => {
                    e.stopPropagation();
                    setSelectedNoteId(note.id);
                  }}
                  sx={{ color: COLORS.textMuted, p: 0.5 }}
                >
                  <EditIcon sx={{ fontSize: 14 }} />
                </IconButton>
                <IconButton
                  size="small"
                  onClick={(e) => {
                    e.stopPropagation();
                    setDeleteTarget(note);
                  }}
                  sx={{ color: COLORS.colorUp, p: 0.5 }}
                >
                  <DeleteIcon sx={{ fontSize: 14 }} />
                </IconButton>
              </Box>
            </Box>
          ))
        )}
      </Box>

      {/* Editor */}
      {selectedNote ? (
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1, flex: 1 }}>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
            <TextField
              fullWidth
              size="small"
              value={title}
              onChange={(e) => handleTitleChange(e.target.value)}
              placeholder="笔记标题"
              sx={{
                '& .MuiOutlinedInput-root': {
                  bgcolor: COLORS.bgCard,
                  fontSize: 12,
                  '& fieldset': { borderColor: COLORS.borderColor },
                },
              }}
            />
            {editorDirty && (
              <Chip
                label="未保存"
                size="small"
                sx={{
                  height: 20,
                  fontSize: 9,
                  bgcolor: `${COLORS.accentPrimary}22`,
                  color: COLORS.accentPrimary,
                }}
              />
            )}
          </Box>
          <TextField
            fullWidth
            multiline
            minRows={4}
            maxRows={10}
            value={content}
            onChange={(e) => handleContentChange(e.target.value)}
            placeholder="在此输入笔记内容..."
            sx={{
              '& .MuiOutlinedInput-root': {
                bgcolor: COLORS.bgCard,
                fontSize: 12,
                '& fieldset': { borderColor: COLORS.borderColor },
              },
            }}
          />
          <Typography sx={{ fontSize: 10, color: COLORS.textMuted, textAlign: 'right' }}>
            {editorDirty ? '编辑停止后自动保存' : '已保存'}
          </Typography>
        </Box>
      ) : (
        <Box sx={{ textAlign: 'center', py: 2 }}>
          <Typography variant="body2" sx={{ color: COLORS.textMuted, fontSize: 12 }}>
            {stockNotes.length === 0 ? '点击"新建"开始记录' : '选择一条笔记进行编辑'}
          </Typography>
        </Box>
      )}

      {/* Delete confirmation dialog */}
      <Dialog
        open={deleteTarget !== null}
        onClose={() => setDeleteTarget(null)}
        PaperProps={{
          sx: {
            bgcolor: COLORS.bgSecondary,
            border: `1px solid ${COLORS.borderColor}`,
            borderRadius: 2,
          },
        }}
      >
        <DialogTitle sx={{ fontSize: 14, fontWeight: 600, pb: 0 }}>
          确认删除笔记
        </DialogTitle>
        <DialogContent sx={{ pt: 2 }}>
          <Typography sx={{ fontSize: 12, color: COLORS.textSecondary }}>
            确定要删除笔记「{deleteTarget?.title}」吗？此操作不可撤销。
          </Typography>
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2.5, gap: 1 }}>
          <Button
            onClick={() => setDeleteTarget(null)}
            size="small"
            sx={{ fontSize: 11, textTransform: 'none' }}
          >
            取消
          </Button>
          <Button
            onClick={handleDeleteConfirm}
            size="small"
            color="error"
            variant="contained"
            sx={{ fontSize: 11, textTransform: 'none' }}
          >
            确认删除
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}
