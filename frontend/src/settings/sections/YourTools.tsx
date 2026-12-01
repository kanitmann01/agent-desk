// Your tools (036-1): the mail folder, the three source rows (workbook,
// calendar, mail) with their editors, and the two feeder blocks. Every
// action posts an existing endpoint and answers in place; a refusal
// keeps the typed value and names the next step.
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react';
import { postFile, postJson } from '../../api';
import Button from '../../components/Button';
import Notice from '../../components/Notice';
import SectionCard from '../../components/SectionCard';
import ToggleRow from '../../components/ToggleRow';
import type { CalendarStatus, ExcelStatus, FetchStatus, MailStatus } from '../types';
import { clockText } from '../vocabulary';
import type { SectionProps } from './YourAI';

interface ToggleProps {
  doc: SectionProps['doc'];
  patch: SectionProps['patch'];
  toggle: SectionProps['toggle'];
  pendingKey: SectionProps['pendingKey'];
  toggleError: SectionProps['toggleError'];
}

const ROLE_FIELDS: Array<[string, string]> = [
  ['deal', 'Deal'], ['region', 'Region'], ['stage', 'Stage'],
  ['amount', 'Amount'], ['close', 'Close date'],
];

/** Status sentence after saving or picking a mail folder. */
function mailSavedNotice(value: string, mailStatus?: MailStatus | null): string {
  if (!value) return 'The mail folder choice is cleared.';
  if (mailStatus?.state === 'watching') {
    const count = mailStatus.messageCount;
    const msgWord = count === 1 ? 'message' : 'messages';
    const skipped = mailStatus.unparsedFiles;
    if (skipped > 0) {
      return `The mail folder is saved. ${count} ${msgWord} read, ${skipped} skipped as unreadable.`;
    }
    return `The mail folder is saved. ${count} ${msgWord} read.`;
  }
  return 'The mail folder is saved.';
}

