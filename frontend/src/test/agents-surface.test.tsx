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
    for (const agent of roster) {
      const card = document.getElementById(`agent-${agent.id}`);
      expect(card).not.toBeNull();
      expect((card as HTMLElement).querySelectorAll('form.cardform')).toHaveLength(1);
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

function postCalls(fetchMock: ReturnType<typeof vi.fn>) {
  return fetchMock.mock.calls.filter(([, init]) => (init as RequestInit | undefined)?.method === 'POST');
}

describe('the presentation deck form', () => {
  const packs = [{
    id: 'starter',
    name: 'Starter',
    variants: ['dark', 'light'],
    thumbs: ['dark', 'light'],
    recipes: ['briefing', 'qbr'],
    recipeLabels: { briefing: 'Generic briefing', qbr: 'QBR' },
  }];

  it('renders the remembered topic, pick and direction', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => response(agentsDocument({
      packs,
      deck: {
        topic: 'Quarterly review', ideas: 'five slides',
        template: 'starter', recipe: 'qbr', variant: 'light',
      },
      researchReady: false,
      researchSentence: 'Web research needs a provider URL in settings.',
    }))));
    render(<AgentsApp />);
    await screen.findByRole('heading', { level: 2, name: 'The roster' });

    const card = document.getElementById('agent-presentation') as HTMLElement;
    expect(within(card).getByRole('textbox', { name: 'Topic' }))
      .toHaveValue('Quarterly review');
    expect(within(card).getByRole('textbox', { name: 'Ideas' }))
      .toHaveValue('five slides');
    expect(within(card).getByRole('radio', { name: 'Starter' })).toBeChecked();
    expect(within(card).getByRole('combobox', { name: 'Slide outline for Starter' }))
      .toHaveValue('qbr');
    expect(within(card).getByRole('radio', { name: 'Light' })).toBeChecked();
    // A research checkbox that cannot work says why and stays disabled.
    expect(within(card).getByText('Web research needs a provider URL in settings.'))
      .toBeInTheDocument();
    expect(within(card).getByRole('checkbox', { name: 'Web research' })).toBeDisabled();
  });

  it('posts the same fields the server form posts', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => (
      String(input) === '/agents/run'
        ? response(runAnswer)
        : response(agentsDocument({ packs, endpointReady: true, researchReady: true }))
    ));
    vi.stubGlobal('fetch', fetchMock);
    render(<AgentsApp />);
    await screen.findByRole('heading', { level: 2, name: 'The roster' });

    const card = document.getElementById('agent-presentation') as HTMLElement;
    await user.type(within(card).getByRole('textbox', { name: 'Topic' }), 'the Q3 review');
    await user.click(within(card).getByRole('button', { name: 'Run Presentation' }));

    const post = postCalls(fetchMock).find(([url]) => String(url) === '/agents/run');
    expect(post).toBeDefined();
    expect(JSON.parse(String((post?.[1] as RequestInit).body))).toEqual({
      agent: 'presentation',
      brief: 'the Q3 review',
      ideas: '',
      template: 'starter',
      variant: 'dark',
      recipe: 'briefing',
      'recipe-starter': 'briefing',
      use_memory: 1,
      use_workbook: 1,
      use_watch: 1,
      use_research: 0,
    });
  });

  it('keeps the topic when the deck is refused', async () => {
    const user = userEvent.setup();
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => (
      String(input) === '/agents/run'
        ? response({ error: 'Choose a template from the picker.' }, 400)
        : response(agentsDocument({ packs, endpointReady: true }))
    )));
    render(<AgentsApp />);
    await screen.findByRole('heading', { level: 2, name: 'The roster' });

    const card = document.getElementById('agent-presentation') as HTMLElement;
    const topic = within(card).getByRole('textbox', { name: 'Topic' });
    await user.type(topic, 'keep this topic');
    await user.click(within(card).getByRole('button', { name: 'Run Presentation' }));

    expect(await within(card).findByRole('alert'))
      .toHaveTextContent('Choose a template from the picker.');
    expect(topic).toHaveValue('keep this topic');
  });
});

