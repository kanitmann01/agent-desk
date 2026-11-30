// The decks cell while a deck is still building: a running row is a
// non-link placeholder that falls back to the brief, and a finished row
// stays the download link.
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';
import DecksCell from '../dashboard/DecksCell';
import type { DeckRun } from '../types';

const RUNNING: DeckRun = {
  id: 9,
  title: 'the Q3 review brief',
  template: 'starter',
  variant: 'dark',
  status: 'running',
  file: '',
  createdAt: 1_766_000_100,
};

const FINISHED: DeckRun = {
  id: 7,
  title: 'The Q3 Review',
  template: 'starter',
  variant: 'dark',
  status: 'ok',
  file: 'abc123/deck.pptx',
  createdAt: 1_766_000_000,
};

afterEach(cleanup);

describe('the decks cell while a deck builds', () => {
  it('renders a running deck as a non-link skeleton row with the brief as its title', () => {
    const { container } = render(<DecksCell decks={[RUNNING]} />);
    expect(screen.getByText('the Q3 review brief')).toBeInTheDocument();
    expect(screen.getByText('Building your deck...')).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: /Open the Q3 review brief/ })).toBeNull();
    const skeleton = container.querySelector('[data-deck-state="running"]');
    expect(skeleton).not.toBeNull();
    expect(skeleton?.getAttribute('aria-busy')).toBe('true');
    expect(container.querySelector('a[href*="/agents/runs/9/"]')).toBeNull();
  });

  it('keeps a finished deck as the existing download link beside a running one', () => {
    const { container } = render(<DecksCell decks={[RUNNING, FINISHED]} />);
    const link = screen.getByRole('link', { name: /Open The Q3 Review/ });
    expect(link).toHaveAttribute('href', '/agents/runs/7/download');
    expect(container.querySelectorAll('[data-deck-state="running"]')).toHaveLength(1);
    expect(container.querySelectorAll('a.deck-row')).toHaveLength(1);
  });
});
