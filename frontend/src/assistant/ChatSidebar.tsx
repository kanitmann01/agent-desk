import { useState, type FormEvent } from 'react';
import { chatTitle, type AssistantChat } from './types';

interface ChatSidebarProps {
  chats: AssistantChat[];
  activeChat: number | null;
  open: boolean;
  busy: boolean;
  error: string;
  onClose: () => void;
  onNew: () => void;
  onSelect: (id: number) => void;
  onRename: (id: number, title: string) => Promise<void>;
  onDelete: (id: number) => Promise<void>;
}

/** The sidebar heading that owns a chat's current recency bucket. */
function recencyGroup(chat: AssistantChat): string {
  const age = Date.now() - chat.updatedTs * 1000;
  if (age < 86_400_000) return 'Today';
  if (age < 7 * 86_400_000) return 'Previous 7 days';
  return 'Older';
}

/** Group without reordering, so the server's recency order survives every heading. */
function grouped(chats: AssistantChat[]): Array<[string, AssistantChat[]]> {
  const groups = new Map<string, AssistantChat[]>();
  for (const chat of chats) {
    const name = recencyGroup(chat);
    groups.set(name, [...(groups.get(name) ?? []), chat]);
  }
  return [...groups];
}

/** The recency-ordered chat list and its row actions, desktop rail or phone drawer. */
export default function ChatSidebar({
  chats, activeChat, open, busy, error, onClose, onNew, onSelect, onRename, onDelete,
}: ChatSidebarProps) {
  const [renaming, setRenaming] = useState<number | null>(null);
  const [title, setTitle] = useState('');
  const [deleting, setDeleting] = useState<number | null>(null);

  /** Open one row's inline title editor with its current name. */
  function startRename(chat: AssistantChat) {
    setRenaming(chat.id);
    setTitle(chatTitle(chat));
    setDeleting(null);
  }

  /** Save a non-empty title, keeping the editor open when the server refuses. */
  async function saveRename(event: FormEvent, id: number) {
    event.preventDefault();
    if (!title.trim()) return;
    try {
      await onRename(id, title);
      setRenaming(null);
    } catch {
      // The surface keeps the inline editor and typed title for a retry.
    }
  }

  return (
    <aside
      id="assistant-sidebar"
      className={`assistant-sidebar${open ? ' is-open' : ''}`}
      aria-label="Chats"
      role={open ? 'dialog' : 'complementary'}
      aria-modal={open ? true : undefined}
    >
      <div className="assistant-sidebar-head">
        <h2>Chats</h2>
        <button type="button" className="assistant-icon-btn assistant-drawer-close" onClick={onClose} aria-label="Close chats">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
            <path d="m6 6 12 12M18 6 6 18" />
          </svg>
        </button>
      </div>
      <button type="button" className="btn btn-primary assistant-new-chat" onClick={onNew} disabled={busy}>
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
          <path d="M12 5v14M5 12h14" />
        </svg>
        New chat
      </button>
      {error && <p className="assistant-row-error" role="alert">{error}</p>}
      <div className="assistant-chat-scroll">
        {grouped(chats).map(([label, rows]) => (
          <section className="assistant-chat-group" key={label} aria-label={label}>
            <h3>{label}</h3>
            <ul>
              {rows.map((chat) => {
                const name = chatTitle(chat);
                const active = chat.id === activeChat;
                return (
                  <li key={chat.id} className={active ? 'is-active' : ''}>
                    {renaming === chat.id ? (
                      <form className="assistant-rename" onSubmit={(event) => void saveRename(event, chat.id)}>
                        <input
                          type="text"
                          value={title}
                          onChange={(event) => setTitle(event.target.value)}
                          aria-label={`New title for ${name}`}
                          maxLength={60}
                          autoFocus
                        />
                        <div>
                          <button type="submit" className="btn btn-primary btn-sm" disabled={!title.trim() || busy}>Save title</button>
                          <button type="button" className="btn btn-secondary btn-sm" onClick={() => setRenaming(null)}>Cancel</button>
                        </div>
                      </form>
                    ) : (
                      <>
                        <button
                          type="button"
                          className="assistant-chat-open"
                          aria-label={name}
                          onClick={() => onSelect(chat.id)}
                          aria-current={active ? 'page' : undefined}
                          disabled={busy}
                        >
                          <span>{name}</span>
                          <small>{new Date(chat.updatedTs * 1000).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}</small>
                        </button>
                        <div className="assistant-chat-actions">
                          <button type="button" className="assistant-icon-btn" onClick={() => startRename(chat)} aria-label={`Rename ${name}`} disabled={busy}>
                            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true">
                              <path d="m15 5 4 4M4 20l4.5-1 11-11a2.8 2.8 0 0 0-4-4l-11 11L4 20Z" />
                            </svg>
                          </button>
                          <button type="button" className="assistant-icon-btn" onClick={() => { setDeleting(chat.id); setRenaming(null); }} aria-label={`Delete ${name}`} disabled={busy}>
                            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true">
                              <path d="M4 7h16M9 7V4h6v3M7 7l1 13h8l1-13M10 11v5M14 11v5" />
                            </svg>
                          </button>
                        </div>
                        {deleting === chat.id && (
                          <div className="assistant-delete-confirm" role="alert">
                            <p>Delete this chat and its turns?</p>
                            <div>
                              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setDeleting(null)}>Cancel</button>
                              <button type="button" className="btn btn-primary btn-sm" onClick={() => { setDeleting(null); void onDelete(chat.id); }}>Confirm delete {name}</button>
                            </div>
                          </div>
                        )}
                      </>
                    )}
                  </li>
                );
              })}
            </ul>
          </section>
        ))}
      </div>
    </aside>
  );
}
