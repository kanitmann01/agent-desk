// Ticket 05: the workbook card draws the reading the server already drew:
// its appended elements through the same view the plugin card uses, the
// receipt line with the server's own words, and nothing at all when there is
// no reading to draw.
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import TrackerCard from '../dashboard/TrackerCard';
import PluginCardView from '../dashboard/PluginCardView';
import type { PluginCard, PluginElement } from '../types';

const NOOP_REFETCH = async () => {};
const NOOP_EXPIRED = () => {};

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const TRACKER = {
  name: 'Q4 bookings',
  value: '12,400',
  unit: 'GBP',
  delta: '-8%',
  direction: 'down',
  points: [12, 11, 10, 9],
  file: 'reports/q4-bookings.xlsx',
};

// The reading the workbook family appends: two text elements, a checklist of
// the rows worth selecting, and one element of a kind this build has no view
// for (a newer server, a family added later).
const READING_CARD: PluginCard = {
  id: 'excel-report~q4',
  title: 'Q4 bookings',
  version: '0.1.0',
  pilot: false,
  state: 'enabled',
  freshness: 'fresh',
  cause: '',
  pluginId: 'excel-report',
  instanceId: 'q4',
  payload: {
    tracker: TRACKER,
    elements: [
      { kind: 'text', label: 'Reading', text: 'Booked is 18 rows behind last month, and West carries most of it.' },
      { kind: 'text', label: 'Chart', text: 'Booked by Region, drawn as a bar chart.' },
      {
        kind: 'checklist',
        title: 'Rows worth selecting',
        items: [{ text: 'Row 12: West' }, { text: 'Row 19: North' }],
      },
      { kind: 'mystery', label: 'Newer', text: 'A kind this build does not draw.' } as unknown as PluginElement,
    ],
    insight: {
      status: 'ok',
      source: 'local',
      preferences: ['chart'],
      note: 'Only the rows under the chart were looked at.',
      blocks: [
        { kind: 'receipts', text: "Used: your chart preference · memory (2 notes) · this card's rows." },
        { kind: 'note', text: 'Only the rows under the chart were looked at.' },
      ],
      press: null,
    },
  },
};

