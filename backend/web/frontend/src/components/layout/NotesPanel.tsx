/**
 * NotesPanel - Wrapper that renders the note management UI for the RightPanel.
 * Delegates to the existing NotePanel feature component.
 */

import NotePanel from '@/features/note/components/NotePanel';

export default function NotesPanel() {
  return <NotePanel />;
}
