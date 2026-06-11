/**
 * Note storage service.
 * Uses localStorage for persistence (key: "user_notes").
 * All CRUD operations are synchronous since they operate on localStorage.
 */

import type { Note } from '@/types/note';

const STORAGE_KEY = 'user_notes';

/** Generate a simple unique ID */
function generateId(): string {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) {
    return crypto.randomUUID();
  }
  // Fallback for environments without crypto.randomUUID
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

/** Read all notes from localStorage */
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

/** Write notes array to localStorage */
function writeNotes(notes: Note[]): void {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(notes));
  } catch (err) {
    console.error('[noteService] Failed to write notes to localStorage:', err);
  }
}

export const noteService = {
  /**
   * Get all notes, optionally filtered by stock code.
   * Results are sorted by `updated_at` descending (newest first).
   * @param stockCode Optional stock code to filter by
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
   * Get notes with time_key (notes attached to K-line dates).
   * @param stockCode Stock code to filter by
   */
  getNotesWithTime(stockCode: string): Note[] {
    const notes = readNotes();
    return notes.filter((n) => n.stock_code === stockCode && n.time_key);
  },

  /**
   * Save a new note. Generates id, created_at, updated_at automatically.
   * @param note Note without id and timestamps
   * @returns The saved Note with generated fields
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
   * Update an existing note's content and optionally title/time_key.
   * @param id Note ID
   * @param content New markdown content
   * @param title Optional new title
   * @param timeKey Optional K-line date to attach this note to
   * @returns The updated Note
   * @throws Error if note not found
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

    if (title !== undefined) {
      updated.title = title;
    }

    if (timeKey !== undefined) {
      updated.time_key = timeKey;
    }

    notes[index] = updated;
    writeNotes(notes);

    return updated;
  },

  /**
   * Delete a note by ID.
   * @param id Note ID
   */
  deleteNote(id: string): void {
    const notes = readNotes();
    const filtered = notes.filter((n) => n.id !== id);
    writeNotes(filtered);
  },

  /**
   * Get a single note by ID.
   * @param id Note ID
   * @returns Note or undefined if not found
   */
  getNoteById(id: string): Note | undefined {
    const notes = readNotes();
    return notes.find((n) => n.id === id);
  },
};

export default noteService;
