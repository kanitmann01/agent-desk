// The Mail surface in the SPA (037-11, issue #609): the digest, the
// follow-up list, the handled marks, the reply-draft flow, the retest
// action and the off state, all from GET /mail's one document. Actions
// post their existing endpoints and the page re-reads in place; the
// server page stays the no-bundle answer and the JSON document stays
// the contract.
import {
  useCallback, useEffect, useId, useRef, useState, type FormEvent,
} from 'react';
import {
  getJson, postJson, SESSION_EXPIRED_MESSAGE, SESSION_EXPIRED_TITLE,
} from '../api';
import Button from '../components/Button';
import Notice from '../components/Notice';
import { AGENT_NAME } from '../face/name';
import Shell from '../shell/Shell';
import type {
  MailDocument, MailMessage, MailNotice,
} from './types';
import './mail.css';

/** True for the one address this surface owns. */
export function isMailPath(pathname: string): boolean {
  return pathname === '/mail';
}

/** The tab title in the server pages' own "<Page>, <Product>" format. */
function useMailTitle(): void {
  useEffect(() => {
    const previous = document.title;
    document.title = `Mail, ${AGENT_NAME}`;
    return () => {
      document.title = previous;
    };
  }, []);
}

/** The server's header-date words: local `YYYY-MM-DD HH:MM`, or unknown. */
function stamp(dateTs: number | null | undefined): string {
  if (!dateTs) return 'unknown date';
  const at = new Date(dateTs * 1000);
  if (Number.isNaN(at.getTime())) return 'unknown date';
  const pad = (value: number) => String(value).padStart(2, '0');
  return `${at.getFullYear()}-${pad(at.getMonth() + 1)}-${pad(at.getDate())}`
    + ` ${pad(at.getHours())}:${pad(at.getMinutes())}`;
}

/** The server's refusal sentence when it gave one, else ours. */
function refusalText(data: unknown, fallback: string): string {
  const body = (data && typeof data === 'object')
    ? data as Record<string, unknown> : {};
  return String(body.error || body.message || fallback);
}

/** One message: its headers and a draft box for the user's own words. */
function MessageCard({
  message, value, onChange, onSubmit, pending, failed,
}: {
  message: MailMessage;
  value: string;
  onChange: (value: string) => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
  pending: boolean;
  failed: boolean;
}) {
  const draftId = useId();
  return (
    <article className="widget mail-message" id={`message-${encodeURIComponent(message.id)}`}>
      <div className="w-head">
        <span className="mail-thread">{message.thread}</span>
        <span className="stamp">{stamp(message.dateTs)}</span>
      </div>
      <h3>{message.subject}</h3>
      <p className="mail-meta">
        From {message.from} to {message.to}.{' '}
        {message.cc ? <>Cc: {message.cc}.{' '}</> : null}
        <span className="empty">Headers only; the body was never read.</span>
      </p>
      <form className="cardform mail-draft" onSubmit={onSubmit}>
        <label className="empty" htmlFor={draftId}>
          Draft reply (your own words; recipients and subject come from the headers)
        </label>
        <textarea
          id={draftId}
          rows={3}
          placeholder="Type the reply you want to send."
          value={value}
          onChange={(event) => onChange(event.target.value)}
        />
        <Button type="submit" tone="primary" pending={pending} failed={failed}
          pendingLabel="Making the draft...">
          Draft reply
        </Button>
      </form>
    </article>
  );
}

/** The Mail page: the folder status, the digest, the follow-ups, the
 * messages with their drafts, the handled marks, and the off state. */
