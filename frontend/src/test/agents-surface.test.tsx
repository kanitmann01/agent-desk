// The Agents surface's component suite (037-13): the roster renders every
// entry with its own run form, a submit posts the existing run endpoint and
// the page follows the run, and a refusal keeps the typed brief.
import { act, cleanup, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import AgentsApp from '../agents/AgentsApp';
import type { AgentRun, AgentsDocument } from '../agents/types';

interface Deferred<T> {
  promise: Promise<T>;
  release: (value: T) => void;
}

function deferred<T>(): Deferred<T> {
  let release: (value: T) => void = () => {};
  const promise = new Promise<T>((resolve) => { release = resolve; });
  return { promise, release };
}

function response(data: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => data,
  } as Response;
}

function runRow(overrides: Partial<AgentRun> = {}): AgentRun {
  return {
    id: 1,
    agentId: 'worksheet-brief',
    brief: 'a brief',
    status: 'ok',
    cause: '',
    reply: '',
    artifact: null,
    facts: [],
    feedback: '',
    feedbackTs: null,
    createdTs: 1_700_000_000,
    ...overrides,
  };
}

function agentsDocument(overrides: Partial<AgentsDocument> = {}): AgentsDocument {
  return {
    version: 'test',
    roster: [
      {
        id: 'worksheet-brief',
        name: 'Worksheet brief',
        blurb: 'A short briefing about the watched workbook.',
      },
      {
        id: 'deck-outline',
        name: 'Deck outline',
        blurb: 'An outline for a deck.',
      },
    ],
    runs: [],
    historyAvailable: true,
    live: false,
    packs: [],
    endpointReady: true,
    endpointSentence: '',
    researchReady: true,
    researchSentence: '',
    deck: { topic: '', ideas: '', template: '', recipe: '', variant: '' },
    notice: '',
    noticeKind: 'status',
    typedAgent: '',
    typedBrief: '',
    typedIdeas: '',
    ...overrides,
  };
}

const runAnswer = {
  id: 11,
  agent: 'worksheet-brief',
  status: 'running',
  cause: '',
  reply: '',
  artifact: null,
  facts: [],
};

beforeEach(() => {
  window.history.replaceState({}, '', '/');
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.history.replaceState({}, '', '/');
});

describe('the roster', () => {
  it('renders every roster entry with its own form', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => response(agentsDocument())));
    render(<AgentsApp />);
    await screen.findByRole('heading', { level: 1, name: 'Agents' });

    const roster = agentsDocument().roster;
    expect(document.querySelectorAll('form.cardform')).toHaveLength(roster.length);
    for (const agent of roster) {
      const card = document.getElementById(`agent-${agent.id}`);
      expect(card).not.toBeNull();
      expect(within(card as HTMLElement)
        .getByRole('heading', { name: agent.name })).toBeInTheDocument();
      expect(within(card as HTMLElement)
        .getByRole('textbox', { name: 'Brief' })).toBeInTheDocument();
      expect(within(card as HTMLElement)
        .getByRole('button', { name: `Run ${agent.name}` })).toBeInTheDocument();
    }
  });

  it('keeps a refusal\'s typed brief and notice from the address', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => response(agentsDocument({
      typedAgent: 'worksheet-brief',
      typedBrief: 'the words I typed',
      notice: 'Type a brief first: the box was empty, so nothing was run.',
      noticeKind: 'alert',
    }))));
    render(<AgentsApp />);
    await screen.findByRole('heading', { level: 1, name: 'Agents' });

    const card = document.getElementById('agent-worksheet-brief') as HTMLElement;
    expect(within(card).getByRole('textbox', { name: 'Brief' }))
      .toHaveValue('the words I typed');
    expect(screen.getByRole('alert'))
      .toHaveTextContent('Type a brief first: the box was empty, so nothing was run.');
    // The other roster entry does not inherit words typed for this one.
    const other = document.getElementById('agent-deck-outline') as HTMLElement;
    expect(within(other).getByRole('textbox', { name: 'Brief' })).toHaveValue('');
  });
});

