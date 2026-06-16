/**
 * Note 本地存储 (localStorage)
 *
 * 把 noteService 的 localStorage CRUD 逻辑抽到 lib/storage 层。
 * 纯函数 + 静态方法，不依赖 React、不依赖 API 客户端。
 */
import type { Note } from '@/types/note';

const STORAGE_KEY = 'user_notes';

/** 生成一个简单唯一 ID */
function generateId(): string {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) {
    return crypto.randomUUID();
  }
  // 兼容没有 crypto.randomUUID 的环境
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

/** 从 localStorage 读取所有笔记 */
function readNotes(): Note[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed;
  } catch {
    return [];
  }
}

/** 写入所有笔记到 localStorage */
function writeNotes(notes: Note[]): void {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(notes));
  } catch (err) {
    console.error('[noteStorage] Failed to write notes to localStorage:', err);
  }
}

export const noteStorage = {
  /**
   * 读取所有笔记，可按股票代码过滤；按 updated_at 降序排序（最新在前）。
   */
  getNotes(stockCode?: string): Note[] {
    const notes = readNotes();
    const filtered = stockCode ? notes.filter((n) => n.stock_code === stockCode) : notes;
    return [...filtered].sort((a, b) => {
      const ta = new Date(a.updated_at).getTime();
      const tb = new Date(b.updated_at).getTime();
      return tb - ta;
    });
  },

  /**
   * 读取某股票的、绑定到 K线日期的笔记（time_key 非空）。
   */
  getNotesWithTime(stockCode: string): Note[] {
    const notes = readNotes();
    return notes.filter((n) => n.stock_code === stockCode && n.time_key);
  },

  /**
   * 新建笔记。自动生成 id / created_at / updated_at。
   */
  saveNote(note: Omit<Note, 'id' | 'created_at' | 'updated_at'>): Note {
    const now = new Date().toISOString();
    const newNote: Note = {
      id: generateId(),
      stock_code: note.stock_code,
      content: note.content,
      title: note.title,
      created_at: now,
      updated_at: now,
      time_key: note.time_key,
    };
    const notes = readNotes();
    notes.unshift(newNote);
    writeNotes(notes);
    return newNote;
  },

  /**
   * 更新笔记内容/标题/时间键。
   * @throws Error 当笔记不存在时
   */
  updateNote(id: string, content: string, title?: string, timeKey?: string): Note {
    const notes = readNotes();
    const index = notes.findIndex((n) => n.id === id);
    if (index === -1) {
      throw new Error(`笔记未找到: ${id}`);
    }
    const updated: Note = {
      ...notes[index],
      content,
      updated_at: new Date().toISOString(),
    };
    if (title !== undefined) updated.title = title;
    if (timeKey !== undefined) updated.time_key = timeKey;
    notes[index] = updated;
    writeNotes(notes);
    return updated;
  },

  /** 按 ID 删除笔记 */
  deleteNote(id: string): void {
    const notes = readNotes();
    const filtered = notes.filter((n) => n.id !== id);
    writeNotes(filtered);
  },

  /** 按 ID 读取单条笔记 */
  getNoteById(id: string): Note | undefined {
    const notes = readNotes();
    return notes.find((n) => n.id === id);
  },
};

export default noteStorage;
