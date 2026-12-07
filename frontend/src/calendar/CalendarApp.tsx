// The Calendar surface in the SPA (037-6): the week, Prep and conflict
// marks from the server's one document, honest copy for every source
// state, and the source actions on their existing endpoints. The server
// page stays the no-bundle answer.
import {
  useCallback, useEffect, useRef, useState, type FormEvent,
} from 'react';
import {
  getJson, postFile, postJson, SESSION_EXPIRED_MESSAGE, SESSION_EXPIRED_TITLE,
} from '../api';
import Button from '../components/Button';
import Notice from '../components/Notice';
import { AGENT_NAME } from '../face/name';
import Shell from '../shell/Shell';
import './calendar.css';

/** The Connect Outlook address the server's own control links to. */
const CONNECT_PATH = '/sources/calendar-bridge/microsoft/connect';

export interface CalendarEventRow {
  id: string;
  subject: string;
  start: string;
  end: string;
  time: string;
  location: string;
  attendees: number;
  conflict: boolean;
  prep: string[];
}

export interface CalendarDay {
  date: string;
  label: string;
  events: CalendarEventRow[];
}

/** GET /calendar as one document: the page's whole view and its state. */
export interface CalendarDocument {
  configured: boolean;
  state: string;
  cause: string;
  path: string | null;
  generatedAt: string | null;
  today: CalendarEventRow[];
  week: CalendarDay[];
  notice: string;
  noticeKind: string;
  offline: boolean;
}

type NoticeKind = 'status' | 'alert';
interface PageNotice {
  text: string;
  kind: NoticeKind;
}

/** True for the one address this surface owns. */
export function isCalendarPath(pathname: string): boolean {
  return pathname === '/calendar';
}

/** The file's own name, as the server page shows it. */
function fileName(path: string | null): string {
  if (!path) return '';
  return path.replace(/\\/g, '/').split('/').pop() ?? '';
}

/** The server's refusal sentence when it gave one, else ours. */
function refusalText(data: unknown, fallback: string): string {
  const body = (data && typeof data === 'object')
    ? data as Record<string, unknown> : {};
  return String(body.error || body.message || fallback);
}

/** One meeting: when, where, who, the conflict mark and Prep. */
function EventRow({ row }: { row: CalendarEventRow }) {
  const attendees = row.attendees || 0;
  const where = [
    row.location,
    attendees
      ? `${attendees} attendee${attendees === 1 ? '' : 's'}`
      : '',
  ].filter(Boolean).join(', ');
  return (
    <article className="cal-event" data-calendar-event>
      <span className="cal-when">{row.time}</span>
      <div>
        <b>{row.subject || 'Busy'}</b>
        {where ? <small>{where}</small> : null}
        {row.conflict
          ? <span className="follow" data-calendar-conflict>Overlaps another meeting</span>
          : null}
        {row.prep.length
          ? (
            <div className="cal-prep">
              <div className="subhead subhead-tight">Prep</div>
              <ul>
                {row.prep.map((item, index) => (
                  <li key={`${index}-${item}`}>{item}</li>
                ))}
              </ul>
            </div>
          )
          : null}
      </div>
    </article>
  );
}

/** A stamp the desk wrote in ISO form, shown as a local time. */
function stamp(iso: string): string {
  const at = new Date(iso);
  return Number.isNaN(at.getTime()) ? iso : at.toLocaleString();
}

