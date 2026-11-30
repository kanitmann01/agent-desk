import { useCallback, useEffect, useState } from 'react';

/** The assistant keeps the existing ?chat=<id> deep-link contract. */
export function assistantChatFromLocation(location: string): number | null {
  const queryAt = location.indexOf('?');
  const query = (queryAt >= 0 ? location.slice(queryAt + 1) : '').split('#', 1)[0];
  const raw = new URLSearchParams(query).get('chat');
  if (!raw || !/^\d+$/.test(raw)) return null;
  const id = Number(raw);
  return Number.isSafeInteger(id) && id > 0 ? id : null;
}

/** The one supported assistant deep-link shape, with no id for the server's recent chat. */
export function assistantPath(chat: number | null): string {
  return chat === null ? '/assistant' : `/assistant?chat=${chat}`;
}

/** The prepared question carried by a Prep in Assistant link. */
export function assistantQuestionFromLocation(location: string): string {
  const queryAt = location.indexOf('?');
  const query = (queryAt >= 0 ? location.slice(queryAt + 1) : '').split('#', 1)[0];
  return new URLSearchParams(query).get('question')?.slice(0, 4000) ?? '';
}

/** The path and query that identify the current assistant chat. */
function currentLocation(): string {
  return window.location.pathname + window.location.search;
}

/** Client-side history for chat deep links, including Back and Forward. */
export function useAssistantRouter() {
  const [location, setLocation] = useState(currentLocation);
  useEffect(() => {
    /** Re-read the address after a browser Back or Forward action. */
    const onPop = () => setLocation(currentLocation());
    window.addEventListener('popstate', onPop);
    return () => window.removeEventListener('popstate', onPop);
  }, []);
  const navigate = useCallback((chat: number | null, replace = false) => {
    const target = assistantPath(chat);
    if (target === currentLocation()) return;
    if (replace) window.history.replaceState({}, '', target);
    else window.history.pushState({}, '', target);
    setLocation(target);
  }, []);
  return { location, activeChat: assistantChatFromLocation(location), preparedQuestion: assistantQuestionFromLocation(location), navigate };
}
