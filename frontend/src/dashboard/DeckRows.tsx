// The deck rows (035-4): the recent presentations this desk's runs wrote,
// as slim rows. Every finished row opens the deck file through the run
// download route the Agents page already serves; a running row is a
// placeholder with no file to open. The rows are shared by Home's What
// changed card and the Installed page's decks section, so the two
// surfaces read alike.
import type { ReactNode } from 'react';
import type { DeckRun } from '../types';
import { clock } from './cells';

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
