// The decks cell (035-4): the recent presentations this desk's runs
// wrote, as one slim bento row. Every row opens the deck file through
// the run download route the Agents page already serves; a desk with no
// decks yet says so plainly instead of showing a blank box. The row list
// is exported so the Installed page's decks section renders the same
// rows from the marketplace decks read, and the two surfaces read alike.
import type { ReactNode } from 'react';
import type { DeckRun } from '../types';
import Button from '../components/Button';
import EmptyState from '../components/EmptyState';
import WidgetCard from '../components/WidgetCard';
import { clock } from './cells';

const ICON_DECK = (
  <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <rect x="3.5" y="4.5" width="17" height="15" rx="2.5" />
    <path d="M3.5 9.5h17" />
    <path d="M7.5 13.5h5" />
    <path d="M7.5 16.5h9" />
  </svg>
);

const ICON_GO = (
  <svg className="deck-go" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M9 6.5 14.5 12 9 17.5" />
  </svg>
);

/** A clock time for an epoch-seconds stamp, or a hyphen when it is absent. */
function deckWhen(createdAt: number | null | undefined): string {
  if (createdAt == null || !Number.isFinite(createdAt)) return '-';
  return clock(new Date(createdAt * 1000));
}

/** One deck row: its title, template and variant, status, when, and the open link. */
export function DeckRow({ deck }: { deck: DeckRun }): ReactNode {
  if (deck.status === 'running') {
    // Still building: a placeholder row with no file, so nothing to open.
    return (
      <li>
        <div className="deck-row" aria-busy="true" data-deck-state="running">
          <span className="deck-text">
            <span className="deck-name" title={deck.title}>{deck.title}</span>
            <span className="deck-meta">Building your deck...</span>
          </span>
          <span className="deck-side">
            <span className="deck-status">building</span>
          </span>
        </div>
      </li>
    );
  }
  return (
    <li>
      <a
        className="deck-row"
        href={`/agents/runs/${deck.id}/download`}
        aria-label={`Open ${deck.title}`}
      >
        <span className="deck-text">
          <span className="deck-name" title={deck.title}>{deck.title}</span>
          <span className="deck-meta">
            {deck.template ? `${deck.template} · ${deck.variant}` : deck.variant}
          </span>
        </span>
        <span className="deck-side">
          <span className="deck-status">{deck.status}</span>
          <span className="deck-when mono">{deckWhen(deck.createdAt)}</span>
          {ICON_GO}
        </span>
      </a>
    </li>
  );
}

/** The rows themselves, shared with the Installed page's decks section. */
export function DeckRows({ decks }: { decks: DeckRun[] }): ReactNode {
  return (
    <ul className="decks-list">
      {decks.map((deck) => (
        <DeckRow key={deck.id} deck={deck} />
      ))}
    </ul>
  );
}

interface DecksCellProps {
  decks: DeckRun[];
}

/**
 * The Home decks cell: one full-width bento row listing the recent decks,
 * or the honest empty state when none exist.
 *
 * `decks` is the payload's decks projection, newest first; the cell only
 * reads it, so a poll refresh is all an update needs.
 */
export default function DecksCell({ decks }: DecksCellProps) {
  return (
    <section className="brief brief-decks" aria-label="Decks">
      <WidgetCard
        title="Your decks"
        span="span-12"
        stamp={decks.length > 0
          ? { fresh: true, text: `${decks.length} recent` }
          : { fresh: false, text: 'none yet' }}
        menuItems={[{ label: 'Open Agents', href: '/agents' }]}
        foot="Decks are built on the Agents page. A row opens the deck file."
      >
        {decks.length > 0 ? <DeckRows decks={decks} /> : (
          <EmptyState
            icon={ICON_DECK}
            action={<Button tone="secondary" className="btn-sm" href="/agents">Open Agents</Button>}
          >
            <span>No decks yet.</span>
            <span className="w-note">Decks you build with your AI show here, newest first.</span>
          </EmptyState>
        )}
      </WidgetCard>
    </section>
  );
}