describe('the run history', () => {
  it('renders every run newest first with its receipt', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => response(agentsDocument({
      runs: [
        runRow({ id: 2, brief: 'the newer brief', facts: [{ text: 'the newer fact' }] }),
        runRow({ id: 1, brief: 'the older brief' }),
      ],
    }))));
    render(<AgentsApp />);
    await screen.findByRole('heading', { level: 2, name: 'Run history' });

    const history = document.getElementById('agents-history') as HTMLElement;
    const briefs = [...history.querySelectorAll('p')]
      .map((node) => node.textContent ?? '')
      .filter((text) => text.startsWith('Brief:'));
    expect(briefs).toEqual(['Brief: the newer brief', 'Brief: the older brief']);
    expect(within(history).getByText('the newer fact')).toBeInTheDocument();
    expect(within(history).getByText('This run used nothing from memory.'))
      .toBeInTheDocument();
  });

  it('says honestly when the runs store could not open', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => response(agentsDocument({
      historyAvailable: false,
    }))));
    render(<AgentsApp />);
    expect(await screen.findByText(/The run history is not available right now/))
      .toBeInTheDocument();
  });

  it('records feedback against its existing endpoint', async () => {
    const user = userEvent.setup();
    let feedback = '';
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      if (String(input).endsWith('/feedback')) {
        feedback = 'it landed well';
        return response({ id: 5, agent: 'worksheet-brief', feedback, feedbackTs: 1_700_000_100 });
      }
      return response(agentsDocument({
        runs: [runRow({ id: 5, feedback, artifact: { kind: 'text', text: 'done' } })],
      }));
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<AgentsApp />);
    await screen.findByRole('heading', { level: 2, name: 'Run history' });

    await user.type(screen.getByRole('textbox', { name: 'How did it land?' }), 'it landed well');
    await user.click(screen.getByRole('button', { name: 'Send feedback' }));

    const post = postCalls(fetchMock).find(([url]) => String(url) === '/agents/runs/5/feedback');
    expect(post).toBeDefined();
    expect(JSON.parse(String((post?.[1] as RequestInit).body))).toEqual({
      feedback: 'it landed well',
    });
    expect(await screen.findByText('Feedback recorded.')).toBeInTheDocument();
  });

  it('shows a recorded feedback instead of the form', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => response(agentsDocument({
      runs: [runRow({
        id: 5, feedback: 'my manager liked it', feedbackTs: 1_700_000_100,
        artifact: { kind: 'text', text: 'done' },
      })],
    }))));
    render(<AgentsApp />);
    await screen.findByRole('heading', { level: 2, name: 'Run history' });
    expect(screen.getByText(/Feedback \(.*\): my manager liked it/)).toBeInTheDocument();
    expect(screen.queryByRole('textbox', { name: 'How did it land?' })).not.toBeInTheDocument();
  });

  it('redoes the failed slides against its existing endpoint', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => (
      String(input).includes('/redo')
        ? response({ id: 7, agent: 'presentation', status: 'ok', artifact: {}, facts: [] })
        : response(agentsDocument({
          runs: [runRow({
            id: 7, agentId: 'presentation',
            artifact: {
              kind: 'presentation', phase: 'fill-failed', templateId: 'starter',
              variant: 'dark', recipe: 'briefing',
              failures: [{ index: 2, role: 'body', title: 'Ask', reason: 'no answer' }],
            },
          })],
        }))
    ));
    vi.stubGlobal('fetch', fetchMock);
    render(<AgentsApp />);
    await screen.findByRole('heading', { level: 2, name: 'Run history' });

    expect(screen.getByText(/Slide 2 \(body\), Ask: no answer/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Redo the failed slide' }));

    const post = postCalls(fetchMock).find(([url]) => String(url) === '/agents/runs/7/redo');
    expect(post).toBeDefined();
    expect(JSON.parse(String((post?.[1] as RequestInit).body))).toEqual({});
    expect(await screen.findByText('The deck is rebuilt.')).toBeInTheDocument();
  });

  it('keeps, drops or cancels the paused research sources', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => (
      String(input).includes('/sources')
        ? response({ id: 8, agent: 'presentation', status: 'ok', artifact: {}, facts: [] })
        : response(agentsDocument({
          runs: [runRow({
            id: 8, agentId: 'presentation',
            artifact: {
              kind: 'presentation', phase: 'awaiting-review', templateId: 'starter',
              variant: 'dark', recipe: 'briefing',
              webSources: [
                { id: 'w1', title: 'One', url: 'https://one.example', snippet: 'first' },
                { id: 'w2', title: 'Two', url: 'https://two.example', snippet: 'second' },
              ],
            },
          })],
        }))
    ));
    vi.stubGlobal('fetch', fetchMock);
    render(<AgentsApp />);
    await screen.findByRole('heading', { level: 2, name: 'Run history' });

    await user.click(screen.getByRole('checkbox', { name: /Two/ }));
    await user.click(screen.getByRole('button', { name: 'Build the deck' }));
    let post = postCalls(fetchMock).find(([url]) => String(url) === '/agents/runs/8/sources');
    expect(JSON.parse(String((post?.[1] as RequestInit).body))).toEqual({ keep: ['w1'] });

    await user.click(screen.getByRole('button', { name: 'Continue with desk sources only' }));
    const continues = postCalls(fetchMock)
      .filter(([url]) => String(url) === '/agents/runs/8/sources');
    expect(JSON.parse(String((continues.at(-1)?.[1] as RequestInit).body)))
      .toEqual({ continue: 'desk' });

    await user.click(screen.getByRole('button', { name: 'Cancel' }));
    const cancels = postCalls(fetchMock)
      .filter(([url]) => String(url) === '/agents/runs/8/sources');
    expect(JSON.parse(String((cancels.at(-1)?.[1] as RequestInit).body)))
      .toEqual({ continue: 'cancel' });
  });

  it('links a written deck, its sources and its downloads', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => response(agentsDocument({
      runs: [runRow({
        id: 9, agentId: 'presentation',
        artifact: {
          kind: 'presentation', phase: 'written', templateId: 'starter',
          variant: 'dark', recipe: 'briefing', file: 'run-9/deck.pptx',
          pdf: 'run-9/deck.pdf', images: ['run-9/slide-1.png'],
          sources: [{ label: 'Memory', text: 'the Q3 fact', at: '10:00' }],
          looks: [{ variant: 'light', file: 'run-9/deck-light.pptx', pdf: '', images: [] }],
          previewNote: 'Rendered with LibreOffice.',
        },
      })],
    }))));
    render(<AgentsApp />);
    await screen.findByRole('heading', { level: 2, name: 'Run history' });

    expect(screen.getByText('This run used these sources:')).toBeInTheDocument();
    expect(screen.getByText('Memory: the Q3 fact (10:00)')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Download .pptx' }))
      .toHaveAttribute('href', '/agents/runs/9/download');
    expect(screen.getByRole('link', { name: 'Download PDF' }))
      .toHaveAttribute('href', '/agents/runs/9/download?part=pdf');
    expect(screen.getByRole('link', { name: 'Download the Light .pptx' }))
      .toHaveAttribute('href', '/agents/runs/9/download?part=deck-light.pptx');
    expect(screen.getByRole('img', { name: 'Slide preview' }))
      .toHaveAttribute('src', '/agents/runs/9/download?part=slide-1.png');
    expect(screen.getByText('Rendered with LibreOffice.')).toBeInTheDocument();
  });
});
