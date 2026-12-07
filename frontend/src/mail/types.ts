// The Mail surface's read document (037-11): GET /mail as one JSON
// document. Every key is always present, so the page reads one shape
// whether mail is off, unconfigured, broken or watching, and it renders
// the server's own fields instead of re-deriving them.

/** One digest thread: active in the last 24 hours. */
export interface MailDigestRow {
  thread: string;
  count: number;
  lastFrom: string;
  lastTs: number;
}

/** One thread waiting on the user. */
export interface MailFollowUp {
  thread: string;
  messageId: string;
  from: string;
  dateTs: number;
  days: number;
}

/** One message's headers: the body was never read. */
export interface MailMessage {
  id: string;
  inReplyTo: string | null;
  from: string;
  to: string;
  cc: string;
  subject: string;
  dateTs: number;
  thread: string;
  importance: string;
}

/** GET /mail as one document: the page's view and the page state around it. */
export interface MailDocument {
  state: string;
  cause: string;
  folder: string | null;
  messages: MailMessage[];
  unparsedFiles: number;
  digest: MailDigestRow[];
  followUps: MailFollowUp[];
  selfDetection: boolean;
  handled: string[];
  followUpDays: number | null;
  lastSuccessfulReadTs: number | null;
  lastSuccessfulFolder: string | null;
  off: boolean;
  offReason: string;
  notice: string;
  noticeKind: string;
}

/** A notice the page shows: the document's own, or an action's outcome. */
export interface MailNotice {
  text: string;
  kind: 'status' | 'alert';
}
