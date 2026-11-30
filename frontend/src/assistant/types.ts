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
  /** The read steps shown before a live answer (038-1, ticket #529). */
  steps?: string[];
  /** The Sources line under an answer, kept with the turn. */
  sources?: string[];
  /** True while this turn is still being streamed into the conversation. */
  streaming?: boolean;
  /** True when the reader stopped the answer before it finished. */
  stopped?: boolean;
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