describe('the workbook card draws the reading', () => {
  it('names a time-axis column chart by its first and last labels', () => {
    render(<TrackerCard card={{
      ...READING_CARD,
      payload: {
        ...READING_CARD.payload!,
        tracker: {
          ...TRACKER,
          chart: 'column',
          axis: 'time',
          labels: ['Jan', 'Feb', 'Mar', 'Apr'],
          points: [1, 2, 3, 4],
        },
      },
    }} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);
    expect(screen.getByRole('img', { name: 'Jan to Apr' })).toBeInTheDocument();
    expect(screen.getByText('Jan')).toBeInTheDocument();
    expect(screen.getByText('Apr')).toBeInTheDocument();
  });

  it('renders the appended elements and the resolved lines under the figure', () => {
    render(<TrackerCard card={READING_CARD} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);

    expect(screen.getByText('Booked is 18 rows behind last month, and West carries most of it.')).toBeInTheDocument();
    expect(screen.getByText('Booked by Region, drawn as a bar chart.')).toBeInTheDocument();
    expect(screen.getByText('Rows worth selecting')).toBeInTheDocument();
    expect(screen.getByText('Row 12: West')).toBeInTheDocument();
    expect(screen.getByText('Row 19: North')).toBeInTheDocument();
    expect(
      screen.getByText("Used: your chart preference · memory (2 notes) · this card's rows."),
    ).toBeInTheDocument();
    // A note block prints the server's sentence as it came; there is no
    // second phrase table in this build to disagree with it.
    expect(screen.getByText('Only the rows under the chart were looked at.')).toBeInTheDocument();
    // An unknown kind draws nothing rather than an empty box.
    expect(screen.queryByText('A kind this build does not draw.')).toBeNull();
  });

  it('prints the defaults line the server resolved when no preference changed the reading', () => {
    const card: PluginCard = {
      ...READING_CARD,
      payload: {
        tracker: TRACKER,
        elements: [{ kind: 'text', label: 'Reading', text: 'Two regions carry the whole quarter.' }],
        insight: {
          status: 'ok',
          source: 'local',
          note: '',
          blocks: [{ kind: 'receipts', text: "Used the defaults; read only this card's rows." }],
          press: null,
        },
      },
    };
    render(<TrackerCard card={card} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);

    expect(screen.getByText('Two regions carry the whole quarter.')).toBeInTheDocument();
    expect(screen.getByText("Used the defaults; read only this card's rows.")).toBeInTheDocument();
    // The server resolved the line; this build draws one paragraph per block
    // and never a second line of its own.
    expect(screen.getAllByText(/^Used/)).toHaveLength(1);
  });

  it('names every input the defaults read, and counts memory the way the server does', () => {
    const card: PluginCard = {
      ...READING_CARD,
      payload: {
        tracker: TRACKER,
        elements: [{ kind: 'text', label: 'Reading', text: 'Dana is still waiting on the forecast.' }],
        insight: {
          status: 'ok',
          source: 'local',
          note: '',
          blocks: [{ kind: 'receipts', text: 'Used the defaults; read memory (1 note) and this calendar.' }],
          press: null,
        },
      },
    };
    render(<TrackerCard card={card} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);

    expect(screen.getByText('Used the defaults; read memory (1 note) and this calendar.')).toBeInTheDocument();
  });

  it('leaves an attention card exactly as it was', () => {
    const card: PluginCard = {
      id: 'excel-report~q4',
      title: 'Q4 bookings',
      version: '0.1.0',
      pilot: false,
      state: 'attention',
      freshness: 'attention',
      cause: 'The workbook reports/q4-bookings.xlsx moved. Point the tracker at it again.',
      payload: null,
    };
    render(<TrackerCard card={card} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);

    expect(
      screen.getByText('The workbook reports/q4-bookings.xlsx moved. Point the tracker at it again.'),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Set up' })).toBeInTheDocument();
    expect(screen.queryByText(/^Used/)).toBeNull();
  });
});

const CLASSIC_TRACKER = {
  name: 'Q4 bookings',
  value: '9270950',
  unit: 'USD',
  delta: '+18850',
  direction: 'up',
  points: [1, 2, 3, 4],
  file: 'reports/q4-bookings.xlsx',
  goal: { value: '5000000', unit: 'USD' },
  paceNote: '6 weeks left in the quarter',
};

const CLASSIC_CARD: PluginCard = {
  id: 'excel-report~q4',
  title: 'Q4 bookings',
  version: '0.1.0',
  pilot: false,
  state: 'enabled',
  freshness: 'fresh',
  cause: '',
  pluginId: 'excel-report',
  instanceId: 'q4',
  payload: {
    tracker: CLASSIC_TRACKER,
    elements: [
      { kind: 'metric', label: 'Value', value: '9270950' },
      { kind: 'delta', label: 'Change', value: '+18850', direction: 'up' },
      { kind: 'text', label: 'Workbook', text: 'reports/q4-bookings.xlsx' },
      { kind: 'text', label: 'Pace', text: '6 weeks left in the quarter' },
      { kind: 'sparkline', label: 'History', points: [1, 2, 3, 4] },
      { kind: 'text', label: 'Trend', text: 'Amount rose from 1 to 9 over 4 readings.' },
      { kind: 'text', label: 'Split', text: 'West carries most of the quarter.' },
    ],
    insight: {
      status: 'ok',
      source: 'local',
      note: '',
      blocks: [{ kind: 'receipts', text: "Used the defaults; read only this card's rows." }],
      press: null,
    },
  },
};

describe('the tracker tile owns its face', () => {
  it('draws the value once and skips the elements that restate the tile', () => {
    render(<TrackerCard card={CLASSIC_CARD} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);

    expect(document.querySelectorAll('.figure')).toHaveLength(1);
    expect(document.querySelector('.figure')).toHaveTextContent('9,270,950');
    expect(screen.queryByText('Value')).toBeNull();
    expect(screen.queryByText('Change')).toBeNull();
    expect(screen.queryByText('Workbook')).toBeNull();
    expect(screen.queryByText('Pace')).toBeNull();
    // The History sparkline was one of the restating elements; only the
    // tile's own trend chart remains.
    expect(screen.queryByLabelText('History')).toBeNull();
    expect(document.querySelectorAll('.spark svg')).toHaveLength(1);
    // The change is grouped for display, not the raw wire string.
    expect(screen.getByText('+18,850')).toBeInTheDocument();
    expect(screen.queryByText('+18850')).toBeNull();
    expect(screen.getByText(/of 5,000,000 USD/)).toBeInTheDocument();
    // The chip is a scroll well, so it is focusable and titled.
    const chip = document.querySelector('.delta-chip');
    expect(chip).toHaveAttribute('title', 'Change: +18,850');
    expect(chip).toHaveAttribute('tabindex', '0');
  });

  it('draws the reading once, as one separate block with a native disclosure', () => {
    render(<TrackerCard card={CLASSIC_CARD} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);

    expect(screen.getByText('What this reading says')).toBeInTheDocument();
    expect(screen.getAllByText('Amount rose from 1 to 9 over 4 readings.')).toHaveLength(1);
    expect(screen.getAllByText('West carries most of the quarter.')).toHaveLength(1);
    expect(screen.getByText('More of this reading')).toBeInTheDocument();
    const details = document.querySelector('details.tracker-reading-more');
    expect(details).not.toBeNull();
    expect(details?.textContent).toContain("Used the defaults; read only this card's rows.");
  });

  it('names its total, the sheet it read and the read clock', () => {
    // #04: the tracker card states the total (not a delta), the sheet it
    // read, and the clock time of that read.
    const card: PluginCard = {
      ...CLASSIC_CARD,
      payload: {
        ...CLASSIC_CARD.payload!,
        tracker: {
          ...CLASSIC_TRACKER,
          sheet: 'Declared first',
          readAt: 1_700_086_400,
        },
      },
    };
    render(<TrackerCard card={card} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);

    expect(screen.getByText('Total')).toBeInTheDocument();
    const foot = document.querySelector('.cell-foot') as HTMLElement;
    expect(foot).toHaveTextContent('Declared first');
    expect(foot).toHaveTextContent(/read/);
    expect(foot.querySelector('time[datetime="2023-11-15T22:13:20.000Z"]')).not.toBeNull();
  });

  it('leaves an excel-report wizard face untouched in the tracker card', () => {
    const card: PluginCard = {
      ...CLASSIC_CARD,
      id: 'excel-report~wiz',
      payload: {
        ...CLASSIC_CARD.payload!,
        face: 'ui-schema',
        elements: [{ kind: 'metric', label: 'Value', value: '42' }],
      },
    };
    render(<TrackerCard card={card} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);

    // The chosen face's own Value element is not the classic restating
    // metric, so it is drawn rather than filtered, and the Edit control
    // stays reachable.
    expect(screen.getByText('42')).toBeInTheDocument();
    expect(screen.getByText('Value')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Edit' })).toBeInTheDocument();
    // One face per card: the classic figure must not draw above the
    // chosen face, so neither its grouped value nor its spark remains.
    expect(document.querySelectorAll('.figure')).toHaveLength(0);
    expect(document.querySelectorAll('.spark svg')).toHaveLength(0);
    expect(screen.queryByText('9,270,950')).toBeNull();
  });

  it('still draws a wizard tracker face through the generic elements', () => {
    const card: PluginCard = {
      id: 'kpi-scorecard~wiz',
      title: 'Wizard tracker',
      version: '1.0.0',
      pilot: false,
      state: 'enabled',
      freshness: 'fresh',
      cause: '',
      payload: {
        face: 'ui-schema',
        tracker: CLASSIC_TRACKER,
        elements: [{ kind: 'metric', label: 'Value', value: '42' }],
      },
    };
    render(<PluginCardView card={card} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);

    expect(screen.getByText('42')).toBeInTheDocument();
    expect(screen.getByText('Value')).toBeInTheDocument();
  });

  it('carries the receipts why drilldown inside the reading, through the shared markup (ticket 06)', () => {
    const card: PluginCard = {
      ...CLASSIC_CARD,
      payload: {
        ...CLASSIC_CARD.payload!,
        insight: {
          ...CLASSIC_CARD.payload!.insight!,
          blocks: [
            {
              kind: 'receipts',
              text: "Used: your chart preference · this card's rows.",
              why: [
                {
                  claim: 'Booked fell 18 rows behind last month.',
                  columns: ['Region', 'Booked'],
                  rule: 'mean shift larger than 2 standard deviations',
                },
              ],
            },
            { kind: 'note', text: 'Only the rows under the chart were looked at.' },
          ],
        },
      },
    };
    render(<TrackerCard card={card} onRefetch={NOOP_REFETCH} onExpired={NOOP_EXPIRED} />);

    expect(screen.getByText("Used: your chart preference · this card's rows.")).toBeInTheDocument();
    const details = document.querySelector('details.w-why');
    expect(details).not.toBeNull();
    expect(details?.querySelector('summary')).toHaveTextContent('Why');
    expect(details?.textContent).toContain('Booked fell 18 rows behind last month.');
    expect(details?.textContent).toContain('Columns: Region, Booked');
    expect(details?.textContent).toContain('Rule: mean shift larger than 2 standard deviations');
  });
});