/** The Calendar page: source state, today, the week grid and its actions. */
export default function CalendarApp() {
  const [doc, setDoc] = useState<CalendarDocument | null>(null);
  const [loadError, setLoadError] = useState('');
  const [expired, setExpired] = useState(false);
  const [reloadCounter, setReloadCounter] = useState(0);
  const [pageNotice, setPageNotice] = useState<PageNotice | null>(null);
  const [actionNotice, setActionNotice] = useState<PageNotice | null>(null);
  const [pending, setPending] = useState('');
  const [failedAction, setFailedAction] = useState('');
  const readNumber = useRef(0);
  const fileInput = useRef<HTMLInputElement>(null);

  const reload = useCallback(() => setReloadCounter((value) => value + 1), []);

  useEffect(() => {
    const previous = document.title;
    document.title = `Calendar, ${AGENT_NAME}`;
    return () => { document.title = previous; };
  }, []);

  // One read of the whole surface; a failed re-read keeps the last
  // document on screen so a typed path or a chosen file is never lost.
  useEffect(() => {
    const read = ++readNumber.current;
    setLoadError('');
    setExpired(false);
    void (async () => {
      try {
        // A form post or a notice link lands here as /calendar?notice=...
        // and the document read at that address is the one that names the
        // notice, so the query has to travel with the read.
        const result = await getJson(`/calendar${window.location.search}`);
        if (read !== readNumber.current) return;
        if (result.status === 401) {
          setExpired(true);
          setLoadError(SESSION_EXPIRED_MESSAGE);
          return;
        }
        if (!result.ok) {
          setLoadError('The calendar could not be read. Try again.');
          return;
        }
        const document = result.data as CalendarDocument;
        setDoc(document);
        setPageNotice(document.notice
          ? {
            text: document.notice,
            kind: document.noticeKind === 'alert' ? 'alert' : 'status',
          }
          : null);
      } catch {
        if (read === readNumber.current) {
          setLoadError('The desk could not be reached for its calendar. Try again.');
        }
      }
    })();
  }, [reloadCounter]);

  /** A refusal names its own action, so only that button goes failed. */
  const refuse = useCallback((key: string, text: string) => {
    setActionNotice({ text, kind: 'alert' });
    setFailedAction(key);
  }, []);

  const succeed = useCallback((text: string) => {
    setActionNotice({ text, kind: 'status' });
    setFailedAction('');
  }, []);

  /** Run one source action, then re-read the document it changed. */
  const act = useCallback(async (key: string, work: () => Promise<void>) => {
    setPending(key);
    setActionNotice(null);
    try {
      await work();
    } finally {
      setPending('');
    }
  }, []);

  const retest = useCallback(() => {
    void act('retest', async () => {
      try {
        const result = await postJson('/sources/calendar-bridge/retest', {});
        if (!result.ok) {
          refuse('retest', refusalText(
            result.data,
            'The calendar could not be read. Check the path and try again.'));
          return;
        }
        succeed('Re-tested the calendar just now.');
        reload();
      } catch {
        refuse('retest', 'The desk could not be reached just now. '
          + 'The calendar is unchanged; try again.');
      }
    });
  }, [act, refuse, succeed, reload]);

  const fetchNow = useCallback(() => {
    void act('fetch', async () => {
      try {
        const result = await postJson('/settings/calendar/fetch-now', {});
        if (result.status === 401) {
          setExpired(true);
          setLoadError(SESSION_EXPIRED_MESSAGE);
          return;
        }
        if (!result.ok) {
          const refusal = result.data as { error?: string };
          refuse('fetch', refusal.error || 'Nothing ran.');
          return;
        }
        const data = result.data as { ran?: boolean; error?: string };
        if (data.ran === false) {
          refuse('fetch', data.error || 'Nothing ran.');
          return;
        }
        succeed('Fetched the calendar reminders just now.');
        reload();
      } catch {
        refuse('fetch',
          'The desk could not be reached just now. Nothing ran; try again.');
      }
    });
  }, [act, refuse, succeed, reload]);

  const upload = useCallback((event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const file = fileInput.current?.files?.[0];
    if (!file) {
      refuse('upload', 'Choose the calendar file first.');
      return;
    }
    void act('upload', async () => {
      try {
        const result = await postFile('/sources/calendar-bridge/upload', file);
        if (!result.ok) {
          refuse('upload', refusalText(
            result.data,
            'The file was not saved. Trim the export or point at the file '
            + 'by path instead.'));
          return;
        }
        if (fileInput.current) fileInput.current.value = '';
        succeed('The calendar file is saved; the desk reads it now.');
        reload();
      } catch {
        refuse('upload', 'The desk could not be reached just now. '
          + 'The file is unchanged; try again.');
      }
    });
  }, [act, refuse, succeed, reload]);

  const notice = actionNotice ?? pageNotice;

  if (loadError && !doc) {
    return (
      <div className="app">
        <Shell active="/calendar" />
        <main>
          <div className="center-card" role="alert">
            <h1>{expired ? SESSION_EXPIRED_TITLE : 'Calendar did not load'}</h1>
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
        <Shell active="/calendar" />
        <main>
          <div className="center-card" role="status" aria-live="polite">
            <h1>Calendar</h1>
            <p>Reading your calendar...</p>
          </div>
        </main>
      </div>
    );
  }

  const state = String(doc.state || (doc.configured ? 'empty' : 'off'));
  const showsWeek = ['healthy', 'clear', 'stale'].includes(state);
  const fileNameText = fileName(doc.path);
  return (
    <div className="app">
      <a className="skip-link" href="#calendar-main">Skip to main content</a>
      <Shell active="/calendar" />
      <main id="calendar-main">
        <h1>Calendar</h1>
        <Notice kind={notice?.kind ?? 'status'} text={notice?.text ?? ''} />
        {loadError
          ? (
            <>
              <Notice kind="alert" text={loadError} />
              {!expired && <Button onClick={reload}>Try again</Button>}
            </>
          )
          : null}
        <section className="cal-source" data-calendar-state={state}>
          {state === 'off'
            ? (
              <>
                <p className="q">Calendar reading is not available on this machine,
                  so the calendar cannot be read. Restarting {AGENT_NAME} usually
                  brings it back.</p>
                <Button href="/settings">Open settings</Button>
              </>
            )
            : null}
          {state === 'disabled'
            ? (
              <>
                <p className="q">Calendar reading is turned off in settings.
                  Your day is not being read right now.</p>
                <Button href="/settings#tools">Turn it back on</Button>
              </>
            )
            : null}
          {state === 'empty'
            ? (
              <>
                <p className="q">No calendar is connected yet. Upload the .ics file
                  your calendar app exports, or connect Outlook.</p>
                <Button href="/walkthrough/calendar">Connect your calendar</Button>
              </>
            )
            : null}
          {state === 'unreadable'
            ? (
              <div className="alert" role="alert">
                <span>{doc.cause || 'The calendar file could not be read.'}</span>
              </div>
            )
            : null}
          {state === 'stale' && doc.cause
            ? <div className="alert" role="alert"><span>{doc.cause}</span></div>
            : null}
          {fileNameText
            ? <p className="empty">Reading <b>{fileNameText}</b>.</p>
            : null}
          {doc.generatedAt && state !== 'stale'
            ? <p className="empty">Calendar data generated {stamp(doc.generatedAt)}.</p>
            : null}
        </section>

        {showsWeek
          ? (
            <>
              <section className="cal-section" aria-labelledby="cal-today">
                <h2 id="cal-today">Today</h2>
                {doc.today.length
                  ? doc.today.map((row) => <EventRow key={row.id} row={row} />)
                  : <p className="empty">Nothing on your calendar today.</p>}
              </section>
              <section className="cal-section" aria-labelledby="cal-week">
                <h2 id="cal-week">This week</h2>
                {doc.week.length
                  ? (
                    <div className="cal-grid">
                      {doc.week.map((day) => (
                        <article className="cal-day" key={day.date} data-calendar-day={day.date}>
                          <h3>{day.label}</h3>
                          {day.events.map((row) => <EventRow key={row.id} row={row} />)}
                        </article>
                      ))}
                    </div>
                  )
                  : <p className="empty">No meetings in the next seven days.</p>}
              </section>
            </>
          )
          : null}

        <section className="cal-section cal-actions" aria-labelledby="cal-actions">
          <h2 id="cal-actions">Calendar source</h2>
          <div className="cardrow">
            <Button href={CONNECT_PATH}>Connect Outlook</Button>
            <Button onClick={retest} pending={pending === 'retest'}
              failed={failedAction === 'retest'}
              pendingLabel="Re-testing the calendar...">
              Retest
            </Button>
            <Button onClick={fetchNow} pending={pending === 'fetch'}
              failed={failedAction === 'fetch'}
              pendingLabel="Running one reminder pass...">
              Fetch now
            </Button>
          </div>
          <form className="cardform" onSubmit={upload}>
            <label className="field-label" htmlFor="calendar-file">
              Upload calendar file
            </label>
            <input id="calendar-file" ref={fileInput} type="file"
              accept=".ics,.json,text/calendar,application/json" />
            <Button type="submit" pending={pending === 'upload'}
              failed={failedAction === 'upload'}
              pendingLabel="Uploading the calendar file...">
              Upload this file
            </Button>
          </form>
          <p className="empty">
            <a href="/walkthrough/calendar">Choose a different calendar file</a>.
          </p>
        </section>
      </main>
    </div>
  );
}