export default function MailApp() {
  const [doc, setDoc] = useState<MailDocument | null>(null);
  const [loadError, setLoadError] = useState('');
  const [expired, setExpired] = useState(false);
  const [reloadCounter, setReloadCounter] = useState(0);
  const [actionNotice, setActionNotice] = useState<MailNotice | null>(null);
  const [pending, setPending] = useState('');
  const [failedAction, setFailedAction] = useState('');
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const readNumber = useRef(0);

  useMailTitle();

  const reload = useCallback(() => setReloadCounter((value) => value + 1), []);

  // One read of the whole surface. The query travels with it, because a
  // form post's landing /mail?notice=... is where the document names the
  // notice. A failed re-read keeps the last document on screen so a typed
  // draft is never thrown away.
  useEffect(() => {
    const read = ++readNumber.current;
    setLoadError('');
    setExpired(false);
    void (async () => {
      try {
        const result = await getJson(`/mail${window.location.search}`);
        if (read !== readNumber.current) return;
        if (result.status === 401) {
          setExpired(true);
          setLoadError(SESSION_EXPIRED_MESSAGE);
          return;
        }
        if (!result.ok) {
          setLoadError('The mail page could not be read. Try again.');
          return;
        }
        setDoc(result.data as MailDocument);
      } catch {
        if (read === readNumber.current) {
          setLoadError('The page could not reach its own server. Try again.');
        }
      }
    })();
  }, [reloadCounter]);

  const refuse = useCallback((key: string, text: string) => {
    setActionNotice({ text, kind: 'alert' });
    setFailedAction(key);
  }, []);

  const succeed = useCallback((text: string) => {
    setActionNotice({ text, kind: 'status' });
    setFailedAction('');
  }, []);

  /** Re-read the watched folder now, then refresh the document. */
  const retest = useCallback(async () => {
    if (pending) return;
    setPending('retest');
    setActionNotice(null);
    try {
      const result = await postJson('/mail/retest', {});
      if (!result.ok) {
        refuse('retest', refusalText(
          result.data, 'The folder could not be read. Try again.'));
        return;
      }
      succeed('The folder was read again.');
      reload();
    } catch {
      refuse('retest', 'The page could not reach its own server. '
        + 'The folder is unchanged; try again.');
    } finally {
      setPending('');
    }
  }, [pending, refuse, succeed, reload]);

  /** Turn one typed reply into an inbox draft card through its endpoint. */
  const draft = useCallback(async (
    message: MailMessage, event: FormEvent<HTMLFormElement>,
  ) => {
    event.preventDefault();
    const key = `draft:${message.id}`;
    if (pending) return;
    const body = drafts[message.id] ?? '';
    if (!body.trim()) {
      refuse(key, 'Type the reply first: the box was empty, so no draft was made.');
      return;
    }
    setPending(key);
    setActionNotice(null);
    try {
      const result = await postJson(
        `/mail/${encodeURIComponent(message.id)}/draft`, { body });
      if (!result.ok) {
        refuse(key, refusalText(
          result.data, 'The draft could not be made. Your words are kept below.'));
        return;
      }
      setDrafts((current) => ({ ...current, [message.id]: '' }));
      succeed('The reply draft is in your inbox for review; accepting it '
        + 'writes the file to your local outbox.');
      reload();
    } catch {
      refuse(key, 'The page could not reach its own server. '
        + 'Your words are kept below; try again.');
    } finally {
      setPending('');
    }
  }, [drafts, pending, refuse, succeed, reload]);

  if (loadError && !doc) {
    return (
      <div className="app">
        <Shell active="/mail" />
        <main>
          <div className="center-card" role="alert">
            <h1>{expired ? SESSION_EXPIRED_TITLE : 'Mail did not load'}</h1>
            <p>{loadError}</p>
            {!expired && <Button onClick={reload}>Try again</Button>}
          </div>
        </main>
      </div>
    );
  }

  if (!doc) {
    return (
      <div className="app">
        <Shell active="/mail" />
        <main>
          <div className="center-card" role="status" aria-live="polite">
            <h1>Mail</h1>
            <p>Reading your mail folder...</p>
          </div>
        </main>
      </div>
    );
  }

  const notice: MailNotice | null = actionNotice
    ?? (doc.notice
      ? { text: doc.notice, kind: doc.noticeKind === 'alert' ? 'alert' : 'status' }
      : null);
  const days = doc.followUpDays;
  const unparsed = doc.unparsedFiles;

  return (
    <div className="app">
      <a className="skip-link" href="#mail-main">Skip to main content</a>
      <Shell active="/mail" />
      <main id="mail-main">
        <h1>Mail</h1>
        <Notice kind={notice?.kind ?? 'status'} text={notice?.text ?? ''} />
        {loadError
          ? (
            <>
              <Notice kind="alert" text={loadError} />
              {!expired && <Button onClick={reload}>Try again</Button>}
            </>
          )
          : null}

        {doc.off
          ? (
            <section className="widget" id="mail-off">
              <div className="w-head"><h2>Mail digest is off</h2></div>
              <p>{doc.offReason}</p>
              <p>When it is on, this page shows a digest of the threads active in
                the last 24 hours, threads waiting on you, and a reply draft box per
                message. It reads only the headers of the .eml files in a folder you
                choose (From, To, Cc, Subject, Date, Message-ID, In-Reply-To);
                message bodies are discarded at parse time, nothing is sent to any
                model, and nothing leaves this machine.</p>
              <p>Sample data includes a sample mail folder, so turning the mail
                toggle on while Sample data is on shows a digest in one click.</p>
              <p>To use your own mail, export messages from your mail app as .eml
                files into one folder, then choose that folder in settings.</p>
              <p><a href="/settings">Turn it on in settings</a> (the mail toggle,
                plus the folder it watches).</p>
            </section>
          )
          : (
            <>
              <p>A metadata-only digest of the folder you chose: thread names,
                senders and dates. Message bodies are discarded the moment the file
                is read; nothing goes to any model; reply drafts contain the words
                you type here, and accepting one writes a file to your local outbox
                to send yourself.</p>

              {doc.state === 'error' || doc.state === 'unconfigured'
                ? (
                  <section className="widget" id={doc.state === 'error'
                    ? 'mail-folder-error' : 'mail-folder-unconfigured'}>
                    <div className="w-head">
                      <h2>{doc.state === 'error'
                        ? 'Mail folder needs attention'
                        : 'No mail folder is chosen'}</h2>
                    </div>
                    {doc.state === 'error'
                      ? (
                        <>
                          <div className="alert" role="alert"><span>{doc.cause}</span></div>
                          <p>Folder: <span className="mono">{doc.folder ?? ''}</span></p>
                          <p>Last successful read in this session:{' '}
                            <span className="mono">{doc.lastSuccessfulReadTs == null
                              ? 'never' : stamp(doc.lastSuccessfulReadTs)}</span>
                            {doc.lastSuccessfulFolder
                              ? (
                                <>
                                  <br />
                                  <span className="empty">Folder:{' '}
                                    <span className="mono">{doc.lastSuccessfulFolder}</span>
                                  </span>
                                </>
                              )
                              : null}
                          </p>
                        </>
                      )
                      : (
                        <p>To start the digest, export messages from your mail app
                          as .eml files into one folder, then choose that folder.</p>
                      )}
                    <div className="cardrow">
                      <Button tone="primary" href="/settings#mail-folder">
                        Choose folder
                      </Button>
                      <Button onClick={retest} pending={pending === 'retest'}
                        failed={failedAction === 'retest'}
                        pendingLabel="Checking the folder...">
                        {doc.state === 'error' ? 'Retry' : 'Check the folder now'}
                      </Button>
                    </div>
                  </section>
                )
                : (
                  <>
                    <p className="mail-status" id="mail-status">
                      Folder: <span className="mono">{doc.folder ?? ''}</span>,{' '}
                      {doc.messages.length} messages read (headers only)
                      {unparsed > 0 ? ` (${unparsed} skipped as unreadable)` : ''}.
                      {days == null
                        ? ' Follow-up threshold: not set, so nothing is flagged as waiting on you.'
                        : ` Follow-up threshold: ${days} days without a message from you.`}
                    </p>
                    <form className="cardform" onSubmit={(event) => {
                      event.preventDefault();
                      void retest();
                    }}>
                      <Button type="submit" pending={pending === 'retest'}
                        failed={failedAction === 'retest'}
                        pendingLabel="Checking the folder...">
                        Check the folder now
                      </Button>
                    </form>
                  </>
                )}

              {doc.state !== 'error' && doc.state !== 'unconfigured'
                ? (
                  <>
              <section className="mail-section" aria-labelledby="mail-digest">
                <h2 id="mail-digest">Active in the last 24 hours</h2>
                {doc.digest.length
                  ? doc.digest.map((row) => (
                    <div className="ask" key={row.thread}>
                      <b>{row.thread}</b>{' '}
                      <span className="empty">{row.count} message(s), last from{' '}
                        {row.lastFrom} at {stamp(row.lastTs)}</span>
                    </div>
                  ))
                  : (
                    <p className="empty" id="mail-digest-empty">No thread has seen a
                      message in the last 24 hours, so there is no digest.</p>
                  )}
              </section>

              <section className="mail-section" aria-labelledby="mail-followups">
                <h2 id="mail-followups">Waiting on you</h2>
                {doc.followUps.length
                  ? doc.followUps.map((row, index) => (
                    <div className="ask" id={`followup-${index}`} key={row.thread}>
                      <b>{row.thread}</b>{' '}
                      <span className="empty">last from {row.from} at{' '}
                        {stamp(row.dateTs)}; {days} days passed with no reply from
                        you. Decide the card in the inbox (either way) to mark it
                        handled.</span>
                    </div>
                  ))
                  : doc.selfDetection === false
                    ? (
                      <p className="empty" id="mail-followups-off">Mail
                        self-detection is off because no address is set, so this
                        desk cannot know which threads you already answered and
                        files no follow-up cards. Save your own address in{' '}
                        <a href="/settings">settings</a> to turn it on.</p>
                    )
                    : (
                      <p className="empty" id="mail-followups-empty">Nothing is
                        waiting: every thread either saw a message from you in the
                        last {days} days, or is marked handled below.</p>
                    )}
              </section>

              <section className="mail-section" aria-labelledby="mail-messages">
                <h2 id="mail-messages">Messages</h2>
                {doc.messages.length
                  ? doc.messages.map((message) => (
                    <MessageCard
                      key={message.id}
                      message={message}
                      value={drafts[message.id] ?? ''}
                      onChange={(value) => setDrafts((current) => ({
                        ...current, [message.id]: value,
                      }))}
                      onSubmit={(event) => void draft(message, event)}
                      pending={pending === `draft:${message.id}`}
                      failed={failedAction === `draft:${message.id}`}
                    />
                  ))
                  : unparsed > 0
                    ? (
                      <p className="empty" id="mail-messages-empty">{unparsed}{' '}
                        {unparsed === 1 ? 'file' : 'files'} in this folder could not
                        be parsed as .eml or .emlx mail.</p>
                    )
                    : (
                      <p className="empty" id="mail-messages-empty">No .eml or .emlx
                        files found in this folder yet. Export messages into this
                        folder (subfolders are included) and check the folder again.</p>
                    )}
              </section>

              <section className="mail-section" aria-labelledby="mail-handled">
                <h2 id="mail-handled">Handled</h2>
                {doc.handled.length
                  ? doc.handled.map((name) => (
                    <div className="ask" key={name}>
                      <b>{name}</b>{' '}
                      <span className="empty">marked handled; follow-ups stay
                        quiet</span>
                    </div>
                  ))
                  : (
                    <p className="empty" id="mail-handled-empty">No thread is marked
                      handled yet. Deciding a follow-up card in the inbox marks its
                      thread.</p>
                  )}
              </section>
                  </>
                )
                : null}
            </>
          )}
      </main>
    </div>
  );
}
