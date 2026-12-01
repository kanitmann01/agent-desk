import { useCallback, useEffect, useId, useRef, useState } from 'react';
import { getJson, postJson, SESSION_EXPIRED_MESSAGE, SESSION_EXPIRED_TITLE } from '../api';
import { useFaceWait } from '../face/useFaceWait';
import { AGENT_NAME } from '../face/name';
import Button from '../components/Button';
import Shell from '../shell/Shell';
import ChatSidebar from './ChatSidebar';
import Composer from './Composer';
import Conversation from './Conversation';
import { assistantPath, useAssistantRouter } from './router';
import {
  chatTitle,
  type AssistantAnswer,
  type AssistantChat,
  type AssistantDocument,
  type AssistantTurn,
  type SourceFact,
} from './types';
import { UNANSWERED_MARKER, isUnansweredTurn } from './markers';

interface AskError {
  message: string;
  retryText: string;
}

/** One event of the ask's NDJSON stream (038-1, ticket #529). */
type AskEvent =
  | { type: 'step'; text: string }
  | { type: 'delta'; text: string }
  | { type: 'sources'; sources: string[]; sourceFacts?: SourceFact[] }
  | ({ type: 'done' } & AssistantAnswer);

/** The assistant SPA: one read document, client-side chat history, existing POST mutations. */
export default function AssistantApp() {
  const { activeChat: requestedChat, preparedQuestion, navigate } = useAssistantRouter();
  const [data, setData] = useState<AssistantDocument | null>(null);
  const [loadError, setLoadError] = useState('');
  const [expired, setExpired] = useState(false);
  const [actionError, setActionError] = useState('');
  const [askError, setAskError] = useState<AskError | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [draft, setDraft] = useState(preparedQuestion);
  const [sending, setSending] = useState(false);
  const [mutating, setMutating] = useState(false);
  const [loading, setLoading] = useState(false);
  const [focusToken, setFocusToken] = useState(0);
  const [reload, setReload] = useState(0);
  const readNumber = useRef(0);
  const activeRef = useRef<number | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const readerRef = useRef<ReadableStreamDefaultReader<Uint8Array> | null>(null);
  const stoppedRef = useRef(false);
  const streamGeneration = useRef(0);
  activeRef.current = data?.activeChat ?? null;
  const working = sending || mutating || loading;
  const mutationWaitId = useId();
  useFaceWait(mutationWaitId, {
    active: mutating,
    delayMs: 0,
    label: 'Updating chats',
    mood: 'thinking',
    failed: Boolean(actionError),
  });

  const load = useCallback(async () => {
    const read = ++readNumber.current;
    setLoading(true);
    setLoadError('');
    setExpired(false);
    try {
      const result = await getJson(assistantPath(requestedChat));
      if (read !== readNumber.current) return;
      if (result.status === 401) {
        setExpired(true);
        setLoadError(SESSION_EXPIRED_MESSAGE);
        return;
      }
      if (!result.ok || !Array.isArray((result.data as AssistantDocument).chats)) {
        setLoadError(`${AGENT_NAME} could not read its chats. Try again.`);
        return;
      }
      setData(result.data as AssistantDocument);
    } catch {
      if (read === readNumber.current) setLoadError(`${AGENT_NAME} could not reach its server. Try again.`);
    } finally {
      if (read === readNumber.current) setLoading(false);
    }
  }, [requestedChat]);

  useEffect(() => {
    if (requestedChat !== null && data?.activeChat === requestedChat) return;
    void load();
  }, [load, reload, requestedChat]);

  useEffect(() => {
    if (preparedQuestion) setDraft(preparedQuestion);
  }, [preparedQuestion]);

  useEffect(() => {
    if (!drawerOpen) return undefined;
    /** Escape closes the phone drawer without touching the current chat. */
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setDrawerOpen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [drawerOpen]);

  /** Move to a chat through history and confirm it through the existing select route. */
  function selectChat(id: number) {
    if (id === data?.activeChat) {
      setDrawerOpen(false);
      return;
    }
    setActionError('');
    setAskError(null);
    navigate(id);
    setDrawerOpen(false);
    void postJson(`/assistant/chats/${id}/select`).then((result) => {
      if (!result.ok) setActionError('That chat could not be selected. Try another chat.');
    }).catch(() => setActionError('That chat could not be selected. Try another chat.'));
  }

  /** Create an empty chat, or reuse the one that has no turns yet. */
  async function newChat() {
    const empty = data?.chats.find((chat) => !chat.title.trim());
    if (empty) {
      if (empty.id === data?.activeChat) {
        setDrawerOpen(false);
        return;
      }
      setDraft('');
      selectChat(empty.id);
      return;
    }
    setMutating(true);
    setActionError('');
    try {
      const result = await postJson('/assistant/new');
      if (!result.ok) throw new Error('new chat failed');
      const chat = result.data as AssistantChat;
      setData((current) => current ? {
        ...current,
        chats: [chat, ...current.chats.filter((row) => row.id !== chat.id)],
        activeChat: chat.id,
        active: chat.id,
        turns: [],
      } : current);
      setAskError(null);
      setDraft('');
      navigate(chat.id);
      setDrawerOpen(false);
    } catch {
      setActionError('A new chat could not be created. Try again.');
    } finally {
      setMutating(false);
    }
  }

  /** Rename through the existing JSON mutation and update the visible row. */
  async function renameChat(id: number, title: string) {
    setMutating(true);
    setActionError('');
    try {
      const result = await postJson(`/assistant/chats/${id}/rename`, { title });
      if (!result.ok) throw new Error('rename failed');
      const renamed = result.data as AssistantChat;
      setData((current) => current ? {
        ...current,
        chats: current.chats.map((chat) => chat.id === id ? renamed : chat),
      } : current);
    } catch {
      setActionError('The chat could not be renamed. Its old name is unchanged.');
      throw new Error('rename failed');
    } finally {
      setMutating(false);
    }
  }

  /** Delete through the existing route, then open the next remaining chat. */
  async function deleteChat(id: number) {
    setMutating(true);
    setActionError('');
    try {
      const result = await postJson(`/assistant/chats/${id}/delete`);
      if (!result.ok) throw new Error('delete failed');
      const remaining = (data?.chats ?? []).filter((chat) => chat.id !== id);
      setData((current) => current ? { ...current, chats: remaining } : current);
      if (data?.activeChat === id) navigate(remaining[0]?.id ?? null);
    } catch {
      setActionError('The chat could not be deleted. It is still here.');
    } finally {
      setMutating(false);
    }
  }

  /** Replace the live (streaming) turn in place, leaving the rest alone. */
  function updateStreaming(mutate: (turn: AssistantTurn) => AssistantTurn) {
    setData((current) => {
      if (!current) return current;
      const index = current.turns.findIndex((turn) => turn.streaming);
      if (index < 0) return current;
      const turns = current.turns.slice();
      turns[index] = mutate(turns[index]);
      return { ...current, turns };
    });
  }

  /** Keep the server's turns when an answer finishes, or say why it did not. */
  function applyAnswer(answer: AssistantAnswer, target: number, question: string) {
    if (activeRef.current !== target) return;
    const received = answer.turns?.length ? answer.turns : [
      { ts: Date.now() / 1000, role: 'user' as const, text: question },
      {
        ts: Date.now() / 1000 + 1,
        role: 'assistant' as const,
        text: answer.reply || `${UNANSWERED_MARKER} ${answer.cause}`,
        sources: answer.sources,
        sourceFacts: answer.sourceFacts,
      },
    ];
    const turns = received.filter((turn) => !isUnansweredTurn(turn));
    setData((current) => current ? {
      ...current,
      turns,
      chats: current.chats.map((chat) => chat.id === target ? {
        ...chat,
        title: answer.title || chat.title || question.replace(/\s+/g, ' ').slice(0, 60),
      } : chat),
    } : current);
    if (answer.status === 'degraded') {
      setAskError({
        message: `The AI could not answer: ${answer.cause || 'the endpoint is unavailable'}. Your question is kept above.`,
        retryText: question,
      });
    }
  }

  /** Apply one stream event to the live turn; done reconciles the thread. */
  function applyEvent(event: AskEvent, target: number, question: string) {
    if (event.type === 'step') {
      updateStreaming((turn) => ({ ...turn, steps: [...(turn.steps ?? []), event.text] }));
      return;
    }
    if (event.type === 'delta') {
      updateStreaming((turn) => ({ ...turn, text: turn.text + event.text }));
      return;
    }
    if (event.type === 'sources') {
      updateStreaming((turn) => ({
        ...turn,
        sources: event.sources,
        sourceFacts: event.sourceFacts ?? [],
      }));
      return;
    }
    applyAnswer(event, target, question);
  }

  /** Read the NDJSON body line by line, so each step and delta lands as it arrives. */
  async function consume(
    stream: ReadableStream<Uint8Array>, target: number, question: string, generation: number,
  ) {
    const reader = stream.getReader();
    readerRef.current = reader;
    const decoder = new TextDecoder();
    let buffer = '';
    /** True while this stream is still the one the user watches: not replaced by a newer ask, not stopped. */
    const live = () => generation === streamGeneration.current && !stoppedRef.current;
    try {
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let newline = buffer.indexOf('\n');
        while (newline >= 0) {
          const line = buffer.slice(0, newline).trim();
          buffer = buffer.slice(newline + 1);
          newline = buffer.indexOf('\n');
          if (!line || !live()) continue;
          applyEvent(JSON.parse(line) as AskEvent, target, question);
        }
      }
      const tail = buffer.trim();
      if (tail && live()) applyEvent(JSON.parse(tail) as AskEvent, target, question);
    } finally {
      if (readerRef.current === reader) readerRef.current = null;
    }
  }

  /** Stop the live answer: close the request and keep the words that arrived. */
  function stop() {
    if (!sending) return;
    stoppedRef.current = true;
    abortRef.current?.abort();
    readerRef.current?.cancel().catch(() => {});
    setData((current) => current ? {
      ...current,
      turns: current.turns.map((turn) => turn.streaming
        ? { ...turn, streaming: false, stopped: true }
        : turn),
    } : current);
    setSending(false);
  }

  /** Append the question and a live answer turn, then stream the reply in. */
  async function send(raw: string) {
    const text = raw.trim();
    const target = data?.activeChat ?? null;
    if (!text || sending || target === null) return;
    const generation = ++streamGeneration.current;
    stoppedRef.current = false;
    const controller = new AbortController();
    abortRef.current = controller;
    setSending(true);
    setAskError(null);
    setData((current) => current ? {
      ...current,
      turns: [
        ...current.turns.filter((turn) => !turn.optimistic),
        { ts: Date.now() / 1000, role: 'user', text, optimistic: true },
        {
          ts: Date.now() / 1000 + 0.001,
          role: 'assistant',
          text: '',
          streaming: true,
          steps: [],
          sources: [],
        },
      ],
    } : current);
    setDraft('');
    try {
      const response = await fetch('/assistant/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/x-ndjson' },
        body: JSON.stringify({ chat: target, question: text, stream: true }),
        signal: controller.signal,
      });
      if (!response.ok) throw new Error('ask failed');
      const contentType = response.headers?.get?.('content-type') ?? '';
      if (response.body && contentType.includes('application/x-ndjson')) {
        await consume(response.body, target, text, generation);
      } else {
        applyAnswer((await response.json()) as AssistantAnswer, target, text);
      }
    } catch {
      if (generation !== streamGeneration.current) return;
      if (controller.signal.aborted || stoppedRef.current) return;
      setData((current) => current ? {
        ...current,
        turns: current.turns.flatMap((turn) => {
          if (!turn.streaming) return [turn];
          return turn.text ? [{ ...turn, streaming: false }] : [];
        }),
      } : current);
      setAskError({
        message: `The answer did not arrive. Your question is still here: ${text}`,
        retryText: text,
      });
    } finally {
      if (abortRef.current === controller) abortRef.current = null;
      if (generation === streamGeneration.current) setSending(false);
    }
  }

  const active = data?.chats.find((chat) => chat.id === data.activeChat);
  const title = chatTitle(active);

  return (
    <div className="app">
      <a className="skip-link" href="#assistant-main">Skip to main content</a>
      <Shell active="/assistant" />
      <main className="assistant-main" id="assistant-main" tabIndex={-1}>
        {!data || loadError ? (
          <div className="center-card" role={loadError ? 'alert' : 'status'} aria-live="polite">
            <h1>{expired ? SESSION_EXPIRED_TITLE : loadError ? `${AGENT_NAME} did not load` : AGENT_NAME}</h1>
            <p>{loadError || 'Reading your chats...'}</p>
            {loadError && !expired && <Button onClick={() => setReload((value) => value + 1)}>Try again</Button>}
          </div>
        ) : (
          <div className="assistant-surface">
            {drawerOpen && <button type="button" className="assistant-drawer-scrim" aria-label="Close chat drawer" onClick={() => setDrawerOpen(false)} />}
            <ChatSidebar
              chats={data.chats}
              activeChat={data.activeChat}
              open={drawerOpen}
              busy={working}
              error={actionError}
              onClose={() => setDrawerOpen(false)}
              onNew={() => void newChat()}
              onSelect={selectChat}
              onRename={renameChat}
              onDelete={deleteChat}
            />
            <Conversation
              title={title}
              chatId={data.activeChat}
              turns={data.turns}
              sending={sending}
              aiConnected={data.aiConnected}
              disabled={!data.aiConnected || mutating || loading}
              error={askError}
              drawerOpen={drawerOpen}
              onToggleDrawer={() => setDrawerOpen((open) => !open)}
              onRetry={() => { if (askError) void send(askError.retryText); }}
              onStarter={(text) => { setDraft(text); setFocusToken((value) => value + 1); }}
            />
            <Composer
              value={draft}
              busy={sending}
              disabled={!data.aiConnected || mutating || loading}
              focusToken={focusToken}
              onChange={setDraft}
              onSend={() => void send(draft)}
              onStop={stop}
            />
          </div>
        )}
      </main>
    </div>
  );
}
