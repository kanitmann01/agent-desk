// The stored-versus-default count the preferences card's stamp reads.
// The defaults are the store's own (insight/preferences.py), and
// `changed(document)` is exactly this comparison server-side.
const DEFAULTS: Record<string, string | number | string[]> = {
  chart: 'auto',
  replyTone: 'direct',
  replyLength: 'one-line',
  insightDensity: 'normal',
  focusTopics: [],
  prepMinutes: 15,
};

/** How many stored preferences differ from the defaults, the stamp's count. */
export function changedCount(document_: {
  chart?: string;
  replyTone?: string;
  replyLength?: string;
  insightDensity?: string;
  focusTopics?: string[];
  prepMinutes?: number;
}): number {
  let count = 0;
  for (const [key, fallback] of Object.entries(DEFAULTS)) {
    const value = (document_ as Record<string, unknown>)[key];
    if (key === 'focusTopics') {
      const topics = Array.isArray(value) ? value : [];
      if (topics.length !== (fallback as string[]).length) count += 1;
    } else if (String(value ?? '') !== String(fallback)) {
      count += 1;
    }
  }
  return count;
}