/** The mail folder card: the exported .eml/.emlx folder the desk reads. */
function MailFolderCard({ doc, patch }: SectionProps) {
  const [folder, setFolder] = useState(doc.mailFolder);
  const [pending, setPending] = useState(false);
  const [picking, setPicking] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const mailStatus = doc.mailStatus ?? null;

  useEffect(() => {
    setFolder(doc.mailFolder);
  }, [doc.mailFolder]);

  /** Save the folder; an empty value clears the choice. */
  async function save(event: FormEvent) {
    event.preventDefault();
    setPending(true);
    setError('');
    setNotice('');
    try {
      const result = await postJson('/settings/mail/folder', { folder });
      if (!result.ok) {
        setError((result.data as { error?: string }).error || 'The folder was not saved. Check the path and try again.');
        return;
      }
      const saved = result.data as { key: string; value: string; mailStatus?: MailStatus | null };
      setFolder(saved.value);
      patch({
        mailFolder: saved.value,
        ...(saved.mailStatus !== undefined ? { mailStatus: saved.mailStatus } : {}),
      });
      setNotice(mailSavedNotice(saved.value, saved.mailStatus));
    } catch {
      setError('The desk could not be reached just now. Your typing is kept; try again.');
    } finally {
      setPending(false);
    }
  }

  /** Open the native folder dialog and save the chosen folder. */
  async function pick() {
    setPicking(true);
    setError('');
    setNotice('');
    try {
      const result = await postJson('/settings/mail/pick', {});
      if (!result.ok) {
        setError((result.data as { error?: string }).error || 'The folder dialog could not open on this computer. Paste the folder path instead.');
        return;
      }
      const data = result.data as { cancelled?: boolean; key?: string; value?: string; mailStatus?: MailStatus | null };
      if (data.cancelled) return;
      const value = typeof data.value === 'string' ? data.value : '';
      setFolder(value);
      patch({
        mailFolder: value,
        ...(data.mailStatus !== undefined ? { mailStatus: data.mailStatus } : {}),
      });
      setNotice(mailSavedNotice(value, data.mailStatus));
    } catch {
      setError('The desk could not be reached just now. Your typing is kept; try again.');
    } finally {
      setPicking(false);
    }
  }

  const stamp = mailStatus?.state === 'error'
    ? 'NEEDS ATTENTION'
    : (doc.mailFolder ? 'FOLDER SET' : 'CHOOSE A FOLDER');

  return (
    <SectionCard id="mail-folder-card" title="Mail folder" stamp={stamp}>
      <p>Choose the folder of exported .eml or .emlx files (subfolders
        included) the desk reads. Only headers are read; message bodies are
        discarded.</p>
      <form className="cardform" onSubmit={save}>
        <label className="field-label" htmlFor="mail-folder">Mail folder</label>
        <input
          id="mail-folder"
          type="text"
          name="folder"
          value={folder}
          placeholder="/Users/you/mail-exports or ~/mail-exports"
          autoComplete="off"
          onChange={(event) => setFolder(event.target.value)}
        />
        <Notice kind="alert" text={error} />
        <div className="cardrow">
          <Button
            type="button"
            tone="secondary"
            pending={picking}
            disabled={pending}
            failed={Boolean(error)}
            pendingLabel="Opening folder dialog..."
            onClick={() => void pick()}
          >
            Choose folder
          </Button>
          <Button
            type="submit"
            tone="secondary"
            pending={pending}
            disabled={picking}
            failed={Boolean(error)}
            pendingLabel="Saving the mail folder..."
          >
            Save folder
          </Button>
        </div>
      </form>
      <Notice kind="status" text={notice} />
      {mailStatus?.overriddenByMicrosoft ? (
        <p className="empty">
          A connected Microsoft account is currently supplying mail instead of this folder.
        </p>
      ) : null}
      {!error && mailStatus?.state === 'error' && mailStatus.cause ? (
        <Notice kind="alert" text={mailStatus.cause} />
      ) : null}
      {mailStatus?.state === 'watching' ? (
        <p className="empty">
          {mailStatus.messageCount} {mailStatus.messageCount === 1 ? 'message' : 'messages'} read
          {mailStatus.unparsedFiles > 0 ? `, ${mailStatus.unparsedFiles} skipped as unreadable` : ''}.{' '}
          <a href="/mail">Open the mail page</a>
        </p>
      ) : null}
      {doc.mailFolder && mailStatus?.state === 'off' ? (
        <p className="empty">
          Mail is off. Turn on Mail below to read this folder.
        </p>
      ) : null}
    </SectionCard>
  );
}

/** One feeder's last-run line, with failures promoted to an alert. */
function FeederRunState({ fetch, nextRead }: { fetch: FetchStatus | null; nextRead: string }) {
  if (!fetch) {
    return <p className="empty">Not run yet. The first pass runs with the {nextRead}, or press Fetch now.</p>;
  }
  const result = String(fetch.lastResult ?? '');
  const collector = String(fetch.collector ?? '');
  const parts: Array<[string, ReactNode]> = [];
  if (collector) parts.push(['collector', <>Collector <b className="mono">{collector}</b></>]);
  if (fetch.lastRunTs) parts.push(['last', <>last run <span className="mono">{clockText(fetch.lastRunTs)}</span></>]);
  parts.push(['result', <>result <b className="mono">{result || 'unknown'}</b></>]);
  const summary = <>{parts.reduce<ReactNode[]>((all, [key, part], index) => (
    index === 0 ? [<span key={key}>{part}</span>] : [...all, ' · ', <span key={key}>{part}</span>]
  ), [])}.</>;
  const alerted = result === 'error' || result === 'unavailable' || collector === 'manual';
  if (alerted) {
    const cause = String(fetch.lastError ?? '');
    return (
      <div className="settings-run-alert" role="alert">
        <p><b>Last run needs attention.</b> {summary}{cause ? ` ${cause}` : ''}</p>
      </div>
    );
  }
  return <p className="empty">{summary}</p>;
}

