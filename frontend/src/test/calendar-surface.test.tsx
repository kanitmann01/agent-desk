// The Calendar surface's component suite (037-6): every source state has
// honest copy, the week keeps Prep and the conflict mark, and each source
// action posts to the endpoint that already exists.
import { cleanup, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import CalendarApp, { type CalendarDocument } from '../calendar/CalendarApp';

function response(data: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => data,
  } as Response;
}

function calendarDocument(overrides: Partial<CalendarDocument> = {}): CalendarDocument {
  return {
    configured: true,
    state: 'healthy',
    cause: '',
    path: 'C:/Users/manager/OneDrive/agent-desk/calendar_sync.json',
    generatedAt: '2026-12-07T08:00:00+00:00',
    today: [
      {
        id: 'evt-1',
        subject: 'Q4 pipeline review',
        start: '2026-12-07T14:00:00+00:00',
        end: '2026-12-07T15:00:00+00:00',
        time: '14:00 to 15:00',
        location: 'Room Beaufort',
        attendees: 6,
        conflict: true,
        prep: ['Open the pipeline sheet', 'Read the Q4 notes'],
      },
    ],
    week: [
      {
        date: '2026-12-07',
        label: 'Monday, 07 December',
        events: [
          {
            id: 'evt-1',
            subject: 'Q4 pipeline review',
            start: '2026-12-07T14:00:00+00:00',
            end: '2026-12-07T15:00:00+00:00',
            time: '14:00 to 15:00',
            location: 'Room Beaufort',
            attendees: 6,
            conflict: true,
            prep: ['Open the pipeline sheet'],
          },
        ],
      },
      {
        date: '2026-12-08',
        label: 'Tuesday, 08 December',
        events: [
          {
            id: 'evt-2',
            subject: 'Vendor call',
            start: '2026-12-08T10:00:00+00:00',
            end: '2026-12-08T11:00:00+00:00',
            time: '10:00 to 11:00',
            location: '',
            attendees: 0,
            conflict: false,
            prep: [],
          },
        ],
      },
    ],
    notice: '',
    noticeKind: 'status',
    offline: false,
    ...overrides,
  };
}

