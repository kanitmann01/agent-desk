// The decks cell (035-4): the Home cell lists the recent presentation
// runs that wrote a file, each row opening its deck through the run
// download route the Agents page already serves, and an empty desk gets
// the honest empty state rather than a blank box. The Installed page's
// decks section rides the same rows, so the two surfaces read alike.
import { cleanup, render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';
import DecksCell from '../dashboard/DecksCell';
import type { DeckRun } from '../types';

const DECKS: DeckRun[] = [
  {
    id: 7,
    title: 'The Q3 Review',
    template: 'starter',
    variant: 'dark',
    status: 'ok',
    file: 'abc123/deck.pptx',
    createdAt: 1_766_000_000,
  },
  {
    id: 5,
    title: 'the competitor brief',
    template: 'starter',
    variant: 'light',
    status: 'ok',
    file: 'def456/deck.pptx',
    createdAt: 1_765_900_000,
  },
];

afterEach(cleanup);

describe('the decks cell', () => {
  it('lists deck rows that open the deck through the run download route', () => {
    render(<DecksCell decks={DECKS} />);
    const first = screen.getByRole('link', { name: /Open The Q3 Review/ });
    expect(first).toHaveAttribute('href', '/agents/runs/7/download');
    expect(within(first).getByText('The Q3 Review')).toBeInTheDocument();
    expect(within(first).getByText('starter · dark')).toBeInTheDocument();
    expect(within(first).getByText('ok')).toBeInTheDocument();
    const second = screen.getByRole('link', { name: /Open the competitor brief/ });
    expect(second).toHaveAttribute('href', '/agents/runs/5/download');
    expect(screen.getByText('2 recent')).toBeInTheDocument();
  });

  it('shows the honest empty state when no deck has been written', () => {
    render(<DecksCell decks={[]} />);
    expect(screen.getByText('No decks yet.')).toBeInTheDocument();
    expect(screen.getByText('none yet')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Open Agents' })).toHaveAttribute('href', '/agents');
    expect(screen.queryByRole('link', { name: /^Open (?!Agents)/ })).toBeNull();
  });

  it('prints a hyphen when a deck carries no readable time', () => {
    render(<DecksCell decks={[{ ...DECKS[0], createdAt: null }]} />);
    expect(screen.getByText('-')).toBeInTheDocument();
  });
});
