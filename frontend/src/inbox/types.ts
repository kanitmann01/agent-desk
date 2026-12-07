// The Inbox surface's read document (037-7): the waiting and dismissed
// cards through the store's own serializer, the sample-data flag and the
// badge counts. The shapes mirror GET /inbox JSON exactly; the page
// renders from them and never re-derives a card field.

/** One inbox card, as Card.to_json promises it by name. */
export interface InboxCard {
  id: string;
  kind: string;
  origin: string;
  title: string;
  body: string;
  actionLabel: string;
  status: string;
  createdTs: number;
  createdIso: string;
  windowHours: number | null;
  expired: boolean;
  notified: boolean;
  dismissedDays: number;
  draft: string;
  snoozedUntil: number | null;
  meta: Record<string, unknown>;
}

/** The three counts the badge and the page share. */
export interface InboxCounts {
  waiting: number;
  notified: number;
  dismissed: number;
}

/** GET /inbox as one document. */
export interface InboxDocument {
  waiting: InboxCard[];
  dismissed: InboxCard[];
  sampleData: boolean;
  counts: InboxCounts;
}

/** A notice an action left on the page. */
export interface InboxNotice {
  text: string;
  kind: 'status' | 'alert';
  /** The recovery link a refused action names, when it names one. */
  href?: string;
  label?: string;
}