/** The Outlook alerts block: the feeder switch, its run state and Fetch now. */
function OutlookAlertsBlock({ doc, patch, toggle, pendingKey, toggleError }: ToggleProps) {
  const on = Boolean(doc.settings.mail_feeder);
  const fetch = doc.mailFetch;
  const [fetching, setFetching] = useState(false);
  const [runLine, setRunLine] = useState('');
  const result = String(fetch?.lastResult ?? '');
  const collector = String(fetch?.collector ?? '');
  const platform = String(fetch?.platform ?? '');
  const error = String(fetch?.lastError ?? '');
  const written = fetch?.written;
  const attention = ['error', 'unavailable', 'busy', 'running'].includes(result) || collector === 'manual';
  const alerted = result === 'error' || result === 'unavailable' || collector === 'manual';

/** Run one feeder pass now and replace the run-state line in place. */
  async function fetchNow() {
    setFetching(true);
    setRunLine('');
    try {
      const answer = await postJson('/settings/mail/fetch-now', {});
      const data = answer.data as { ran?: boolean; fetch?: FetchStatus; error?: string };
      if (data.ran) {
        patch({ mailFetch: data.fetch ?? fetch });
      } else {
        setRunLine(data.error || 'Nothing ran.');
      }
    } catch {
      setRunLine('The desk could not be reached just now. Nothing ran; try again.');
    } finally {
      setFetching(false);
    }
  }

  return (
    <>
      <h3>Outlook alerts</h3>
      <p className="empty">Alerts only, not a mailbox: while the desk is open it reads
        the sender and subject lines of the Outlook alerts the OS notification
        store kept, writes them as header-only .eml files into the mail folder
        above, and drops any preview. Turning alerts on also turns the mail
        digest on, because the alerts land in that same folder. The manual .eml
        folder stays the history source.</p>
      <div className="settings-block">
        <ToggleRow
          settingKey="mail_feeder"
          value={on}
          pending={pendingKey === 'mail_feeder' || fetching}
          failed={Boolean(toggleError) || Boolean(runLine)}
          onToggle={() => toggle('mail_feeder', on)}
        />
      </div>
      {runLine ? <p className="empty">{runLine}</p> : <FeederRunState fetch={fetch} nextRead="next mail poll" />}
      {fetch
        ? (
          <>
            {['busy', 'running'].includes(result)
              ? <p className="empty">Another pass is already running; nothing new ran.</p>
              : null}
            {!attention && result === 'ok' && typeof written === 'number'
              ? <p>{written} {written === 1 ? 'alert' : 'alerts'} written into the mail folder in this fetch.</p>
              : null}
            {fetch.coverageFromTs && fetch.coverageToTs
              ? (
                <p className="empty">Coverage <span className="mono">{clockText(fetch.coverageFromTs)}</span> to{' '}
                  <span className="mono">{clockText(fetch.coverageToTs)}</span>, the oldest and newest alert in this fetch.</p>
              )
              : null}
            {error && !alerted ? <div className="alert"><p>{error}</p></div> : null}
            {platform === 'darwin' && error.includes('Full Disk Access')
              ? <p className="empty">On a Mac the fix is Full Disk Access for this app; the manual .eml folder works without it.</p>
              : null}
            {attention
              ? <p className="empty">No alert count is shown while the fetch is not working.</p>
              : null}
          </>
        )
        : null}
      {collector === 'manual' || result === 'unavailable'
        ? <p className="empty">No automatic collector is available on this machine, so the manual .eml folder above is the mail source.</p>
        : null}
      <div className="cardrow">
        <Button tone="secondary" pending={fetching} failed={Boolean(runLine)} pendingLabel="Running one Outlook alert pass..." onClick={() => void fetchNow()}>
          Fetch now
        </Button>
      </div>
      <p className="empty">Coverage: only the alerts the OS notification store still keeps.
        Windows keeps about 20 per app and macOS keeps a short history; it is a
        live signal, not mailbox history. The manual .eml folder is the history source.</p>
    </>
  );
}

