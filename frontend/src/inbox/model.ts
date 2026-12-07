// Pure readings of one inbox card, ported from the server page so the two
// surfaces agree about a label, a link and an age. Nothing here invents a
// field: every value comes from Card.to_json.
import type { InboxCard } from './types';

/** The kind's plain-language label, the same map the server page prints. */
const KIND_LABEL: Record<string, string> = {
  suggestion: 'Suggestion',
  skill_proposal: 'Pattern noticed',
  update_consent: 'Update needs your OK',
  brief: 'Before your meeting',
  deck_offer: 'Deck before your meeting',
  feature_request: 'Feature request',
  mail_digest: 'Mail digest',
  mail_follow_up: 'Needs a reply',
  memory_draft: 'Save to memory',
  memory_reflection: 'Save observation',
};

const MAIL_KINDS = new Set(['mail_digest', 'mail_follow_up']);
const MEMORY_KINDS = new Set(['memory_draft', 'memory_reflection']);

/** True for a plain object, the shape meta's nested values take. */
export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

/** A safe same-desk link, or empty for an absent or external one. */
export function localHref(value: unknown): string {
  if (typeof value !== 'string' || !value.startsWith('/')) return '';
  return value.startsWith('//') || value.startsWith('/\\') ? '' : value;
}

/** Python's quote(safe="") for a path segment: encodeURIComponent leaves
 * a few marks Python encodes, so those are escaped too. */
function quoteSegment(value: string): string {
  return encodeURIComponent(value).replace(/[!'()*]/g, (mark) => (
    `%${mark.charCodeAt(0).toString(16).toUpperCase()}`
  ));
}

/** The card's own source: its recommendation page, the mail message, or the desk. */
export function sourceHref(card: InboxCard): string {
  const explicit = localHref(card.meta.sourceHref);
  if (explicit) return explicit;
  if (card.kind === 'mail_follow_up') {
    const messageId = card.meta.messageId;
    if (typeof messageId === 'string' && messageId) {
      return `/mail/${quoteSegment(messageId)}`;
    }
  }
  if (card.kind === 'mail_digest') return '/mail';
  if (MEMORY_KINDS.has(card.kind)) return '/memory';
  if (card.kind === 'brief') return '/walkthrough/calendar';
  const recommendation = isRecord(card.meta.recommendation) ? card.meta.recommendation : {};
  return localHref(recommendation.href) || '/activity';
}

/** The card's primary action: a page link when it has one, else accept. */
export function primaryAction(card: InboxCard): { href: string; label: string } | null {
  const recommendation = isRecord(card.meta.recommendation) ? card.meta.recommendation : {};
  const href = localHref(recommendation.href);
  const label = card.actionLabel
    || (typeof recommendation.actionLabel === 'string' ? recommendation.actionLabel : '')
    || 'Open';
  // A page label opens that page; a skill proposal's label promises
  // acceptance, so it keeps the accept form even with a page to open.
  if (href && card.kind !== 'skill_proposal') return { href, label };
  return null;
}

/** The kind's label, falling back to the raw kind like the server page. */
export function kindLabel(card: InboxCard): string {
  return KIND_LABEL[card.kind] ?? card.kind;
}

/** A seeded or flagged card wears the Sample tag wherever it surfaces. */
export function isSample(card: InboxCard): boolean {
  return card.id.startsWith('sample-') || Boolean(card.meta.sample);
}

/** Whether this card kind renders the reply-draft action. */
export function hasDraftReply(card: InboxCard): boolean {
  return MAIL_KINDS.has(card.kind);
}

/** Whether this card renders the draft editor. */
export function hasDraftEditor(card: InboxCard): boolean {
  return MAIL_KINDS.has(card.kind)
    || MEMORY_KINDS.has(card.kind)
    || isRecord(card.meta.mailDraft);
}

/** The pre-accept preview of a mail draft's words. */
export function draftPreview(card: InboxCard): string {
  return isRecord(card.meta.mailDraft) && card.draft.trim() ? card.draft : '';
}

/** The stored more-info instruction, when the card carries one. */
export function instruction(card: InboxCard): string {
  const value = card.meta.instruction;
  return typeof value === 'string' && value.trim() ? value : '';
}

/** "Waiting since 09:14", with the window's state when it carries one. */
export function ageText(card: InboxCard): string {
  const at = new Date(card.createdTs * 1000);
  const hh = String(at.getHours()).padStart(2, '0');
  const mm = String(at.getMinutes()).padStart(2, '0');
  let text = `Waiting since ${hh}:${mm}`;
  if (card.windowHours !== null && card.expired) text += ', window passed';
  return text;
}

/** The time window's sentence, or empty when the card has none. */
export function windowText(card: InboxCard): string {
  return card.windowHours === null ? '' : `Time window: ${card.windowHours}h.`;
}

/** The dismissed card's recoverability line. */
export function dismissedText(card: InboxCard): string {
  return `dismissed ${Math.round(card.dismissedDays)} days ago, recoverable for 30 days total`;
}