describe('running an agent', () => {
  it('shows the in-flight state while the run is being posted', async () => {
    const user = userEvent.setup();
    const pending = deferred<Response>();
    vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL) => (
      String(input) === '/agents/run'
        ? pending.promise
        : Promise.resolve(response(agentsDocument()))
    )));
    render(<AgentsApp />);
    await screen.findByRole('heading', { level: 1, name: 'Agents' });

    const card = document.getElementById('agent-worksheet-brief') as HTMLElement;
    await user.type(within(card).getByRole('textbox', { name: 'Brief' }), 'the Q3 review');
    await user.click(within(card).getByRole('button', { name: 'Run Worksheet brief' }));

    expect(await within(card).findByRole('button', { name: 'Running Worksheet brief...' }))
      .toHaveAttribute('aria-busy', 'true');

    await act(async () => {
      pending.release(response({ ...runAnswer, status: 'ok' }));
    });
    expect(within(card).getByRole('textbox', { name: 'Brief' })).toHaveValue('');
    expect(await screen.findByText('Ran Worksheet brief.')).toBeInTheDocument();
  });

  it('posts the brief to the existing endpoint and follows the run', async () => {
    const user = userEvent.setup();
    let reads = 0;
    const fetchMock = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
      if (String(input) === '/agents/run') return response(runAnswer);
      reads += 1;
      return response(reads === 1
        ? agentsDocument()
        : agentsDocument({
          live: true,
          runs: [runRow({ id: runAnswer.id, status: 'running' })],
        }));
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<AgentsApp />);
    await screen.findByRole('heading', { level: 1, name: 'Agents' });

    const card = document.getElementById('agent-worksheet-brief') as HTMLElement;
    await user.type(within(card).getByRole('textbox', { name: 'Brief' }), 'the Q3 review');
    await user.click(within(card).getByRole('button', { name: 'Run Worksheet brief' }));

    const post = fetchMock.mock.calls.find(([url]) => String(url) === '/agents/run');
    expect(post).toBeDefined();
    expect(post?.[1]).toMatchObject({ method: 'POST' });
    expect(JSON.parse(String(post?.[1]?.body))).toEqual({
      agent: 'worksheet-brief',
      brief: 'the Q3 review',
    });
    expect(await screen.findByText('Started Worksheet brief. Following it until it finishes.'))
      .toBeInTheDocument();
    // The page re-read the document and now shows the run it is following.
    expect(await screen.findByText(/Following Worksheet brief/)).toBeInTheDocument();
    expect(fetchMock.mock.calls.filter(([url]) => String(url) === '/agents').length)
      .toBeGreaterThanOrEqual(2);
    // Every read of the agents document asks for JSON, so the server's
    // no-bundle page never answers a request from the SPA.
    for (const [url, init] of fetchMock.mock.calls) {
      if (String(url) !== '/agents') continue;
      const headers = init?.headers as Record<string, string> | undefined;
      expect(headers?.Accept).toBe('application/json');
    }
  });

  it('keeps the roster and typed briefs when a re-read fails', async () => {
    const user = userEvent.setup();
    let runPosted = false;
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      if (String(input) === '/agents/run') {
        runPosted = true;
        return response(runAnswer);
      }
      return runPosted ? response({}, 500) : response(agentsDocument());
    }));
    render(<AgentsApp />);
    await screen.findByRole('heading', { level: 2, name: 'The roster' });

    const other = document.getElementById('agent-deck-outline') as HTMLElement;
    await user.type(within(other).getByRole('textbox', { name: 'Brief' }), 'keep these words');
    const card = document.getElementById('agent-worksheet-brief') as HTMLElement;
    await user.type(within(card).getByRole('textbox', { name: 'Brief' }), 'run this');
    await user.click(within(card).getByRole('button', { name: 'Run Worksheet brief' }));

    // The failed follow keeps the last document up and says so inline.
    expect(await screen.findByRole('alert'))
      .toHaveTextContent('The agents could not be read. Try again.');
    expect(screen.getByRole('heading', { level: 2, name: 'The roster' })).toBeInTheDocument();
    expect(within(other).getByRole('textbox', { name: 'Brief' })).toHaveValue('keep these words');
  });

  it('keeps the typed brief when the run is refused', async () => {
    const user = userEvent.setup();
    const refusal = 'Type a brief first: the box was empty, so nothing was run.';
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => (
      String(input) === '/agents/run'
        ? response({ error: refusal }, 400)
        : response(agentsDocument())
    )));
    render(<AgentsApp />);
    await screen.findByRole('heading', { level: 1, name: 'Agents' });

    const card = document.getElementById('agent-worksheet-brief') as HTMLElement;
    const brief = within(card).getByRole('textbox', { name: 'Brief' });
    await user.type(brief, 'keep these words');
    await user.click(within(card).getByRole('button', { name: 'Run Worksheet brief' }));

    expect(await within(card).findByRole('alert')).toHaveTextContent(refusal);
    expect(brief).toHaveValue('keep these words');
  });
});

describe('the route', () => {
  it('mounts at /agents beside the shared rail', async () => {
    window.history.replaceState({}, '', '/agents');
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => (
      String(input) === '/agents' ? response(agentsDocument()) : response({})
    )));
    const { default: App } = await import('../App');
    render(<App />);

    // The loading card also carries an "Agents" heading, so wait for the
    // roster, which only the read page renders, before asserting on it.
    expect(await screen.findByRole('heading', { level: 2, name: 'The roster' }))
      .toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 1, name: 'Agents' })).toBeInTheDocument();
    expect(screen.getByRole('navigation', { name: 'Main' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Agents' })).toHaveAttribute('aria-current', 'page');
  });
});
