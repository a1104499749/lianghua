/**
 * Note state store (Zustand + persist).
 * Manages user notes CRUD state, persisted to localStorage.
 */

import { create } from 'zustand';
import { devtools, persist } from 'zustand/middleware';
import type { Note } from '@/types/note';

interface NoteState {
  notes: Note[];
  notesLoading: boolean;
  selectedNoteId: string | null;

  setNotes: (notes: Note[]) => void;
  addNote: (note: Note) => void;
  updateNote: (note: Note) => void;
  removeNote: (id: string) => void;
  setNotesLoading: (loading: boolean) => void;
  setSelectedNoteId: (id: string | null) => void;
}

export const useNoteStore = create<NoteState>()(
  devtools(
    persist(
      (set) => ({
        notes: [],
        notesLoading: false,
        selectedNoteId: null,

        setNotes: (notes) => set({ notes }, false, 'setNotes'),

        addNote: (note) =>
          set((state) => ({ notes: [note, ...state.notes] }), false, 'addNote'),

        updateNote: (note) =>
          set(
            (state) => ({
              notes: state.notes.map((n) => (n.id === note.id ? note : n)),
            }),
            false,
            'updateNote',
          ),

        removeNote: (id) =>
          set(
            (state) => ({
              notes: state.notes.filter((n) => n.id !== id),
              selectedNoteId: state.selectedNoteId === id ? null : state.selectedNoteId,
            }),
            false,
            'removeNote',
          ),

        setNotesLoading: (loading) =>
          set({ notesLoading: loading }, false, 'setNotesLoading'),

        setSelectedNoteId: (id) =>
          set({ selectedNoteId: id }, false, 'setSelectedNoteId'),
      }),
      { name: 'NoteStore' },
    ),
    { name: 'NoteStore' },
  ),
);
