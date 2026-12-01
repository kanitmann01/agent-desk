// The render parts a reading shares between tiles: the element view every
// tile draws, the sitting delta banner, the insight lines with their why
// drilldown, and the press. They live here so the tracker tile and the
// generic plugin card import them instead of importing each other.
import { Fragment, useState } from 'react';
import { pressReading, type PressBody } from '../api';
import type {
  InsightAnswer,
  InsightBlock,
  InsightPress,
  InsightWhyItem,
  PluginChecklistItem,
  PluginElement,
  PluginListRow,
  PluginTimelineItem,
} from '../types';
import { knownKind } from '../plugins/vocabulary';
import Button from '../components/Button';
import { usePhase } from '../components/feedback';
import { useBusy } from '../components/useBusy';
import { PendingBody } from './pending';

/**
 * Draw one element inside a wrapper carrying its kind: metric, text, delta,
 * progress, list, table, sparkline, status, timeline or checklist.
 *
 * A reason on the element prints as the note beneath the value; a kind this
 * view does not know falls back to its text. The data attribute is the hook a
 * test uses to prove every vocabulary kind reaches the SPA, and it gives one
 * element a stable styling boundary.
 */
export function ElementView({ element }: { element: PluginElement }) {
  return (
    <div className="w-element" data-element-kind={element.kind}>
      <ElementBody element={element} />
    </div>
  );
}

