export interface AssistantChat {
  id: number;
  title: string;
  createdTs: number;
  updatedTs: number;
}

export interface AssistantTurn {
  ts: number;
  role: 'user' | 'assistant';
  text: string;
  optimistic?: boolean;
  /** The recalled fact texts an assistant answer drew on, when it drew on any. */
  used?: string[];
}

export interface AssistantDocument {
  chats: AssistantChat[];
  activeChat: number | null;
  active: number | null;
  turns: AssistantTurn[];
  aiConnected: boolean;
}

export interface AssistantAnswer {
  status: 'ok' | 'degraded';
  summary: string;
  sources: string[];
  reply: string;
  cause: string;
  chat: number | null;
  title?: string;
  turns: AssistantTurn[];
}

/** The display title for a named chat or an honest untitled fallback. */
export function chatTitle(chat: AssistantChat | undefined): string {
  return chat?.title.trim() || 'New chat';
}
