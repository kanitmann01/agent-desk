// Spec 024, ticket 08: describing a plugin in plain English. With an AI
// connection the description fills the tile's choices in, inside a dialog
// that shows the fill happening and says so afterwards. Without one the
// walk is exactly the plain form post it was.
import { cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import MarketplaceApp from '../marketplace/MarketplaceApp';
import { getSnapshot, resetFaceStore } from '../face/store';
import { AGENT_NAME } from '../face/name';
import { catalog } from './marketplace-fixtures';

/** The dialog's own face, beside its heading (spec 029/030). */
function dialogFace(): HTMLElement | null {
  return document.querySelector('[data-face-slot="modal"] .face-box');
}

function dialogMood(): string | null {
  return dialogFace()?.getAttribute('data-mood') ?? null;
}

function jsonResponse(data: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => data,
  } as Response;
}

const FILLED = {
  id: 'wiz-abc',
  state: 'questions',
  description: 'A morning list of my mail',
  answers: {
    source: 'My mail',
    show: 'The items that need me',
    look: 'A list',
    update: 'Each morning at 8',
  },
  reasons: {
    source: 'It reads your mail folder.',
    show: 'It lists what is waiting on you.',
  },
  questions: [],
  draft: null,
};

const EMPTY = {
  id: 'wiz-empty',
  state: 'questions',
  description: 'team mood tracker',
  answers: {},
  reasons: {},
  questions: [
    { id: 'source', question: 'What should this tile watch?',
      options: ['An Excel workbook', 'My mail'], default: 'An Excel workbook' },
    { id: 'show', question: 'What should the tile show?',
      options: ['The latest figure', 'The rows behind it'],
      default: 'The latest figure' },
    { id: 'update', question: 'When should it update?',
      options: ['When I open the desk', 'Each morning at 8'],
      default: 'When I open the desk' },
  ],
  draft: null,
};

/** Stub the server: the probe answers, the describe post answers the fill. */
function stubServer(available: boolean, fill: unknown = FILLED, walked: unknown = EMPTY) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input);
    if (url.includes('/api/wizard/availability')) {
      return jsonResponse(available
        ? { autofill: true, reason: 'ready' }
        : { autofill: false });
    }
    if (url.includes('/wizard/start')) {
      return jsonResponse(fill, 201);
    }
    if (url.includes('/answer')) {
      return jsonResponse(walked);
    }
    return jsonResponse(catalog());
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

async function openDescribe() {
  render(<MarketplaceApp />);
  await screen.findByRole('heading', { level: 1, name: 'Find plugins' });
  const button = screen.getByRole('button', { name: 'Describe a plugin in plain English' });
  return button.closest('form') as HTMLFormElement;
}