/** The calendar reminders block: the feeder switch, its run state and Fetch now. */
function CalendarRemindersBlock({ doc, patch, toggle, pendingKey, toggleError }: ToggleProps) {
  const on = Boolean(doc.settings.calendar_feeder);
  const fetch = doc.calendarFetch;
  const [fetching, setFetching] = useState(false);
  const [runLine, setRunLine] = useState('');
  const result = String(fetch?.lastResult ?? '');
  const collector = String(fetch?.collector ?? '');
  const error = String(fetch?.lastError ?? '');
  const written = fetch?.written;
  const skipped = fetch?.skipped;
  const attention = ['error', 'unavailable', 'busy', 'running'].includes(result) || collector === 'manual';
  const alerted = result === 'error' || result === 'unavailable' || collector === 'manual';

/** Run one feeder pass now and replace the run-state line in place. */
  async function fetchNow() {
    setFetching(true);
    setRunLine('');
    try {
      const answer = await postJson('/settings/calendar/fetch-now', {});
      const data = answer.data as { ran?: boolean; fetch?: FetchStatus; error?: string };
      if (data.ran) {
        patch({ calendarFetch: data.fetch ?? fetch });
      } else {
        setRunLine(data.error || 'Nothing ran.');
      }
    } catch {
      setRunLine('The desk could not be reached just now. Nothing ran; try again.');
    } finally {
      setFetching(false);
    }
  }

  return (
    <>
      <h3>Calendar reminders</h3>
      <p className="empty">Reminders only, not a calendar: while the desk is open it
        reads the Outlook reminders the OS notification store kept, takes each
        reminder&apos;s subject and start time, and writes them to a small calendar
        file in the desk&apos;s own data folder. A reminder whose time cannot be read
        is skipped, never invented. A cloud-flow calendar file, when you set one
        up, still wins: it is the full source, with attendees, locations and end
        times.</p>
      <div className="settings-block">
        <ToggleRow
          settingKey="calendar_feeder"
          value={on}
          pending={pendingKey === 'calendar_feeder' || fetching}
          failed={Boolean(toggleError) || Boolean(runLine)}
          onToggle={() => toggle('calendar_feeder', on)}
        />
      </div>
      {runLine ? <p className="empty">{runLine}</p> : <FeederRunState fetch={fetch} nextRead="next calendar read" />}
      {fetch
        ? (
          <>
            {['busy', 'running'].includes(result)
              ? <p className="empty">Another pass is already running; nothing new ran.</p>
              : null}
            {!attention && result === 'ok' && typeof written === 'number'
              ? (
                <p>{written} {written === 1 ? 'reminder' : 'reminders'} written to the reminders file in this fetch.
                  {typeof skipped === 'number' && skipped
                    ? ` ${skipped} ${skipped === 1 ? 'reminder carries' : 'reminders carry'} no readable time, so it was skipped, not invented.`
                    : null}
                </p>
              )
              : null}
            {fetch.coverageFromTs && fetch.coverageToTs
              ? (
                <p className="empty">Coverage <span className="mono">{clockText(fetch.coverageFromTs)}</span> to{' '}
                  <span className="mono">{clockText(fetch.coverageToTs)}</span>, the earliest and latest reminder in this fetch.</p>
              )
              : null}
            {error && !alerted ? <div className="alert"><p>{error}</p></div> : null}
            {attention
              ? <p className="empty">No reminder count is shown while the fetch is not working.</p>
              : null}
          </>
        )
        : null}
      <div className="cardrow">
        <Button tone="secondary" pending={fetching} failed={Boolean(runLine)} pendingLabel="Running one reminder pass..." onClick={() => void fetchNow()}>
          Fetch now
        </Button>
      </div>
      <p className="empty">Coverage: only the events Outlook raised a reminder for,
        and only the reminders the OS notification store still keeps (about 20
        per app on Windows). macOS has no reminder reader yet. The cloud flow
        stays the way to see a whole calendar.</p>
    </>
  );
}

