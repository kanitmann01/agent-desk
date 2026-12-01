// One installed plugin's dashboard card, rendered from the payload's
// plugin data (never server HTML). Fresh with a bound payload: the
// host-computed metrics and notes the ui-schema asked for. Fresh
// without one: the version and what it is reading. Attention: the
// cause and the honest note about Re-test, amber. The overflow menu
// re-tests the plugin's data source through the plugin endpoint and
// links the plugins page; the item refuses clicks while one is running.
import { useState } from 'react';
import { postJson } from '../api';
import type { PluginCard } from '../types';
import WidgetCard, { type CardMenuItem } from '../components/WidgetCard';
import TrackerCard from './TrackerCard';
import Button from '../components/Button';
import { PhaseLine } from '../components/feedback';
import { useBusy } from '../components/useBusy';
import { staleSince } from '../fmt';
import { WireState } from './cells';
import { DeltaBanner, ElementView, InsightBlocks, PressOffer } from './trackerParts';

// The reading's render parts moved to their own module so the tracker tile
// can draw them without importing this card. The public names stay here.
export { DeltaBanner, drawableElements, ElementView, InsightBlocks, PressOffer } from './trackerParts';

interface PluginCardViewProps {
  card: PluginCard;
  onRefetch: () => Promise<void>;
  onExpired: () => void;
}

/**
 * Choose the card's presentation: a tracker card and a setup card both hand
 * off to TrackerCard, an unconfigured install shows the wireframe and its setup
 * link, and a ready card renders its elements, insight and receipt actions.
 */
export default function PluginCardView({ card, onRefetch, onExpired }: PluginCardViewProps) {
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState('');
  // The wizard asks what a tile should show, so a workbook tile may carry a
  // face other than the classic one. It draws those elements like any other
  // card; the classic tracker card is what a tile without a chosen face gets.
  if (card.payload?.setup
      || (card.payload?.tracker && card.payload?.face !== 'ui-schema')
      || card.id === 'excel-report' || card.id.startsWith('excel-report~')) {
    return <TrackerCard card={card} onRefetch={onRefetch} onExpired={onExpired} />;
  }
  if (card.freshness === 'setup') {
    // Installed, not set up yet: the dotted wireframe and one action.
    const base = card.pluginId || card.id.split('~')[0];
    return (
      <div className="plugin-unset">
        <h3 className="cell-title">{card.title}</h3>
        <WireState
          wide
          line="Installed, not set up. It reads nothing until you choose what it watches."
          action={<Button tone="secondary" className="btn-sm" href={`/marketplace/plugin/${encodeURIComponent(base)}`}>Set up</Button>}
        />
      </div>
    );
  }
  const fresh = card.freshness === 'fresh';
  // A stale source keeps its last good value on the card, but not the live stamp.
  const sourceStale = card.payload?.source?.state === 'stale';
  const stamp = sourceStale
    ? { fresh: false, text: card.checkedAt ? staleSince(card.checkedAt) : 'Stale' }
    : fresh ? { fresh: true, text: 'live' } : { fresh: false, text: 'Re-test available' };
  const elements = fresh ? (card.payload?.elements ?? []) : [];
  // The sitting's delta rides the payload even on an attention tile, so it
  // is read off the card whatever its state; the reading's other lines only
  // render where the tile can stand behind them.
  const deltaBlock = card.payload?.insight?.blocks?.find((block) => block.kind === 'delta');
  const insight = fresh ? card.payload?.insight : undefined;
  const blocks = (insight?.blocks ?? []).filter((block) => block.kind !== 'delta');
  /**
   * Ask the server to run the plugin again, then refresh the card.
   *
   * A 401 expires the session; an unreachable server leaves a note instead of
   * a stale card.
   */
  async function retest() {
    setBusy(true);
    setNote('');
    let res;
    try {
      res = await postJson('/api/marketplace/retest', { id: card.id });
    } catch {
      setBusy(false);
      setNote('The dashboard could not reach its own server; the re-test did not run. Try again.');
      return;
    }
    if (res.status === 401) { setBusy(false); onExpired(); return; }
    if (!res.ok) {
      setBusy(false);
      setNote('The re-test did not run; try again in a moment.');
      return;
    }
    // The dim and the phase line hold until the fresh payload lands, so
    // the reader never sees the old card as if the re-test had finished.
    await onRefetch();
    setBusy(false);
  }

  const menuItems: CardMenuItem[] = fresh
    ? [{ label: 'Manage plugins', href: '/plugins' }]
    : [
        { label: 'Re-test now', onSelect: retest, disabled: busy },
        { label: 'Manage plugins', href: '/plugins' },
      ];

  return (
    <WidgetCard
      title={card.title}
      span="span-4"
      badge={card.pilot ? 'PILOT' : undefined}
      stamp={stamp}
      amber={!fresh}
      menuItems={menuItems}
      foot={`plugin v${card.version}`}
    >
      <PhaseLine active={busy} text="Re-testing the data source" mood="reading" failed={note} />
      <div className={busy ? 'w-body-stack region-busy' : 'w-body-stack'} aria-busy={busy ? 'true' : undefined}>
        <DeltaBanner block={deltaBlock} />
        {fresh && elements.length > 0 ? (
          elements.map((element, i) => <ElementView key={i} element={element} />)
        ) : fresh ? (
          <>
            <p className="w-big">{card.version}</p>
            <p className="w-note">reading the data source</p>
          </>
        ) : (
          <>
            <div className="alert" role="status">
              <p>{card.cause || 'data source has not run'}</p>
              <p>
                Re-test runs the plugin's data source again; the nightly probe
                does the same for every plugin.
              </p>
            </div>
            {note ? <div className="alert" role="alert">{note}</div> : null}
          </>
        )}
        <InsightBlocks blocks={blocks} />
        {card.manualMetric ? (
          <ManualValueForm pluginId={card.manualMetric} onRefetch={onRefetch} onExpired={onExpired} />
        ) : null}
      </div>
      {insight?.press ? (
        <PressOffer press={insight.press} onRefetch={onRefetch} onExpired={onExpired} />
      ) : null}
    </WidgetCard>
  );
}

