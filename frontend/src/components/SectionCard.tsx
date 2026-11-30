// The wide stamped section card (036-1): the settings card contract of
// the server kit as one React primitive. A stamp is the card's live
// state on this machine, read when the page rendered, never a
// decoration; a card with no live state to name carries none.
import type { ReactNode } from 'react';

interface SectionCardProps {
  /** The card's anchor id, the one the deep links and legacy hashes name. */
  id: string;
  title: string;
  /** The live-state words in the header, e.g. "2 SAVED". */
  stamp?: string;
  children: ReactNode;
}

/** The wide stamped settings card: card chrome, a heading and its live-state stamp. */
export default function SectionCard({ id, title, stamp, children }: SectionCardProps) {
  return (
    <section className="card settings-card" id={id}>
      <div className="w-head">
        <h2>{title}</h2>
        {stamp ? <span className="stamp">{stamp}</span> : null}
      </div>
      <div className="settings-card-body">{children}</div>
    </section>
  );
}
