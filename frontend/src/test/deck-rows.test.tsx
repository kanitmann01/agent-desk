// The deck rows (035-4): the shared row list Home's What changed card and
// the Installed page's decks section render. Each finished row opens its
// deck through the run download route the Agents page already serves.
import { cleanup, render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';
import { DeckRows } from '../dashboard/DeckRows';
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

describe('the deck rows', () => {
  it('lists deck rows that open the deck through the run download route', () => {
    render(<DeckRows decks={DECKS} />);
    const first = screen.getByRole('link', { name: /Open The Q3 Review/ });
    expect(first).toHaveAttribute('href', '/agents/runs/7/download');
    expect(within(first).getByText('The Q3 Review')).toBeInTheDocument();
    expect(within(first).getByText('starter · dark')).toBeInTheDocument();
    expect(within(first).getByText('ok')).toBeInTheDocument();
    const second = screen.getByRole('link', { name: /Open the competitor brief/ });
    expect(second).toHaveAttribute('href', '/agents/runs/5/download');
  });

  it('prints a hyphen when a deck carries no readable time', () => {
    render(<DeckRows decks={[{ ...DECKS[0], createdAt: null }]} />);
    expect(screen.getByText('-')).toBeInTheDocument();
  });
});