/**
 * The small form a hand-kept number tile carries.
 *
 * A number nobody can set is a broken tile, so the tile itself asks for one.
 * Saving writes the plugin's own data file through the marketplace route and
 * then refreshes, which is what makes the value appear without a re-test.
 */
function ManualValueForm({ pluginId, onRefetch, onExpired }: {
  pluginId: string;
  onRefetch: () => Promise<void>;
  onExpired: () => void;
}) {
  const [value, setValue] = useState('');
  const [unit, setUnit] = useState('');
  const [target, setTarget] = useState('');
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState('');
  const [failed, setFailed] = useState(false);
  // The save's phase line carries the face (its failure holds blocked);
  // the dim gate and the button stay quiet (spec 030).
  const busyShown = useBusy(busy, 100, { quiet: true });

  /** Save the typed value, then refresh so the tile shows it. */
  async function save() {
    if (!value.trim()) return;
    setBusy(true);
    setNote('');
    setFailed(false);
    let res;
    try {
      res = await postJson('/api/marketplace/manual-value', {
        id: pluginId, value, unit, target,
      });
    } catch {
      setBusy(false);
      setFailed(true);
      setNote('The desk could not reach its server; the value was not saved. Try again.');
      return;
    }
    if (res.status === 401) { setBusy(false); onExpired(); return; }
    if (!res.ok) {
      setBusy(false);
      setFailed(true);
      const body = res.data as { message?: string } | null;
      setNote(body?.message || 'The value was not saved. Check the value and try again.');
      return;
    }
    setValue('');
    await onRefetch();
    setBusy(false);
    setNote('Saved.');
  }

  return (
    <form className="manual-value" aria-busy={busy ? 'true' : undefined} onSubmit={(event) => { event.preventDefault(); void save(); }}>
      <label className="w-note" htmlFor={`manual-${pluginId}`}>Set the value</label>
      <input id={`manual-${pluginId}`} type="number" inputMode="decimal" value={value}
             onChange={(event) => setValue(event.target.value)} required />
      <input type="text" value={unit} placeholder="Unit" aria-label="Unit"
             onChange={(event) => setUnit(event.target.value)} />
      <input type="number" inputMode="decimal" value={target} placeholder="Target"
             aria-label="Target" onChange={(event) => setTarget(event.target.value)} />
      <Button tone="secondary" type="submit" disabled={busy} pending={busyShown} pendingLabel="Saving..." quiet>Save</Button>
      <PhaseLine
        active={busy}
        text="Saving the value"
        className="w-note"
        failed={failed ? (note || 'The value was not saved') : false}
      />
      {note ? <p className={failed ? 'w-note alert' : 'w-note'} role={failed ? 'alert' : 'status'}>{note}</p> : null}
    </form>
  );
}