/** The sources card: workbook, calendar and mail rows with their editors. */
function SourcesCard({ doc, patch, toggle, pendingKey, toggleError }: SectionProps) {
  const excel = doc.excelStatus ?? {};
  const calendar = doc.calendarStatus ?? {};
  const [workbookPending, setWorkbookPending] = useState(false);
  const [pickError, setPickError] = useState('');
  const [sheet, setSheet] = useState(String(excel.mapping?.sheet ?? ''));
  const [columns, setColumns] = useState<Record<string, string>>({
    deal: excel.mapping?.columns?.deal ?? '',
    region: excel.mapping?.columns?.region ?? '',
    stage: excel.mapping?.columns?.stage ?? '',
    amount: excel.mapping?.columns?.amount ?? '',
    close: excel.mapping?.columns?.close ?? '',
  });
  const [mappingPending, setMappingPending] = useState(false);
  const [mappingNotice, setMappingNotice] = useState('');
  const [mappingError, setMappingError] = useState('');
  const [calendarPath, setCalendarPath] = useState(String(calendar.path ?? ''));
  const [calendarPending, setCalendarPending] = useState('');
  const [calendarNotice, setCalendarNotice] = useState('');
  const [calendarError, setCalendarError] = useState('');
  const [address, setAddress] = useState(doc.mailSelfAddress);
  const [addressPending, setAddressPending] = useState(false);
  const [addressNotice, setAddressNotice] = useState('');
  const [addressError, setAddressError] = useState('');
  const fileInput = useRef<HTMLInputElement | null>(null);
  const workbookEditor = useRef<HTMLDetailsElement | null>(null);

  const workbookPath = String(excel.path ?? '');
  const headers: string[] = [];
  for (const value of excel.grid?.columns ?? []) {
    const text = value === null || value === undefined ? '' : String(value);
    if (text && !headers.includes(text)) headers.push(text);
  }
  const sheets = (excel.sheets ?? []).map((name) => String(name)).filter(Boolean);
  const savedSheet = String(excel.mapping?.sheet ?? '');
  if (savedSheet && !sheets.includes(savedSheet)) sheets.unshift(savedSheet);

/** Open the workbook picker, register the choice and refresh the row. */
  async function openWorkbook() {
    setWorkbookPending(true);
    setPickError('');
    try {
      const picked = await postJson('/sources/excel-watch/pick', {});
      const path = (picked.data as { path?: string }).path;
      if (!path) {
        setPickError('No workbook was chosen.');
        return;
      }
      const registered = await postJson('/sources/excel-watch/register', { path });
      if (!registered.ok) {
        setPickError((registered.data as { error?: string }).error || 'The workbook could not be opened. Check the file and try again.');
        return;
      }
      patch({ excelStatus: registered.data as ExcelStatus });
    } catch {
      setPickError('The desk could not be reached just now. The workbook is unchanged; try again.');
    } finally {
      setWorkbookPending(false);
    }
  }

/** Open the workbook editor and bring the mapping panel into view. */
  function openMapping() {
    if (workbookEditor.current) workbookEditor.current.open = true;
    window.setTimeout(() => {
      document.getElementById('workbook-mapping')?.scrollIntoView({ block: 'start' });
    }, 0);
  }

/** Save the sheet and column mapping, then re-test the workbook. */
  async function saveMapping(event: FormEvent) {
    event.preventDefault();
    setMappingPending(true);
    setMappingError('');
    setMappingNotice('');
    const chosen = sheet.trim();
    const mapping = chosen ? { sheet: chosen, columns: { ...columns } } : null;
    try {
      const result = await postJson('/sources/excel-watch/mapping', { mapping });
      if (!result.ok) {
        setMappingError((result.data as { error?: string }).error || 'The mapping was not saved. Check the column names and try again.');
        return;
      }
      patch({ excelStatus: result.data as ExcelStatus });
      setMappingNotice('The sales mapping was saved and the workbook re-tested.');
    } catch {
      setMappingError('The desk could not be reached just now. Your typing is kept; try again.');
    } finally {
      setMappingPending(false);
    }
  }

/** Store the explicit calendar file path and re-read the bridge. */
  async function calendarPathSave(path: string) {
    setCalendarPending('path');
    setCalendarError('');
    setCalendarNotice('');
    try {
      const result = await postJson('/sources/calendar-bridge/path', { path });
      if (!result.ok) {
        setCalendarError((result.data as { error?: string }).error || 'The path was not saved. Check it and try again.');
        return;
      }
      patch({ calendarStatus: result.data as CalendarStatus });
      setCalendarNotice('The calendar file path is saved.');
    } catch {
      setCalendarError('The desk could not be reached just now. Your typing is kept; try again.');
    } finally {
      setCalendarPending('');
    }
  }

/** Pick, re-test or reset the calendar bridge through its routes. */
  async function calendarAction(action: 'pick' | 'retest' | 'reset') {
    setCalendarPending(action);
    setCalendarError('');
    setCalendarNotice('');
    try {
      if (action === 'pick') {
        const picked = await postJson('/sources/calendar-bridge/pick', {});
        const pickedPath = (picked.data as { path?: string }).path;
        if (!pickedPath) {
          setCalendarNotice('No file was chosen.');
          return;
        }
        setCalendarPath(pickedPath);
        await calendarPathSave(pickedPath);
        return;
      }
      const result = await postJson(`/sources/calendar-bridge/${action}`, {});
      if (!result.ok) {
        setCalendarError((result.data as { error?: string }).error || 'The calendar could not be read. Check the path and try again.');
        return;
      }
      patch({ calendarStatus: result.data as CalendarStatus });
      setCalendarNotice(action === 'reset'
        ? 'Calendar reset to automatic discovery.'
        : 'Re-tested the calendar just now.');
    } catch {
      setCalendarError('The desk could not be reached just now. The calendar is unchanged; try again.');
    } finally {
      setCalendarPending('');
    }
  }

/** Upload the chosen calendar JSON as the bridge's document. */
  async function uploadCalendar(event: FormEvent) {
    event.preventDefault();
    const file = fileInput.current?.files?.[0];
    if (!file) {
      setCalendarError('Choose the calendar JSON file first.');
      return;
    }
    setCalendarPending('upload');
    setCalendarError('');
    setCalendarNotice('');
    try {
      const result = await postFile('/sources/calendar-bridge/upload', file);
      if (!result.ok) {
        setCalendarError((result.data as { error?: string }).error || 'The file was not saved. Trim the export or point at the file by path instead.');
        return;
      }
      patch({ calendarStatus: result.data as CalendarStatus });
      setCalendarNotice('The calendar JSON file is uploaded.');
    } catch {
      setCalendarError('The desk could not be reached just now. The file is unchanged; try again.');
    } finally {
      setCalendarPending('');
    }
  }

/** Save the mail self address; an empty value turns self-detection off. */
  async function saveAddress(event: FormEvent) {
    event.preventDefault();
    setAddressPending(true);
    setAddressError('');
    try {
      const result = await postJson('/settings/mail/address', { address });
      if (!result.ok) {
        setAddressError((result.data as { error?: string }).error || 'The address was not saved. Check it and try again.');
        return;
      }
      const saved = result.data as { key: string; value: string };
      patch({ mailSelfAddress: saved.value });
      setAddressNotice(saved.value ? 'Your mail address is saved.' : 'Your mail address is cleared.');
    } catch {
      setAddressError('The desk could not be reached just now. Your typing is kept; try again.');
    } finally {
      setAddressPending(false);
    }
  }

  const workbookState = workbookPath
    ? <>Watching <b>{workbookPath.replace(/\\/g, '/').split('/').pop()}</b>{typeof excel.rowsSeen === 'number' ? `, ${excel.rowsSeen} rows` : ''}</>
    : 'No sales workbook is connected.';
  const calendarState = (calendar.state === undefined || calendar.state === 'empty')
    ? 'No calendar is connected.'
    : 'Reading your calendar.';
  const mailOn = Boolean(doc.settings.mail_enabled);
  const mailState = mailOn
    ? 'On. Only the headers of the .eml files in the folder are read.'
    : 'Off. Nothing is read.';

  return (
    <SectionCard id="sources" title="Workbook, calendar and mail">
      <div className="settings-block">
        <div className="setting-row source-setting-row">
          <span className="setting-label">Workbook<br /><span className="empty">{workbookState}</span></span>
          <div className="source-row-controls">
            <details className="source-editor" id="editor-workbook" ref={workbookEditor}>
              <summary className="btn btn-secondary source-editor-summary">
                Edit<span className="source-editor-mark" aria-hidden="true">+</span>
              </summary>
              <div className="source-editor-panel">
                <div className="cardrow">
                  <Button tone="secondary" pending={workbookPending} failed={Boolean(pickError)} pendingLabel="Opening the workbook picker..." onClick={() => void openWorkbook()}>
                    {workbookPath ? 'Change' : 'Open a workbook'}
                  </Button>
                  <Button tone="secondary" onClick={openMapping}>Data mapping</Button>
                </div>
                <p className="empty" role={pickError ? 'alert' : undefined}>{pickError}</p>
                <div id="workbook-mapping" className="source-mapping">
                  <p className="empty">Choose the worksheet and the columns that feed the pipeline.
                    Leave the worksheet on First sheet to clear a saved mapping.</p>
                  <form className="cardform source-editor-form" onSubmit={saveMapping}>
                    <label className="field-label" htmlFor="workbook-map-sheet">Worksheet</label>
                    <select
                      id="workbook-map-sheet"
                      name="sheet"
                      value={sheet}
                      onChange={(event) => setSheet(event.target.value)}
                    >
                      <option value="">First sheet (automatic)</option>
                      {sheets.map((name) => <option key={name} value={name}>{name}</option>)}
                    </select>
                    <datalist id="workbook-headers">
                      {headers.map((name) => <option key={name} value={name} />)}
                    </datalist>
                    {ROLE_FIELDS.map(([role, label]) => (
                      <span key={role} className="source-mapping-field">
                        <label className="field-label" htmlFor={`workbook-map-${role}`}>{label}</label>
                        <input
                          id={`workbook-map-${role}`}
                          type="text"
                          name={role}
                          value={columns[role] ?? ''}
                          list="workbook-headers"
                          autoComplete="off"
                          onChange={(event) => setColumns((all) => ({ ...all, [role]: event.target.value }))}
                        />
                      </span>
                    ))}
                    <Notice kind="alert" text={mappingError} />
                    <Button type="submit" tone="secondary" pending={mappingPending} failed={Boolean(mappingError)} pendingLabel="Saving the mapping and re-testing...">
                      Save mapping and re-test
                    </Button>
                  </form>
                  <Notice kind="status" text={mappingNotice} />
                </div>
              </div>
            </details>
          </div>
        </div>
        <div className="setting-row source-setting-row">
          <span className="setting-label">Calendar<br /><span className="empty">{calendarState}</span></span>
          <div className="source-row-controls">
            <details className="source-editor" id="editor-calendar">
              <summary className="btn btn-secondary source-editor-summary">
                Edit<span className="source-editor-mark" aria-hidden="true">+</span>
              </summary>
              <div className="source-editor-panel">
                <p className="empty">Pick a calendar file (.ics or JSON), paste its full
                  path, or upload a copy. <a href="/walkthrough/calendar">Setup guide</a>
                  explains both ways in.</p>
                <form className="cardform source-editor-form" onSubmit={(event) => {
                  event.preventDefault();
                  void calendarPathSave(calendarPath);
                }}
                >
                  <label className="field-label" htmlFor="calendar-path">Calendar file path</label>
                  <input
                    id="calendar-path"
                    type="text"
                    name="path"
                    value={calendarPath}
                    placeholder="Full path to the calendar file"
                    autoComplete="off"
                    onChange={(event) => setCalendarPath(event.target.value)}
                  />
                  <Button type="submit" tone="secondary" pending={calendarPending === 'path'} failed={Boolean(calendarError)} pendingLabel="Saving the calendar path...">
                    Use this path
                  </Button>
                </form>
                <form className="cardform source-editor-form" onSubmit={uploadCalendar}>
                  <label className="field-label" htmlFor="calendar-file">Upload calendar file</label>
                  <input
                    id="calendar-file"
                    type="file"
                    accept=".ics,.json,text/calendar,application/json"
                    ref={fileInput}
                  />
                  <Button type="submit" tone="secondary" pending={calendarPending === 'upload'} failed={Boolean(calendarError)} pendingLabel="Uploading the calendar file...">
                    Upload this file
                  </Button>
                </form>
                <div className="cardrow source-editor-actions">
                  <Button tone="secondary" pending={calendarPending === 'pick'} failed={Boolean(calendarError)} pendingLabel="Opening the file picker..." onClick={() => void calendarAction('pick')}>
                    Pick a file
                  </Button>
                  <Button tone="secondary" pending={calendarPending === 'retest'} failed={Boolean(calendarError)} pendingLabel="Re-testing the calendar..." onClick={() => void calendarAction('retest')}>
                    Re-test
                  </Button>
                  <Button tone="secondary" pending={calendarPending === 'reset'} failed={Boolean(calendarError)} pendingLabel="Resetting the calendar..." onClick={() => void calendarAction('reset')}>
                    Reset
                  </Button>
                </div>
                <Notice kind="alert" text={calendarError} id="calendar-note" />
                <Notice kind="status" text={calendarNotice} />
              </div>
            </details>
          </div>
        </div>
        <div className="setting-row source-setting-row">
          <span className="setting-label">Mail<br /><span className="empty">{mailState}</span></span>
          <div className="source-row-controls">
            <ToggleRow
              settingKey="mail_enabled"
              value={mailOn}
              pending={pendingKey === 'mail_enabled'}
              failed={Boolean(toggleError)}
              onToggle={() => toggle('mail_enabled', mailOn)}
            />
            <details className="source-editor" id="editor-mail">
              <summary className="btn btn-secondary source-editor-summary">
                Edit<span className="source-editor-mark" aria-hidden="true">+</span>
              </summary>
              <div className="source-editor-panel">
                <p>The desk reads one folder of exported .eml files and only their headers
                  (From, To, Cc, Subject, Date, Message-ID, In-Reply-To). Bodies are
                  discarded as the file is read and nothing is sent to any model. Reply
                  drafts you accept are written to the local outbox folder for you to send
                  yourself. With the switch off, no watcher runs and no mail cards are
                  created. <a href="/mail">Open the mail page</a> to see the digest once it is on.</p>
                <form className="cardform source-editor-form" onSubmit={saveAddress}>
                  <label className="field-label" htmlFor="mail-self-address">Your mail address</label>
                  <input
                    id="mail-self-address"
                    type="text"
                    name="address"
                    value={address}
                    placeholder="you@company.com"
                    autoComplete="off"
                    onChange={(event) => setAddress(event.target.value)}
                  />
                  <Notice kind="alert" text={addressError} />
                  <Button type="submit" tone="secondary" pending={addressPending} failed={Boolean(addressError)} pendingLabel="Saving your mail address...">
                    Save address
                  </Button>
                </form>
                <Notice kind="status" text={addressNotice} />
                <p className="empty">The address is how the desk recognises your own replies (the
                  address inside the From header), so threads you already answered stop
                  producing follow-up cards. With no address set, self-detection is simply
                  off: the digest works, follow-up cards are not filed.</p>
              </div>
            </details>
          </div>
        </div>
      </div>
      <OutlookAlertsBlock doc={doc} patch={patch} toggle={toggle} pendingKey={pendingKey} toggleError={toggleError} />
      <CalendarRemindersBlock doc={doc} patch={patch} toggle={toggle} pendingKey={pendingKey} toggleError={toggleError} />
    </SectionCard>
  );
}

/** The Your tools section: the mail folder and the three source rows. */
export default function YourTools(props: SectionProps) {
  return (
    <div className="settings-section" data-settings-section="tools" id="tools">
      <p className="settings-section-title">Your tools</p>
      <MailFolderCard {...props} />
      <SourcesCard {...props} />
    </div>
  );
}