describe('describing a plugin (spec 024)', () => {
  beforeEach(() => {
    window.localStorage.clear();
    window.history.replaceState({}, '', '/marketplace');
    resetFaceStore();
  });
  afterEach(() => {
    cleanup();
    resetFaceStore();
    vi.unstubAllGlobals();
  });

  it('stays a plain form post when no AI connection is saved', async () => {
    stubServer(false);
    const form = await openDescribe();

    await userEvent.click(within(form).getByRole('button'));
    // No dialog: the plain post is the walk a desk without a connection needs.
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
    expect(screen.queryByText(/Add an AI connection/)).toBeNull();
  });

  it('still submits the plain form when the availability probe fails', async () => {
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      if (String(input).includes('/api/wizard/availability')) {
        throw new TypeError('the desk could not reach its own server');
      }
      return jsonResponse(catalog());
    }));
    const form = await openDescribe();

    await userEvent.click(within(form).getByRole('button'));
    // A failed probe is a no-fill, never an error: the walk opens.
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
  });

  it('renders the door on the search results route with the same form post', async () => {
    stubServer(false);
    window.history.replaceState({}, '', '/marketplace/search?q=aging');
    render(<MarketplaceApp />);
    await screen.findByRole('heading', { level: 1, name: 'Search results' });

    const form = screen.getByRole('button', { name: 'Describe a plugin in plain English' })
      .closest('form') as HTMLFormElement;
    expect(form).toHaveAttribute('method', 'post');
    expect(form).toHaveAttribute('action', '/wizard/start');
  });

  it('renders the door on a category route with the same form post', async () => {
    stubServer(false);
    window.history.replaceState({}, '', '/marketplace/category/finance');
    render(<MarketplaceApp />);
    await screen.findByRole('heading', { level: 1, name: 'Finance plugins' });

    const form = screen.getByRole('button', { name: 'Describe a plugin in plain English' })
      .closest('form') as HTMLFormElement;
    expect(form).toHaveAttribute('method', 'post');
    expect(form).toHaveAttribute('action', '/wizard/start');
  });

  it('invites adding an AI connection when the answer is no-connection', async () => {
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      if (String(input).includes('/api/wizard/availability')) {
        return jsonResponse({ autofill: false, reason: 'no-connection' });
      }
      return jsonResponse(catalog());
    }));
    const form = await openDescribe();

    await userEvent.click(within(form).getByRole('button'));

    // The honest invitation, not a silent downgrade: say what is missing,
    // link the settings that fixes it, and keep the walk one click away.
    const dialog = await screen.findByRole('dialog');
    expect(within(dialog).getByText(/Add an AI connection to fill these in/)).toBeInTheDocument();
    expect(within(dialog).getByRole('link', { name: 'Add an AI connection' }))
      .toHaveAttribute('href', '/settings#connections');
    expect(within(dialog).getByRole('link', { name: 'Continue without the fill' }))
      .toHaveAttribute('href', '/wizard');
  });

  it('opens the description dialog when a connection is saved', async () => {
    stubServer(true);
    const form = await openDescribe();

    await userEvent.click(within(form).getByRole('button'));

    const dialog = await screen.findByRole('dialog');
    expect(within(dialog).getByLabelText('Describe the plugin you want')).toBeInTheDocument();
    expect(within(dialog).getByRole('button', { name: 'Fill it in for me' })).toBeInTheDocument();
  });

  it('disables the fill for an empty description and starts no request when pressed', async () => {
    const fetchMock = stubServer(true);
    const form = await openDescribe();

    await userEvent.click(within(form).getByRole('button'));
    const dialog = await screen.findByRole('dialog');
    const fill = within(dialog).getByRole('button', { name: 'Fill it in for me' });
    expect(fill).toBeDisabled();

    await userEvent.click(fill);
    const fillRequests = fetchMock.mock.calls
      .filter(([input]) => String(input).includes('/wizard/start'));
    expect(fillRequests).toHaveLength(0);
  });

  it('enables the fill after text is typed and starts one request when pressed', async () => {
    const fetchMock = stubServer(true);
    const form = await openDescribe();

    await userEvent.click(within(form).getByRole('button'));
    const dialog = await screen.findByRole('dialog');
    await userEvent.type(within(dialog).getByLabelText('Describe the plugin you want'),
                         'A morning list of my mail');
    const fill = within(dialog).getByRole('button', { name: 'Fill it in for me' });
    expect(fill).toBeEnabled();

    await userEvent.click(fill);
    const fillRequests = fetchMock.mock.calls
      .filter(([input]) => String(input).includes('/wizard/start'));
    expect(fillRequests).toHaveLength(1);
    expect(await within(dialog).findByText('My mail')).toBeInTheDocument();
  });

  it('shows the fill happening, then says the choices were filled in', async () => {
    let release: (value: Response) => void = () => {};
    const held = new Promise<Response>((resolve) => { release = resolve; });
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes('/api/wizard/availability')) return jsonResponse({ autofill: true });
      if (url.includes('/wizard/start')) return held;
      return jsonResponse(catalog());
    }));

    const form = await openDescribe();
    await userEvent.click(within(form).getByRole('button'));
    const dialog = await screen.findByRole('dialog');
    await userEvent.type(within(dialog).getByLabelText('Describe the plugin you want'),
                         'A morning list of my mail');
    await userEvent.click(within(dialog).getByRole('button', { name: 'Fill it in for me' }));

    // The dialog is busy: one prompt per field, no labels yet.
    expect(dialog).toHaveAttribute('aria-busy', 'true');
    expect(within(dialog).getByText('What it watches')).toBeInTheDocument();
    expect(within(dialog).queryByText('My mail')).toBeNull();

    release(jsonResponse(FILLED, 201));

    // Each row becomes the chosen label and the dialog says it filled them.
    expect(await within(dialog).findByText('My mail')).toBeInTheDocument();
    expect(within(dialog).getByText('The items that need me')).toBeInTheDocument();
    expect(within(dialog).getByText('Each morning at 8')).toBeInTheDocument();
    expect(within(dialog).getByText('It reads your mail folder.')).toBeInTheDocument();
    expect(within(dialog).getByRole('status'))
      .toHaveTextContent('Filled in from your description');
    // Nothing is installed by the fill: the walk is the next step.
    expect(within(dialog).getByRole('button', { name: 'Change or continue' })).toBeInTheDocument();
  });

  it('says the fill did not run when the call fails, and offers the walk', async () => {
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes('/api/wizard/availability')) return jsonResponse({ autofill: true });
      if (url.includes('/wizard/start')) return jsonResponse({ error: 'boom' }, 500);
      return jsonResponse(catalog());
    }));

    const form = await openDescribe();
    await userEvent.click(within(form).getByRole('button'));
    const dialog = await screen.findByRole('dialog');
    await userEvent.type(within(dialog).getByLabelText('Describe the plugin you want'),
                         'A morning list of my mail');
    await userEvent.click(within(dialog).getByRole('button', { name: 'Fill it in for me' }));

    expect(await within(dialog).findByRole('alert')).toHaveTextContent('The fill did not run');
    // A connection exists, so the copy never tells them to add one.
    expect(within(dialog).queryByText(/Add an AI connection/)).toBeNull();
    expect(within(dialog).getByRole('link', { name: 'Continue without the fill' }))
      .toHaveAttribute('href', '/wizard');
  });

  it('says the questions are ready when the fill comes back empty, and opens the walk', async () => {
    // A description outside the word tables fills nothing, but the start
    // succeeded: the walk is ready, never a failure (spec 035-11).
    stubServer(true, EMPTY, EMPTY);
    const form = await openDescribe();
    await userEvent.click(within(form).getByRole('button'));
    const dialog = await screen.findByRole('dialog');
    await userEvent.type(within(dialog).getByLabelText('Describe the plugin you want'),
                         'team mood tracker');
    await userEvent.click(within(dialog).getByRole('button', { name: 'Fill it in for me' }));

    const note = await within(dialog).findByRole('status');
    expect(note).toHaveTextContent('nothing was preselected');
    // Not a failure: no alert, and the walk is one click away.
    expect(within(dialog).queryByRole('alert')).toBeNull();
    expect(within(dialog).queryByText('The fill did not run')).toBeNull();

    await userEvent.click(within(dialog).getByRole('button', { name: 'Open the walk' }));

    // The walk sheet opens over the marketplace surface: the first
    // question shows, the describe sheet is gone, and the page never
    // navigated away.
    const walk = await screen.findByRole('dialog');
    expect(await within(walk).findByText('What should this tile watch?')).toBeInTheDocument();
    expect(within(walk).getByRole('radio', { name: 'An Excel workbook' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 1, name: 'Find plugins' })).toBeInTheDocument();
    expect(window.location.pathname).toBe('/marketplace');
    expect(within(walk).getByRole('button', { name: 'Next' })).toBeInTheDocument();
  });

  // The dialog's own face (spec 029 user story 21, spec 030 "the two
  // working dialogs"). One test per mood the ticket names.
  it('gives the dialog face listening, looking at the words field, while words are typed', async () => {
    stubServer(true);
    const form = await openDescribe();
    await userEvent.click(within(form).getByRole('button'));
    const dialog = await screen.findByRole('dialog');

    await userEvent.type(within(dialog).getByLabelText('Describe the plugin you want'),
                         'A morning list');

    await waitFor(() => expect(dialogMood()).toBe('listening'));
    expect(dialogFace()).toHaveAttribute(
      'title', `${AGENT_NAME}: Listening to your description`);
    expect(getSnapshot().lookTarget).not.toBeNull();
    expect(dialogFace()).toHaveAttribute('aria-hidden', 'true');
  });

  it('fills with the face working through a simulated row step while every row fills at once', async () => {
    let release: (value: Response) => void = () => {};
    const held = new Promise<Response>((resolve) => { release = resolve; });
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes('/api/wizard/availability')) return jsonResponse({ autofill: true });
      if (url.includes('/wizard/start')) return held;
      return jsonResponse(catalog());
    }));

    const form = await openDescribe();
    await userEvent.click(within(form).getByRole('button'));
    const dialog = await screen.findByRole('dialog');
    await userEvent.type(within(dialog).getByLabelText('Describe the plugin you want'),
                         'A morning list of my mail');
    await userEvent.click(within(dialog).getByRole('button', { name: 'Fill it in for me' }));

    await waitFor(() => expect(dialogMood()).toBe('working'));
    const firstStep = dialogFace()?.getAttribute('data-step');
    expect(firstStep).toBe('0');
    await waitFor(() => expect(dialogFace()?.getAttribute('data-step')).not.toBe(firstStep));

    release(jsonResponse(FILLED, 201));
    expect(await within(dialog).findByText('My mail')).toBeInTheDocument();
  });

  it('gives the dialog face done when the choices are filled', async () => {
    let release: (value: Response) => void = () => {};
    const held = new Promise<Response>((resolve) => { release = resolve; });
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes('/api/wizard/availability')) return jsonResponse({ autofill: true });
      if (url.includes('/wizard/start')) return held;
      return jsonResponse(catalog());
    }));
    const form = await openDescribe();
    await userEvent.click(within(form).getByRole('button'));
    const dialog = await screen.findByRole('dialog');
    await userEvent.type(within(dialog).getByLabelText('Describe the plugin you want'),
                         'A morning list of my mail');
    await userEvent.click(within(dialog).getByRole('button', { name: 'Fill it in for me' }));

    await waitFor(() => expect(dialogMood()).toBe('working'));
    release(jsonResponse(FILLED, 201));
    expect(await within(dialog).findByText('My mail')).toBeInTheDocument();
    await waitFor(() => expect(dialogMood()).toBe('done'));
    expect(dialogFace()).toHaveAttribute('title', `${AGENT_NAME}: The choices are filled in`);
  });

  it('reopens after a filled dialog with no stale done pulse over the new typing', async () => {
    let release: (value: Response) => void = () => {};
    const held = new Promise<Response>((resolve) => { release = resolve; });
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes('/api/wizard/availability')) return jsonResponse({ autofill: true });
      if (url.includes('/wizard/start')) return held;
      return jsonResponse(catalog());
    }));
    const form = await openDescribe();
    await userEvent.click(within(form).getByRole('button'));
    const dialog = await screen.findByRole('dialog');
    await userEvent.type(within(dialog).getByLabelText('Describe the plugin you want'),
                         'A morning list of my mail');
    await userEvent.click(within(dialog).getByRole('button', { name: 'Fill it in for me' }));
    await waitFor(() => expect(dialogMood()).toBe('working'));
    release(jsonResponse(FILLED, 201));
    expect(await within(dialog).findByText('My mail')).toBeInTheDocument();

    await userEvent.click(within(dialog).getByRole('button', { name: 'Close dialog' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
    await userEvent.click(within(form).getByRole('button',
                                                { name: 'Describe a plugin in plain English' }));
    const reopened = await screen.findByRole('dialog');
    await userEvent.type(within(reopened).getByLabelText('Describe the plugin you want'),
                         'A morning list');

    await waitFor(() => expect(dialogMood()).toBe('listening'));
    expect(dialogFace()).toHaveAttribute(
      'title', `${AGENT_NAME}: Listening to your description`);
  });

  it('gives the dialog face blocked, with the cause, when the fill is refused', async () => {
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes('/api/wizard/availability')) return jsonResponse({ autofill: true });
      if (url.includes('/wizard/start')) return jsonResponse({ error: 'boom' }, 500);
      return jsonResponse(catalog());
    }));

    const form = await openDescribe();
    await userEvent.click(within(form).getByRole('button'));
    const dialog = await screen.findByRole('dialog');
    await userEvent.type(within(dialog).getByLabelText('Describe the plugin you want'),
                         'A morning list of my mail');
    await userEvent.click(within(dialog).getByRole('button', { name: 'Fill it in for me' }));

    expect(await within(dialog).findByRole('alert')).toHaveTextContent('The fill did not run');
    await waitFor(() => expect(dialogMood()).toBe('blocked'));
    expect(dialogFace()).toHaveAttribute('title', expect.stringContaining('The fill did not run'));
  });
});