/** One fetch stub: GET /calendar answers the document, actions answer ok. */
function stubFetch(doc: CalendarDocument = calendarDocument()) {
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    if (url.startsWith('/calendar') && (!init?.method || init.method === 'GET')) {
      return response(doc);
    }
    return response({ ok: true, ran: true });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

beforeEach(() => {
  window.history.replaceState({}, '', '/calendar');
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  document.title = 'Nexuus Bot';
  window.history.replaceState({}, '', '/');
});

describe('the calendar page', () => {
  it('renders the week with Prep and the conflict mark under the house title', async () => {
    stubFetch();
    render(<CalendarApp />);
    await screen.findByRole('heading', { level: 1, name: 'Calendar' });
    expect(document.title).toBe('Calendar, Nexuus Bot');
    expect(screen.getByRole('link', { name: 'Calendar' }))
      .toHaveAttribute('aria-current', 'page');

    const today = screen.getByRole('heading', { name: 'Today' }).closest('section');
    expect(within(today as HTMLElement).getByText('Q4 pipeline review')).toBeInTheDocument();
    expect(within(today as HTMLElement).getByText('Overlaps another meeting')).toBeInTheDocument();
    expect(within(today as HTMLElement).getByText('Read the Q4 notes')).toBeInTheDocument();

    const week = screen.getByRole('heading', { name: 'This week' }).closest('section');
    expect(within(week as HTMLElement).getByText('Tuesday, 08 December')).toBeInTheDocument();
    expect(within(week as HTMLElement).getByText('Vendor call')).toBeInTheDocument();
    expect(document.querySelectorAll('[data-calendar-day]')).toHaveLength(2);
  });

  it('shows the notice a redirect carried, and asks for it with the read', async () => {
    window.history.replaceState({}, '', '/calendar?notice=Calendar%20saved');
    const fetchMock = stubFetch(calendarDocument({
      notice: 'Calendar saved', noticeKind: 'status',
    }));
    render(<CalendarApp />);
    expect(await screen.findByText('Calendar saved')).toBeInTheDocument();
    // The Shell reads its own loop first, so the calendar read is not call 0.
    expect(fetchMock.mock.calls.map(([url]) => url))
      .toContain('/calendar?notice=Calendar%20saved');
  });

  it('routes /calendar to the calendar surface', async () => {
    window.history.replaceState({}, '', '/calendar');
    stubFetch();
    const { default: App } = await import('../App');
    render(<App />);
    // The loading card also carries a Calendar h1, so wait for the week,
    // which only the read page renders, before asserting on the page.
    expect(await screen.findByRole('heading', { level: 2, name: 'Today' }))
      .toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 1, name: 'Calendar' }))
      .toBeInTheDocument();
  });

  it('links Connect Outlook to the server control and posts Retest', async () => {
    const fetchMock = stubFetch();
    const user = userEvent.setup();
    render(<CalendarApp />);
    await screen.findByRole('heading', { level: 1, name: 'Calendar' });

    expect(screen.getByRole('link', { name: 'Connect Outlook' }))
      .toHaveAttribute('href', '/sources/calendar-bridge/microsoft/connect');

    await user.click(screen.getByRole('button', { name: 'Retest' }));
    expect(await screen.findByText('Re-tested the calendar just now.')).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      '/sources/calendar-bridge/retest',
      expect.objectContaining({ method: 'POST' }),
    );
    // The action re-reads the document it changed.
    expect(fetchMock.mock.calls.filter(([url]) => url === '/calendar')).toHaveLength(2);
  });

  it('posts Fetch now to the feeder endpoint', async () => {
    const fetchMock = stubFetch();
    const user = userEvent.setup();
    render(<CalendarApp />);
    await screen.findByRole('heading', { level: 1, name: 'Calendar' });

    await user.click(screen.getByRole('button', { name: 'Fetch now' }));
    expect(await screen.findByText('Fetched the calendar reminders just now.'))
      .toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      '/settings/calendar/fetch-now',
      expect.objectContaining({ method: 'POST' }),
    );
  });

  it('uploads the chosen file to the bridge', async () => {
    const fetchMock = stubFetch();
    const user = userEvent.setup();
    render(<CalendarApp />);
    await screen.findByRole('heading', { level: 1, name: 'Calendar' });

    const file = new File(['BEGIN:VCALENDAR'], 'calendar.ics', { type: 'text/calendar' });
    await user.upload(screen.getByLabelText('Upload calendar file'), file);
    await user.click(screen.getByRole('button', { name: 'Upload this file' }));
    expect(await screen.findByText('The calendar file is saved; the desk reads it now.'))
      .toBeInTheDocument();
    const [, init] = fetchMock.mock.calls.find(
      ([url]) => url === '/sources/calendar-bridge/upload',
    ) as [string, RequestInit];
    expect(init.method).toBe('POST');
    expect((init.body as File).name).toBe('calendar.ics');
  });

  it('keeps a refusal sentence and does not invent a successful upload', async () => {
    const fetchMock = vi.fn(async (url: string) => {
      if (url === '/calendar') return response(calendarDocument());
      return response({ error: 'That file is not a calendar document.' }, 400);
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    render(<CalendarApp />);
    await screen.findByRole('heading', { level: 1, name: 'Calendar' });

    await user.upload(
      screen.getByLabelText('Upload calendar file'),
      new File(['not a calendar'], 'notes.ics', { type: 'text/calendar' }),
    );
    await user.click(screen.getByRole('button', { name: 'Upload this file' }));
    expect(await screen.findByText('That file is not a calendar document.'))
      .toBeInTheDocument();
    expect(screen.queryByText('The calendar file is saved; the desk reads it now.'))
      .toBeNull();
  });
});

describe('the source states', () => {
  it('says reading is unavailable when there is no bridge (off)', async () => {
    stubFetch(calendarDocument({
      configured: false, state: 'off', offline: true, today: [], week: [],
    }));
    render(<CalendarApp />);
    expect(await screen.findByText(/Calendar reading is not available on this machine/))
      .toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'This week' })).toBeNull();
  });

  it('says reading is turned off in settings (disabled)', async () => {
    stubFetch(calendarDocument({
      state: 'disabled', offline: true, today: [], week: [],
    }));
    render(<CalendarApp />);
    expect(await screen.findByText(/Calendar reading is turned off in settings/))
      .toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Turn it back on' }))
      .toHaveAttribute('href', '/settings#tools');
    expect(screen.queryByRole('heading', { name: 'This week' })).toBeNull();
  });

  it('shows a stale cause but keeps the day it still describes', async () => {
    stubFetch(calendarDocument({
      state: 'stale',
      cause: 'The calendar file is 12 hours old.',
    }));
    render(<CalendarApp />);
    expect(await screen.findByText('The calendar file is 12 hours old.'))
      .toBeInTheDocument();
    expect(screen.getAllByText('Q4 pipeline review').length).toBeGreaterThan(0);
    expect(screen.getByRole('heading', { name: 'This week' })).toBeInTheDocument();
  });

  it('shows the unreadable cause instead of a week', async () => {
    stubFetch(calendarDocument({
      state: 'unreadable',
      cause: "Can't read the calendar file: it is not JSON or an .ics document.",
      today: [], week: [],
    }));
    render(<CalendarApp />);
    expect(await screen.findByText(/Can't read the calendar file/)).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'This week' })).toBeNull();
  });

  it('offers the connection path when no calendar is connected (empty)', async () => {
    stubFetch(calendarDocument({
      state: 'empty', today: [], week: [],
    }));
    render(<CalendarApp />);
    expect(await screen.findByText(/No calendar is connected yet/)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Connect your calendar' }))
      .toHaveAttribute('href', '/walkthrough/calendar');
  });
});