/** Draw one element's body; ElementView owns the kind wrapper. */
function ElementBody({ element }: { element: PluginElement }) {
  const blank = element.reason ? <p className="w-note">{element.reason}</p> : null;
  if (element.kind === 'metric') {
    return (
      <>
        <p className="w-big">{element.value ?? ''}</p>
        {element.label ? <p className="w-note">{element.label}</p> : null}
        {blank}
      </>
    );
  }
  if (element.kind === 'text') {
    return (
      <>
        {element.label ? <p className="w-list-title">{element.label}</p> : null}
        <p className="w-note">{element.text ?? ''}</p>
        {blank}
      </>
    );
  }
  if (element.kind === 'delta') {
    return (
      <p className="w-note">
        {element.label ? `${element.label}: ` : ''}{element.value ?? ''} {element.direction ?? ''}
      </p>
    );
  }
  if (element.kind === 'progress') {
    const value = typeof element.value === 'number' ? element.value : 0;
    const target = typeof element.target === 'number' && element.target > 0 ? element.target : 0;
    const pct = target > 0 ? Math.max(0, Math.min(100, (value / target) * 100)) : 0;
    return (
      <>
        {element.label ? <p className="w-list-title">{element.label}</p> : null}
        <div className="w-progress" role="progressbar" aria-valuenow={Math.round(pct)} aria-valuemin={0} aria-valuemax={100}>
          <span style={{ width: `${pct}%` }} />
        </div>
        <p className="w-note">{target > 0 ? `${value} of ${target}${element.unit ? ` ${element.unit}` : ''}` : 'No target reported.'}</p>
        {blank}
      </>
    );
  }
  if (element.kind === 'list') {
    const rows = (element.rows ?? []) as PluginListRow[];
    if (!rows.length) return blank;
    return (
      <div className="w-list-block">
        {element.title ? <p className="w-list-title">{element.title}</p> : null}
        <ul className="w-list">
          {rows.map((row, i) => (
            <li key={i}>
              <span className="w-list-primary">{row.primary ?? ''}</span>
              {row.secondary ? <span className="w-list-secondary">{row.secondary}</span> : null}
              {row.meta ? <span className="w-list-meta">{row.meta}</span> : null}
            </li>
          ))}
        </ul>
      </div>
    );
  }
  if (element.kind === 'table') {
    const rows = (element.rows ?? []) as string[][];
    const columns = element.columns ?? [];
    if (!columns.length) return blank;
    return (
      <div className="w-table-block">
        {element.title ? <p className="w-list-title">{element.title}</p> : null}
        <table className="w-table">
          <thead>
            <tr>{columns.map((column, i) => <th key={i}>{column}</th>)}</tr>
          </thead>
          <tbody>
            {rows.map((row, r) => (
              <tr key={r}>{row.map((cell, c) => <td key={c}>{cell}</td>)}</tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }
  if (element.kind === 'sparkline' && element.points && element.points.length > 1) {
    const min = Math.min(...element.points);
    const max = Math.max(...element.points);
    const span = max - min || 1;
    const coords = element.points.map((point, index) => {
      const x = (index / (element.points!.length - 1)) * 100;
      const y = 28 - ((point - min) / span) * 24;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    }).join(' ');
    return (
      <svg viewBox="0 0 100 30" role="img" aria-label={element.label || 'History'}>
        <polyline points={coords} fill="none" stroke="currentColor" strokeWidth="1.6" />
      </svg>
    );
  }
  if (element.kind === 'status') {
    return (
      <p className={`w-status w-tone-${element.tone || 'ok'}`}>
        {element.text || element.reason || ''}
      </p>
    );
  }
  if (element.kind === 'timeline') {
    const items = (element.items ?? []) as PluginTimelineItem[];
    if (!items.length) return blank;
    return (
      <div className="w-list-block">
        {element.title ? <p className="w-list-title">{element.title}</p> : null}
        <ol className="w-timeline">
          {items.map((item, i) => (
            <li key={i}>
              <span className="w-list-meta">{item.time ?? ''}</span>
              <span className="w-list-primary">{item.title ?? ''}</span>
              {item.meta ? <span className="w-list-secondary">{item.meta}</span> : null}
            </li>
          ))}
        </ol>
      </div>
    );
  }
  if (element.kind === 'checklist') {
    const items = (element.items ?? []) as PluginChecklistItem[];
    if (!items.length) return blank;
    return (
      <div className="w-list-block">
        {element.title ? <p className="w-list-title">{element.title}</p> : null}
        <ul className="w-checklist">
          {items.map((item, i) => (
            <li key={i} className={item.done ? 'is-done' : ''}>
              <span aria-hidden="true">{item.done ? '✓' : '○'}</span>
              <span className="w-list-primary">{item.text ?? ''}</span>
              {item.due ? <span className="w-list-meta">{item.due}</span> : null}
            </li>
          ))}
        </ul>
      </div>
    );
  }
  return <p className="w-note">{element.text ?? element.value ?? ''}</p>;
}

/**
 * The elements this build knows how to draw. A reading that appends
 * anything else draws nothing rather than an empty box, so a newer server
 * degrades quietly.
 */
export function drawableElements(elements: PluginElement[] | undefined): PluginElement[] {
  return (elements ?? []).filter((element) => knownKind(element.kind));
}

/** One citation the drilldown prints: a fact's id and source, or a desk
 * entity's name and fact count. A fact's text never travels, so none can
 * be printed. */
function whyCitation(fact: NonNullable<InsightWhyItem['facts']>[number]): string {
  return 'id' in fact ? `Fact ${fact.id} from ${fact.source}` : `${fact.name}, ${fact.factCount} notes`;
}

/**
 * The receipts block's provenance drilldown: a native disclosure, so the
 * detail costs no script and no space until it is asked for. The entries
 * print as the server bounded them; this is the one markup both tiles'
 * surfaces draw.
 */
function WhyDetails({ items }: { items: InsightWhyItem[] }) {
  return (
    <details className="w-why">
      <summary>Why</summary>
      <ul className="w-why-list">
        {items.map((item, i) => (
          <li key={i}>
            <span className="w-why-claim">{item.claim}</span>
            {item.columns?.length ? <span className="w-why-meta">Columns: {item.columns.join(', ')}</span> : null}
            {item.cells?.length ? <span className="w-why-meta">Cells: {item.cells.join(', ')}</span> : null}
            {item.rule ? <span className="w-why-meta">Rule: {item.rule}</span> : null}
            {item.facts?.length ? (
              <span className="w-why-meta">Cites: {item.facts.map(whyCitation).join(' · ')}</span>
            ) : null}
          </li>
        ))}
      </ul>
    </details>
  );
}

/**
 * The tile's sitting delta line, drawn at the top of the tile whatever its
 * state, an attention tile included. The line is the server's sentence,
 * printed as it came; a tile without one draws nothing.
 */
export function DeltaBanner({ block }: { block: InsightBlock | undefined }) {
  if (!block || block.kind !== 'delta') return null;
  return <p className="w-delta-banner">{block.text}</p>;
}

/**
 * The reading's lines below the elements: receipts (with its why
 * drilldown), falsify and note, in the order the server resolved them. A
 * delta block never renders here (DeltaBanner owns the top of the tile),
 * and a kind this build does not know draws nothing, so a newer server
 * degrades quietly.
 */
export function InsightBlocks({ blocks }: { blocks: InsightBlock[] }) {
  return (
    <>
      {blocks.map((block, i) =>
        block.kind === 'delta' ? null : (
          <Fragment key={i}>
            <p className="w-note">{block.text}</p>
            {block.kind === 'receipts' && block.why?.length ? <WhyDetails items={block.why} /> : null}
          </Fragment>
        ),
      )}
    </>
  );
}

interface PressOfferProps {
  press: InsightPress;
  onRefetch: () => Promise<void>;
  onExpired: () => void;
}

/**
 * The reading's press: one model call, offered under the reading and spent
 * only when it is pressed. The disclosure arrives with the answer and is
 * drawn above the draft, so no stage action is ever offered before it; a
 * refusal is the desk's own sentence and offers nothing beside it.
 */
export function PressOffer({ press, onRefetch, onExpired }: PressOfferProps) {
  const [busy, setBusy] = useState(false);
  const [action, setAction] = useState<'press' | 'stage' | null>(null);
  const [answer, setAnswer] = useState<Partial<InsightAnswer> | null>(null);
  const [refusal, setRefusal] = useState('');
  const [staged, setStaged] = useState<'' | 'staged' | 'existing'>('');
  const [stagedCard, setStagedCard] = useState('');
  const pressPhase =
    press.kind === 'reply-draft'
      ? 'Drafting the reply'
      : press.kind === 'check-counter'
        ? 'Checking the counter-evidence'
        : 'Explaining this range';
  // Nothing shows under 100 ms on either the control or its placeholder,
  // and the answer replaces the placeholder in place. The press and the
  // stage are model calls: their phase (and the stage button while staging)
  // carries the face (spec 030), the refusal holds it blocked, and the
  // dim gate stays quiet so one wait is one activity.
  const busyShown = useBusy(busy, 100, { quiet: true });
  const placeholder = usePhase(busy && action === 'press', pressPhase, 100, 30000, {
    mood: 'thinking',
    failed: refusal,
  });
  // The stage button leaves the tree the moment its answer lands, so its
  // wait is held by this phase hook instead (the label keeps the face's
  // old stage wording; the page copy is the button's own).
  usePhase(busy && action === 'stage', 'Staging reply card', 100, 30000, {
    mood: 'thinking',
    failed: refusal,
  });

  /**
   * Spend the press: post it once and keep whichever of the answer, the
   * refusal or the staged card came back, clearing whatever the previous
   * press left showing.
   */
  async function send(stage: boolean) {
    setBusy(true);
    setAction(stage ? 'stage' : 'press');
    setRefusal('');
    if (!stage) {
      setAnswer(null);
      setStaged('');
      setStagedCard('');
    }
    // The press travels verbatim: the card's payload is the request, so the
    // SPA spreads it rather than re-assembling it field by field, and stage
    // is the one field a second press adds.
    const { label: _label, route: _route, ...rest } = press;
    const body: PressBody = stage ? { ...rest, stage: true } : rest;
    let result;
    try {
      result = await pressReading(press.route, body);
    } catch {
      setBusy(false);
      setAction(null);
      setRefusal('The dashboard could not reach its own server; nothing was drafted. Try again.');
      return;
    }
    setBusy(false);
    setAction(null);
    if (result.status === 401) {
      onExpired();
      return;
    }
    if (!result.ok) {
      setRefusal(result.data.error || `The desk answered ${result.status} without a sentence; nothing was drafted. Try again.`);
      return;
    }
    if (stage) {
      setStaged(result.data.staged === false ? 'existing' : 'staged');
      setStagedCard(result.data.cardId ?? '');
      await onRefetch();
      return;
    }
    setStaged('');
    setAnswer(result.data);
  }

  const disclosure = answer?.disclosure ?? [];
  const stageOffered = press.kind === 'reply-draft' && answer?.status === 'draft' && !staged;

  return (
    <div className="w-body-inner" aria-busy={busy ? 'true' : undefined}>
      <Button
        tone="secondary"
        className="btn-sm"
        disabled={busy}
        pending={busyShown && action === 'press'}
        pendingLabel={
          press.kind === 'reply-draft'
            ? 'Drafting the reply...'
            : press.kind === 'check-counter'
              ? 'Checking the counter-evidence...'
              : 'Explaining this range...'
        }
        quiet
        onClick={() => send(false)}
      >
        {press.label}
      </Button>
      {refusal ? <div className="alert" role="alert">{refusal}</div> : null}
      {placeholder.shown ? (
        <PendingBody
          phase={pressPhase}
          slow={placeholder.slow}
          lines={press.kind === 'reply-draft' ? 5 : 3}
          className="w-note press-placeholder"
          quiet
        />
      ) : null}
      {disclosure.length ? (
        <ul className="w-list" aria-label="What this press sends">
          {disclosure.map((line, i) => (
            <li key={i}>
              <span className="w-list-primary">{line}</span>
            </li>
          ))}
        </ul>
      ) : null}
      {(answer?.text ?? '')
        .split('\n')
        .filter((line) => line.trim())
        .map((line, i) => (
          <p key={i} className="w-note">{line}</p>
        ))}
      {answer?.note ? <p className="w-note">{answer.note}</p> : null}
      {answer?.source ? (
        <p className="w-note">
          Source: <span className="mono">{answer.source}</span>
        </p>
      ) : null}
      {stageOffered ? (
        <Button
          tone="secondary"
          className="btn-sm"
          disabled={busy}
          pending={busyShown && action === 'stage'}
          pendingLabel="Staging..."
          quiet
          onClick={() => send(true)}
        >
          Stage as a reply card
        </Button>
      ) : null}
      {staged === 'staged' ? (
        <p className="w-note" role="status">{`Staged as a card: ${stagedCard}. Open the inbox to accept or edit it.`}</p>
      ) : null}
      {staged === 'existing' ? (
        <p className="w-note" role="status">
          {`This reply was already staged as a card${stagedCard ? `: ${stagedCard}` : ''}. Open the inbox to accept or edit it.`}
        </p>
      ) : null}
    </div>
  );
}
