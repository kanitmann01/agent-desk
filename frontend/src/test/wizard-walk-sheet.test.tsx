// Spec 035 tickets 12-14: the wizard walk as a modal on the marketplace
// surface. One question at a time with its choices and the reasons for
// what is already answered, advancing on each answer, then the preview
// lines and the added state. The sheet is driven by the session
// document the answer endpoint returns, and it never navigates the
// document: the site around it never moves.
import { cleanup, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import WizardWalkSheet, { type WizardApproveDoc, type WizardSessionDoc, type WizardWalkRequests } from '../marketplace/WizardWalkSheet';

const QUESTIONS_DOC: WizardSessionDoc = {
  id: 'wiz-1',
  state: 'questions',
  description: 'A morning list of my mail',
  answers: { source: 'My mail' },
  reasons: { source: 'It reads your mail folder.' },
  questions: [
    { id: 'source', question: 'What should this tile watch?',
      options: ['My mail', 'My calendar'], default: 'My mail' },
    { id: 'show', question: 'What should the tile show?',
      options: ['The items that need me', 'One status line'],
      default: 'The items that need me' },
    { id: 'update', question: 'When should it update?',
      options: ['When I open the desk', 'Each morning at 8'],
      default: 'When I open the desk' },
  ],
  draft: null,
};

const SHOWN_DOC: WizardSessionDoc = {
  ...QUESTIONS_DOC,
  answers: { source: 'My mail', show: 'The items that need me' },
};

const PREVIEW_DOC: WizardSessionDoc = {
  id: 'wiz-1',
  state: 'preview',
  description: 'A morning list of my mail',
  answers: { source: 'My mail', show: 'The items that need me',
             update: 'Each morning at 8' },
  questions: [],
  draft: {
    id: 'wizard-morning-mail',
    name: 'Morning mail',
    permissions: {
      filesystem: { read: ['${workspace}/mail/*.eml'], write: ['${pluginData}'] },
      network: { allow: [] },
      llm: { allow: false },
      shell: 'none',
    },
  },
  ui_schema: { title: 'Morning mail', columns: ['Subject', 'Waiting since'] },
  sample_rows: [
    { Subject: 'Review the contract', 'Waiting since': '2 days' },
    { Subject: 'Sign the renewal', 'Waiting since': '1 day' },
  ],
  approval: {
    does: 'Lists the mail that needs you.',
    reads: [],
    never: ['Runs no code', 'Opens no network connection'],
    remove: 'Delete it from the Plugins surface, or delete the app folder.',
  },
};

const APPROVE_DOC: WizardApproveDoc = {
  status: 'installed',
  pilot: true,
  summary: PREVIEW_DOC.approval as WizardApproveDoc['summary'],
  install: { id: 'wizard-morning-mail', version: '0.1.0', pilot: true },
};

/** A requests adapter whose answers are scripted: body -> document. */
function scripted(script: Array<[Record<string, unknown>, WizardSessionDoc]>,
                  approve: WizardApproveDoc = APPROVE_DOC): WizardWalkRequests {
  return {
    answer: vi.fn(async (body: Record<string, unknown>) => {
      const hit = script.find(([request]) =>
        JSON.stringify(request) === JSON.stringify(body));
      if (!hit) throw new Error(`no script for ${JSON.stringify(body)}`);
      return hit[1];
    }),
    approve: vi.fn(async () => approve),
  };
}

type Rendered = { requests: WizardWalkRequests };

function renderSheet(session: WizardSessionDoc, requests: WizardWalkRequests) {
  render(<WizardWalkSheet sessionId="wiz-1" session={session} requests={requests}
                          onClose={() => {}} onAdded={() => {}} />);
  return { requests } satisfies Rendered;
}

afterEach(() => {
  cleanup();
});

describe('the wizard walk sheet (spec 035)', () => {
  beforeEach(() => {
    // The sheet mounts on a marketplace surface; the walk must never move it.
    window.history.replaceState({}, '', '/marketplace');
  });

  it('shows one question at a time with its choices and the reason rows', () => {
    const requests = scripted([[{}, QUESTIONS_DOC]]);
    renderSheet(QUESTIONS_DOC, requests);

    // The one open question: the source is answered, so the walk asks
    // what the tile shows, and nothing else.
    expect(screen.getByText('What should the tile show?')).toBeInTheDocument();
    expect(screen.queryByText('What should this tile watch?')).toBeNull();
    expect(screen.queryByText('When should it update?')).toBeNull();
    expect(screen.getByRole('radio', { name: 'The items that need me' })).toBeChecked();
    expect(screen.getByRole('radio', { name: 'One status line' })).not.toBeChecked();
    // The reason rows for what is already answered.
    expect(screen.getByText('What it watches')).toBeInTheDocument();
    expect(screen.getByText('My mail')).toBeInTheDocument();
    expect(screen.getByText('It reads your mail folder.')).toBeInTheDocument();
    // The honest button label, and the walk's place.
    expect(screen.getByRole('button', { name: 'Next' })).toBeInTheDocument();
    expect(screen.getByText('Question 2 of 3')).toBeInTheDocument();
  });

  it('advances on answer, then renders the preview lines and the approval', async () => {
    const requests = scripted([
      [{}, QUESTIONS_DOC],
      [{ question: 1, answer: 'The items that need me' }, SHOWN_DOC],
      [{ question: 2, answer: 'Each morning at 8' }, PREVIEW_DOC],
    ]);
    renderSheet(QUESTIONS_DOC, requests);

    await userEvent.click(screen.getByRole('button', { name: 'Next' }));

    // One question advanced; the answered show joined the reason rows.
    expect(await screen.findByText('When should it update?')).toBeInTheDocument();
    expect(screen.queryByText('What should the tile show?')).toBeNull();
    expect(screen.getByText('The items that need me')).toBeInTheDocument();

    await userEvent.click(screen.getByRole('radio', { name: 'Each morning at 8' }));
    await userEvent.click(screen.getByRole('button', { name: 'Next' }));

    // The preview step: the sample rows as lines, the approval block.
    expect(await screen.findByText('Morning mail')).toBeInTheDocument();
    expect(screen.getByText('Review the contract | 2 days')).toBeInTheDocument();
    expect(screen.getByText('Sign the renewal | 1 day')).toBeInTheDocument();
    expect(screen.getByText('What it can never do')).toBeInTheDocument();
    expect(screen.getByText('Runs no code')).toBeInTheDocument();
    expect(requests.answer).toHaveBeenCalledWith(
      { question: 2, answer: 'Each morning at 8' });
  });

  it('renders the added state from the approval and never navigates', async () => {
    const requests = scripted([
      [{}, PREVIEW_DOC],
    ]);
    renderSheet(PREVIEW_DOC, requests);

    await userEvent.click(await screen.findByRole('button', { name: 'Review and add widget' }));
    const consent = screen.getByRole('dialog', { name: 'Review permissions and add Morning mail' });
    expect(within(consent).getByText('What it can use')).toBeInTheDocument();
    expect(within(consent).getByText('Reads files matching ${workspace}/mail/*.eml.')).toBeInTheDocument();
    expect(within(consent).getByText('What it can never do')).toBeInTheDocument();
    expect(within(consent).getByText('Runs no code')).toBeInTheDocument();
    expect(requests.approve).not.toHaveBeenCalled();

    await userEvent.click(within(consent).getByRole('button', { name: 'Add widget' }));

    expect(await screen.findByRole('status'))
      .toHaveTextContent('The widget is added and on your dashboard now');
    expect(screen.getByText('wizard-morning-mail')).toBeInTheDocument();
    expect(screen.getByText('0.1.0')).toBeInTheDocument();
    expect(screen.getByText('Pilot')).toBeInTheDocument();
    expect(screen.getByText('Delete it from the Plugins surface, or delete the app folder.')).toBeInTheDocument();
    expect(requests.approve).toHaveBeenCalledTimes(1);
    // The walk never leaves the current document: no navigation happened.
    expect(window.location.pathname).toBe('/marketplace');
  });

  it('names the workbook setup choices and shows optional network consent', async () => {
    const workbook: WizardSessionDoc = {
      ...PREVIEW_DOC,
      description: 'Show regional pipeline movement and changes since the last read.',
      draft: {
        ...PREVIEW_DOC.draft,
        name: 'Regional Pipeline Movement',
        config: { kinds: ['workbook'] },
        optionalPermissions: {
          network: {
            allow: ['example.com'],
            userPrompt: 'Allow this tile to read the page?',
          },
        },
      },
      ui_schema: { title: 'Regional Pipeline Movement', elements: [] },
      approval: {
        does: 'Show regional pipeline movement and changes since the last read.',
        reads: ['a workbook you pick in setup'],
        never: ['Runs no code'],
        remove: 'Delete it from the Plugins surface.',
      },
    };
    const requests = scripted([[{}, workbook]]);
    renderSheet(workbook, requests);

    expect(await screen.findByText(/Workbook setup is still required/)).toHaveTextContent(
      'choose Region as the label column',
    );
    expect(screen.getByText(/Movement compares the current reading with the previous one/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Review and add widget' }));
    const consent = screen.getByRole('dialog', { name: 'Review permissions and add Regional Pipeline Movement' });
    expect(within(consent).getByText('Contacts the host example.com.')).toBeInTheDocument();
    expect(within(consent).queryByText(/userPrompt/)).not.toBeInTheDocument();
    expect(requests.approve).not.toHaveBeenCalled();
  });

  it('renders a refused custom answer beside its invalid input', () => {
    const refused: WizardSessionDoc = {
      id: 'wiz-2',
      state: 'questions',
      description: 'Sales totals from my csv exports',
      answers: { source: 'A CSV file' },
      questions: [
        { id: 'source', question: 'What should this tile watch?',
          options: ['A CSV file'], default: 'A CSV file' },
        { id: 'detail', question: 'Which file should it read?',
          options: ['reports/*.csv', 'data/*.csv'], default: 'reports/*.csv',
          custom_refusal: 'A file pattern must sit inside the workspace: '
            + 'relative, no .. and no spaces, like reports/*.csv.',
          custom_typed: 'C:/data/secret.csv' },
      ],
      draft: null,
    };
    const requests = scripted([[{}, refused]]);
    renderSheet(refused, requests);

    expect(screen.getByRole('alert'))
      .toHaveTextContent('must sit inside the workspace');
    const typed = screen.getByLabelText('Something else: Which file should it read?');
    expect(typed).toBeInvalid();
    expect(typed).toHaveValue('C:/data/secret.csv');
  });

  it('types a schedule refusal with the legal choices beside the field', () => {
    const refused: WizardSessionDoc = {
      id: 'wiz-3',
      state: 'questions',
      description: 'Sales totals from my csv exports',
      answers: { source: 'A CSV file', detail: 'reports/*.csv',
                 show: 'The latest figure' },
      questions: [
        { id: 'update', question: 'When should it update?',
          options: ['When I open the desk', 'Each morning at 8'],
          default: 'When I open the desk',
          custom_refusal: 'Type a refresh schedule the desk can build: '
            + 'Each morning at 8, Every hour, Monday morning, Friday afternoon.',
          custom_typed: 'every 30 minutes' },
      ],
      draft: null,
    };
    const requests = scripted([[{}, refused]]);
    renderSheet(refused, requests);

    // The refusal names the legal schedules, beside the typed field.
    expect(screen.getByRole('alert'))
      .toHaveTextContent('Each morning at 8, Every hour, Monday morning');
    const typed = screen.getByLabelText('Something else: When should it update?');
    expect(typed).toBeInvalid();
    expect(typed).toHaveValue('every 30 minutes');
  });

  it('carries the full-URL hint as the web address placeholder', async () => {
    const web: WizardSessionDoc = {
      id: 'wiz-4',
      state: 'questions',
      description: 'A tile that reads a web page',
      answers: { source: 'A web page' },
      questions: [
        { id: 'detail', question: 'Which web address should it read?',
          options: [], default: '' },
      ],
      draft: null,
    };
    const answered: WizardSessionDoc = { ...web, state: 'questions',
      answers: { source: 'A web page', detail: 'https://example.com/data.json' },
      questions: [] };
    const requests = scripted([
      [{}, web],
      [{ question: 0, answer_custom: 'https://example.com/data.json' }, answered],
    ]);
    renderSheet(web, requests);

    const address = screen.getByLabelText('Which web address should it read?');
    expect(address).toHaveProperty('placeholder', 'https://example.com/data.json');
    await userEvent.type(address, 'https://example.com/data.json');
    await userEvent.click(screen.getByRole('button', { name: 'Next' }));
    expect(requests.answer).toHaveBeenCalledWith(
      { question: 0, answer_custom: 'https://example.com/data.json' });
  });

  it('renders the escalated dead end honestly instead of a wall', () => {
    const escalated: WizardSessionDoc = {
      id: 'wiz-5',
      state: 'escalated',
      description: 'Email the report to my team every Friday.',
      featureRequest: { reason: 'The wizard cannot build this safely.' },
    };
    const requests = scripted([[{}, escalated]]);
    renderSheet(escalated, requests);

    expect(screen.getByText('Not buildable yet')).toBeInTheDocument();
    expect(screen.getByRole('alert'))
      .toHaveTextContent('The wizard cannot build this safely.');
  });
});
