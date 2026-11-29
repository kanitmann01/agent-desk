// The Memory page graph: how each knowledge point got into memory.
//
// Reads GET /api/memory/graph (the store's real rows) and draws them in
// the order agent-desk makes a point: where it came from, the fact, the
// observations reflected from facts, the entities facts link to. Above
// the picture, the pipeline strip counts each step of that path across
// the whole bank; beside it, the provenance panel answers "how was this
// made" for the selected point, step by step, with the moments the store
// recorded.
//
// Keyboard: the picture is one tab stop. Arrow keys move between points
// (up and down a column, left and right across columns), Enter or Space
// selects, Escape clears. Below 560px the picture becomes a list.
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type KeyboardEvent, type ReactNode } from 'react';
import { getJson } from '../api';
import { useFaceWait } from '../face/useFaceWait';
import { SkeletonLine, useBusy, useWaitPhase } from './feedback';
import { Glyph, GlyphShape } from './Glyph';
import { STEP_GLYPH, STEP_LABEL, glyphFor, kindWord, relation, stepUnit, when } from './copy';
import { COLUMNS, GAP, PILL, fitLabel, layoutGraph, lineage, neighbourFor, type Layout, type Placed } from './layout';
import type { GraphEdge, GraphNode, MemoryGraphData } from './types';

const LIST_BREAKPOINT = 560;
const REMOVABLE = new Set(['fact', 'entity', 'source', 'observation']);

type Load =
  | { state: 'loading' }
  | { state: 'ready'; data: MemoryGraphData }
  | { state: 'failed'; message: string };

export interface MemoryGraphProps {
  endpoint?: string;
  // 'page' sits on the Memory page; 'full' is the /memory/graph page.
  mode?: 'page' | 'full';
  // Tests pin the width; the page measures its own box.
  initialWidth?: number;
  // The Memory page draws its own header and pipeline; it turns these off.
  chrome?: boolean;
  // Bumped by the page after a write, so the picture re-reads the store.
  reloadKey?: number;
  // Select a point from outside the picture ("Show in graph").
  focusId?: string | null;
  // Offered on removable points (facts, entities, excerpts, observations).
  onRemove?: (node: GraphNode) => void;
}

/**
 * The provenance graph: read the store's rows, then draw them or say why not.
 *
 * One read per endpoint and reloadKey. Once a picture exists a re-read keeps
 * it on screen (dimmed, one line) instead of replacing it; a failed re-read
 * says the picture is the previous one and offers another try.
 */
export default function MemoryGraph({
  endpoint = '/api/memory/graph',
  mode = 'page',
  initialWidth,
  chrome = true,
  reloadKey = 0,
  focusId = null,
  onRemove,
}: MemoryGraphProps) {
  const [load, setLoad] = useState<Load>({ state: 'loading' });
  const loadRef = useRef<Load>({ state: 'loading' });
  const [refreshing, setRefreshing] = useState(false);
  const [refreshError, setRefreshError] = useState<string | null>(null);
  const [retryKey, setRetryKey] = useState(0);
  const [selected, setSelected] = useState<string | null>(null);
  useFaceWait('graph-first-read', {
    active: load.state === 'loading',
    delayMs: 1000,
    label: 'Reading the graph…',
    mood: 'reading',
    quiet: true,
    failed: load.state === 'failed' ? load.message : false,
  });

  useEffect(() => {
    if (focusId) setSelected(focusId);
  }, [focusId]);

  useEffect(() => {
    let live = true;
    const initial = loadRef.current.state !== 'ready';
    if (!initial) setRefreshing(true);
    getJson(endpoint)
      .then((res) => {
        if (!live) return;
        if (res.ok) {
          const next: Load = { state: 'ready', data: res.data as MemoryGraphData };
          loadRef.current = next;
          setLoad(next);
          setRefreshError(null);
        } else {
          const message = res.status === 401
            ? 'Your session ended. Open the app from its shortcut to get a fresh link.'
            : ((res.data as { error?: string }).error
              ? `The graph could not be read: ${(res.data as { error?: string }).error}`
              : 'The graph could not be read.');
          if (initial) {
            const next: Load = { state: 'failed', message };
            loadRef.current = next;
            setLoad(next);
          } else {
            setRefreshError(`${message} You are looking at the previous picture.`);
          }
        }
      })
      .catch(() => {
        if (!live) return;
        const message = 'The graph could not reach its own server.';
        if (initial) {
          const next: Load = { state: 'failed', message };
          loadRef.current = next;
          setLoad(next);
        } else {
          setRefreshError(`${message} You are looking at the previous picture.`);
        }
      })
      .finally(() => live && setRefreshing(false));
    return () => {
      live = false;
    };
  }, [endpoint, reloadKey, retryKey]);

  if (load.state === 'loading') {
    return <GraphLoading />;
  }
  if (load.state === 'failed') {
    return (
      <section className="mg" aria-label="Memory graph">
        <p className="mg-quiet" role="alert">{load.message}</p>
      </section>
    );
  }
  return (
    <Ready data={load.data} mode={mode} selected={selected} onSelect={setSelected}
      initialWidth={initialWidth} chrome={chrome} onRemove={onRemove}
      refreshing={refreshing} refreshError={refreshError}
      onRetry={() => { setRefreshError(null); setRetryKey((n) => n + 1); }} />
  );
}

/** One quiet refresh line, never a wipe of the picture that is already there. */
function GraphRefreshLine({ active, error, onRetry }: { active: boolean; error: string | null; onRetry: () => void }) {
  // A refresh's end is not news, but its read still holds the face.
  const busy = useBusy(active, 100, {
    quiet: true, label: 'Refreshing the graph…', mood: 'reading', failed: error ?? false,
  });
  if (error) {
    return (
      <p className="mg-refresh-line" role="alert">
        {error}
        <button type="button" className="mg-retry" onClick={onRetry}>Try again</button>
      </p>
    );
  }
  if (!busy) return null;
  return (
    <p className="mg-refresh-line" role="status">
      <span className="mem-busy-dot" aria-hidden="true" />
      Refreshing the graph…
    </p>
  );
}

/** The first wait, shaped like the graph it will become. */
function GraphLoading() {
  const phase = useWaitPhase(true);
  return (
    <section className={`mg${phase === 'idle' ? '' : ' mg-skeleton'}`} aria-busy="true" aria-label="Memory graph">
      {phase !== 'idle' && (
        <>
          <p className="mg-feedback-phase" role="status">Reading the graph…</p>
          <header className="mg-head" aria-hidden="true">
            <div>
              <SkeletonLine className="mem-skeleton-title" />
              <SkeletonLine />
            </div>
          </header>
          <ol className="mg-pipeline" aria-hidden="true">
            {[0, 1, 2, 3, 4, 5].map((index) => (
              <li className="mg-step" key={index}>
                <SkeletonLine className="mem-skeleton-short" />
                <SkeletonLine className="mem-skeleton-block" />
                <SkeletonLine />
              </li>
            ))}
          </ol>
          <div className="mg-body" aria-hidden="true">
            <div className="mg-canvas">
              <div className="mg-picture">
                <SkeletonLine className="mem-skeleton-title" />
                <SkeletonLine />
                <SkeletonLine />
                <SkeletonLine className="mem-skeleton-short" />
              </div>
            </div>
            <aside className="mg-detail">
              <SkeletonLine className="mem-skeleton-short" />
              <SkeletonLine />
              <SkeletonLine />
            </aside>
          </div>
        </>
      )}
    </section>
  );
}

/**
 * The graph once its rows are in: header, pipeline strip, then the picture.
 *
 * A bank with no facts or observations shows EmptyGraph in the picture's place;
 * with chrome off the enclosing page draws the header and pipeline itself.
 */
function Ready({
  data,
  mode,
  selected,
  onSelect,
  initialWidth,
  chrome = true,
  onRemove,
  refreshing,
  refreshError,
  onRetry,
}: {
  data: MemoryGraphData;
  mode: 'page' | 'full';
  selected: string | null;
  onSelect: (id: string | null) => void;
  initialWidth?: number;
  chrome?: boolean;
  onRemove?: (node: GraphNode) => void;
  refreshing: boolean;
  refreshError: string | null;
  onRetry: () => void;
}) {
  const facts = data.nodes.filter((node) => node.kind === 'fact');
  const entities = data.nodes.filter((node) => node.kind === 'entity');
  const sources = data.nodes.filter((node) => node.kind === 'source');
  const empty = !data.nodes.some((node) => node.kind === 'fact' || node.kind === 'observation');
  const byId = useMemo(() => new Map(data.nodes.map((node) => [node.id, node])), [data.nodes]);
  const chosen = selected ? byId.get(selected) ?? null : null;

  return (
    <section className={`mg mg-${mode}${chrome ? '' : ' mg-bare'}${refreshing ? ' is-refreshing' : ''}`}
      aria-busy={refreshing || undefined}
      aria-label={chrome ? undefined : 'Provenance graph'} aria-labelledby={chrome ? 'mg-title' : undefined}>
      <GraphRefreshLine active={refreshing} error={refreshError} onRetry={onRetry} />
      {chrome && (<>
      <header className="mg-head">
        <div>
          <h2 id="mg-title">How this memory was made</h2>
          <p className="mg-sub">
            {empty
              ? 'Nothing is remembered yet. Each step below counts as it happens.'
              : `${count(facts.length, 'fact')} from ${count(sources.length, 'retained excerpt')}, linked to ${count(entities.length, 'entity', 'entities')}. Select any point to trace it back.`}
          </p>
        </div>
        {mode === 'page' && !empty && <a className="mg-open" href="/memory/graph">Open full page</a>}
      </header>

      <ol className="mg-pipeline" aria-label="How a knowledge point is made">
        {data.pipeline.map((step, index) => {
          const unit = stepUnit(step.step, step.count, step.waiting);
          return (
            <li key={step.step} className="mg-step">
              <span className="mg-step-top">
                <span className="mg-step-index mono">{String(index + 1).padStart(2, '0')}</span>
                <Glyph kind={STEP_GLYPH[step.step]} />
                <span className="mg-step-name" title={STEP_LABEL[step.step]}>{STEP_LABEL[step.step]}</span>
              </span>
              <span className="mg-step-count mono" tabIndex={0} title={unit}>{unit}</span>
              <span className="mg-step-text">{step.text}</span>
            </li>
          );
        })}
      </ol>
      </>)}

      {empty ? (
        <EmptyGraph />
      ) : (
        <Body data={data} selected={selected} onSelect={onSelect} mode={mode} initialWidth={initialWidth}
          detail={<Provenance node={chosen} data={data} byId={byId} onSelect={onSelect} onRemove={onRemove} />} />
      )}
      {data.truncated && (
        <p className="mg-quiet">Showing the newest points only. The full page takes a date window.</p>
      )}
    </section>
  );
}

/** A number with its noun, pluralised unless it is exactly one. */
function count(n: number, noun: string, plural = `${noun}s`): string {
  return `${n} ${n === 1 ? noun : plural}`;
}

/** The zero state: a ghost of the four columns beside what to do about it. */
function EmptyGraph() {
  return (
    <div className="mg-empty">
      <div className="mg-empty-ghost" aria-hidden="true">
        {COLUMNS.map((column) => (
          <div key={column.id} className="mg-empty-col" style={{ flexGrow: column.weight }}>
            <span className="mg-col-title" title={column.title}>{column.title}</span>
            <span className="mg-ghost-pill" />
            <span className="mg-ghost-pill short" />
          </div>
        ))}
      </div>
      <div className="mg-empty-copy">
        <h3>No knowledge points yet</h3>
        <p>
          Points arrive as you work: facts captured from the <a href="/assistant">Assistant</a> and
          Research wait for your review on this page or in the <a href="/inbox">Inbox</a>. You can also
          type one, or turn on Sample data in <a href="/settings">Settings</a> to see a labelled example.
        </p>
      </div>
    </div>
  );
}

/**
 * The content width of the element the returned ref is attached to.
 *
 * Measured once after mount and again on every resize, never counting padding
 * as canvas; initial skips measuring, which is how tests pin a width.
 */
function useWidth(initial?: number) {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(initial ?? 0);
  useEffect(() => {
    const element = ref.current;
    if (!element || initial) return;
    /** Set the width to the element's content box, so padding never counts. */
    const measure = () => {
      const style = getComputedStyle(element);
      const padding = parseFloat(style.paddingLeft) + parseFloat(style.paddingRight);
      setWidth(Math.max(element.clientWidth - (Number.isFinite(padding) ? padding : 0), 0));
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    return () => observer.disconnect();
  }, [initial]);
  return [ref, width] as const;
}

// The picture and the provenance panel side by side; below the list
// breakpoint the picture becomes a list and the panel opens under the
// selected row, where the reader's eye already is.
/**
 * The picture or the list, with the provenance panel beside or below it.
 *
 * Below LIST_BREAKPOINT the picture becomes a list and the panel opens under
 * the selected row; nothing renders until the first width is known.
 */
function Body({
  data,
  selected,
  onSelect,
  mode,
  initialWidth,
  detail,
}: {
  data: MemoryGraphData;
  selected: string | null;
  onSelect: (id: string | null) => void;
  mode: 'page' | 'full';
  initialWidth?: number;
  detail: ReactNode;
}) {
  const [ref, width] = useWidth(initialWidth);
  const list = width > 0 && width < LIST_BREAKPOINT;
  return (
    <div className={`mg-body${list ? ' is-list' : ''}`}>
      <div className="mg-canvas" ref={ref}>
        {width === 0 ? null : list ? (
          <GraphList data={data} selected={selected} onSelect={onSelect} detail={detail} />
        ) : (
          <GraphPicture data={data} width={width} selected={selected} onSelect={onSelect} mode={mode} />
        )}
      </div>
      {!list && detail}
    </div>
  );
}

/**
 * Return the SVG path for one edge.
 *
 * The provenance edges leave the earlier column on its right and arrive at the
 * later column's left. Temporal and semantic edges bulge from one pill's own
 * side instead, negative for temporal and positive for semantic, so the two
 * kinds never lie on top of each other.
 */
function edgePath(a: Placed, b: Placed, edge: GraphEdge): string {
  if (edge.type === 'temporal' || edge.type === 'semantic') {
    const side = edge.type === 'temporal' ? a.x : a.x + a.width;
    const bulge = Math.min(GAP - 8, 10 + Math.abs(b.y - a.y) * 0.12) * (edge.type === 'temporal' ? -1 : 1);
    return `M${side} ${a.y}C${side + bulge} ${a.y} ${side + bulge} ${b.y} ${side} ${b.y}`;
  }
  const [left, right] = a.column <= b.column ? [a, b] : [b, a];
  const x1 = left.x + left.width;
  const x2 = right.x;
  const mid = (x2 - x1) / 2;
  return `M${x1} ${left.y}C${x1 + mid} ${left.y} ${x2 - mid} ${right.y} ${x2} ${right.y}`;
}

// Labels wrap to two lines (CSS line-clamp), so a pill's height is
// whatever its label renders at. Measure after paint and lay out again:
// heights feed the rows, and the widest entity name sizes its column so
// names show whole. The effect runs after every render and only sets
// state when a measure moved, so it settles in two passes (column
// widths, then heights); a late font load re-renders and measures again.
const LABEL_X = 25;

/**
 * The measured pill heights and widest entity label, as layout options.
 *
 * Measured after paint, with state replaced only when a measurement moved, so a
 * stable picture stops re-rendering after the second pass. Attach the returned
 * ref to each node's label; a node with no measured height is absent from the
 * map, and the layout falls back to one line for it.
 */
function useLabelMeasure() {
  const boxes = useRef(new Map<string, { el: HTMLDivElement; kind: GraphNode['kind'] }>());
  const [options, setOptions] = useState<{ heights: Map<string, number>; entityText?: number }>(() => ({ heights: new Map() }));
  const [, setFontsTick] = useState(0);

  useEffect(() => {
    let live = true;
    document.fonts?.ready.then(() => live && setFontsTick((n) => n + 1)).catch(() => {});
    return () => { live = false; };
  }, []);

  useLayoutEffect(() => {
    const heights = new Map<string, number>();
    let entityText: number | undefined;
    for (const [id, { el, kind }] of boxes.current) {
      const h = el.offsetHeight;
      if (h > 0) heights.set(id, h);
      if (kind === 'entity') {
        const text = el.querySelector('span')?.getBoundingClientRect().width ?? 0;
        if (text > 0) entityText = Math.max(entityText ?? 0, Math.ceil(text));
      }
    }
    setOptions((prev) => {
      const same = prev.entityText === entityText
        && prev.heights.size === heights.size
        && [...heights].every(([id, h]) => Math.abs((prev.heights.get(id) ?? -1) - h) < 0.5);
      return same ? prev : { heights, entityText };
    });
  });

  const ref = useCallback((node: GraphNode) => (el: HTMLDivElement | null) => {
    if (el) boxes.current.set(node.id, { el, kind: node.kind });
    else boxes.current.delete(node.id);
  }, []);
  return { options, ref };
}

/**
 * The SVG picture: column titles, edges, pills and the link key beneath.
 *
 * The picture is one tab stop that remembers the last focused node; Enter and
 * Space toggle the selection, Escape clears it, and the arrow keys walk the
 * layout.
 */
function GraphPicture({
  data,
  width,
  selected,
  onSelect,
  mode,
}: {
  data: MemoryGraphData;
  width: number;
  selected: string | null;
  onSelect: (id: string | null) => void;
  mode: 'page' | 'full';
}) {
  const measured = useLabelMeasure();
  const layout: Layout = useMemo(
    () => layoutGraph(data.nodes, data.edges, width, measured.options),
    [data, width, measured.options],
  );
  const lit = useMemo(() => (selected ? lineage(selected, data.edges) : null), [selected, data.edges]);
  const [focusId, setFocusId] = useState<string | null>(null);
  const nodeRefs = useRef(new Map<string, SVGGElement>());
  const order = useMemo(
    () => [...layout.placed.values()].sort((a, b) => a.column - b.column || a.y - b.y),
    [layout],
  );
  const tabStop = focusId ?? selected ?? order[0]?.node.id ?? null;

  const move = useCallback((id: string | null) => {
    if (!id) return;
    setFocusId(id);
    nodeRefs.current.get(id)?.focus();
  }, []);

  /** Enter and Space toggle the selection, Escape clears it, arrows move. */
  function onKey(event: KeyboardEvent<SVGGElement>, id: string) {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      onSelect(selected === id ? null : id);
    } else if (event.key === 'Escape') {
      onSelect(null);
    } else if (event.key === 'ArrowUp' || event.key === 'ArrowDown' || event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
      event.preventDefault();
      move(neighbourFor(layout, id, event.key));
    }
  }

  return (
    <div className="mg-picture">
      <div className="mg-cols" aria-hidden="true">
        {layout.columns.map((entry) => (
          <span key={entry.column.id} className="mg-col-title" title={entry.column.title} style={{ left: entry.x, width: entry.width }}>
            {entry.column.title}
          </span>
        ))}
      </div>
      <div className={`mg-scroll${mode === 'full' ? ' mg-scroll-full' : ''}`}>
        <svg
          className="mg-svg"
          width={width}
          height={layout.height}
          viewBox={`0 0 ${width} ${layout.height}`}
          role="group"
          aria-label={`Memory graph, ${layout.placed.size} points. Arrow keys move between points, Enter selects, Escape clears.`}
        >
          <g className="mg-edges">
            {data.edges.map((edge) => {
              const a = layout.placed.get(edge.source);
              const b = layout.placed.get(edge.target);
              if (!a || !b) return null;
              const on = lit ? lit.has(edge.source) && lit.has(edge.target) && (edge.source === selected || edge.target === selected || isProvenance(edge)) : false;
              const dim = lit && !on;
              return (
                <path
                  key={`${edge.type}:${edge.source}:${edge.target}`}
                  className={`mg-edge mg-edge-${edge.type}${on ? ' is-lit' : ''}${dim ? ' is-dim' : ''}`}
                  d={edgePath(a, b, edge)}
                />
              );
            })}
          </g>
          <g className="mg-nodes">
            {order.map((place) => {
              const { node } = place;
              const isSelected = node.id === selected;
              const dim = lit ? !lit.has(node.id) : false;
              return (
                <g
                  key={node.id}
                  ref={(el) => {
                    if (el) nodeRefs.current.set(node.id, el);
                    else nodeRefs.current.delete(node.id);
                  }}
                  className={`mg-node mg-node-${node.kind}${isSelected ? ' is-selected' : ''}${dim ? ' is-dim' : ''}`}
                  transform={`translate(${place.x} ${place.y - place.height / 2})`}
                  role="button"
                  tabIndex={node.id === tabStop ? 0 : -1}
                  aria-pressed={isSelected}
                  aria-label={`${kindWord(node)}: ${node.label}`}
                  data-node-id={node.id}
                  onClick={() => {
                    setFocusId(node.id);
                    onSelect(isSelected ? null : node.id);
                  }}
                  onFocus={() => setFocusId(node.id)}
                  onKeyDown={(event) => onKey(event, node.id)}
                >
                  <title>{node.text}</title>
                  <rect className="mg-pill" width={place.width} height={place.height} rx={6} />
                  <g transform={`translate(13 ${PILL / 2})`}>
                    <GlyphShape kind={glyphFor(node)} />
                  </g>
                  <foreignObject x={LABEL_X} y={0} width={Math.max(place.width - LABEL_X - 10, 0)} height={place.height}>
                    <div className="mg-label" ref={measured.ref(node)}>
                      <div className="mg-label-text"><span>{node.label}</span></div>
                    </div>
                  </foreignObject>
                </g>
              );
            })}
          </g>
        </svg>
      </div>
      <EdgeKey data={data} />
    </div>
  );
}

/** True for the edges that record how a point was made, not mere likeness. */
function isProvenance(edge: GraphEdge): boolean {
  return edge.type === 'wrote' || edge.type === 'extracted' || edge.type === 'mentions' || edge.type === 'cites';
}

/**
 * The link legend: one row per edge type the picture actually contains.
 *
 * With no semantic edge present the key says why from the store's semantic
 * flag, rather than listing a link the reader cannot see.
 */
function EdgeKey({ data }: { data: MemoryGraphData }) {
  const present = new Set(data.edges.map((edge) => edge.type));
  const rows: { type: GraphEdge['type']; label: string }[] = [
    { type: 'wrote', label: 'wrote' },
    { type: 'extracted', label: 'extracted from' },
    { type: 'mentions', label: 'mentions' },
    { type: 'cites', label: 'cites' },
    { type: 'temporal', label: 'next in time' },
    { type: 'semantic', label: 'similar meaning' },
  ];
  return (
    <ul className="mg-key" aria-label="Link types">
      {rows.filter((row) => present.has(row.type)).map((row) => (
        <li key={row.type}>
          <svg width="22" height="8" aria-hidden="true">
            <path className={`mg-edge mg-edge-${row.type} is-key`} d="M1 4H21" />
          </svg>
          {row.label}
        </li>
      ))}
      {!present.has('semantic') && (
        <li className="mg-key-note">
          {data.semantic
            ? 'Similar-meaning links appear once facts are embedded.'
            : 'Similar-meaning links need Semantic memory on in Settings.'}
        </li>
      )}
    </ul>
  );
}

/**
 * The graph as sections of rows, one per column, for narrow screens.
 *
 * A row toggles the selection and opens the provenance panel inline beneath
 * itself, so the picture and its explanation stay in one column.
 */
function GraphList({
  data,
  selected,
  onSelect,
  detail,
}: {
  data: MemoryGraphData;
  selected: string | null;
  onSelect: (id: string | null) => void;
  detail: ReactNode;
}) {
  return (
    <div className="mg-list">
      {COLUMNS.map((column) => {
        const members = data.nodes.filter((node) => column.kinds.includes(node.kind));
        if (!members.length) return null;
        return (
          <section key={column.id} aria-label={column.title}>
            <h3 className="mg-col-title">{column.title}</h3>
            <ul>
              {members.map((node) => (
                <li key={node.id}>
                  <button
                    type="button"
                    className={`mg-row${node.id === selected ? ' is-selected' : ''}`}
                    aria-pressed={node.id === selected}
                    onClick={() => onSelect(node.id === selected ? null : node.id)}
                  >
                    <Glyph kind={glyphFor(node)} />
                    <span>{node.label}</span>
                  </button>
                  {node.id === selected && <div className="mg-inline-detail">{detail}</div>}
                </li>
              ))}
            </ul>
          </section>
        );
      })}
    </div>
  );
}

/**
 * How the selected point was made: its text, moments, steps and links.
 *
 * With no selection the panel explains the five kinds instead. Connected points
 * are grouped by the relation read from the selection, and only the removable
 * kinds offer onRemove.
 */
function Provenance({
  node,
  data,
  byId,
  onSelect,
  onRemove,
}: {
  node: GraphNode | null;
  data: MemoryGraphData;
  byId: Map<string, GraphNode>;
  onSelect: (id: string | null) => void;
  onRemove?: (node: GraphNode) => void;
}) {
  if (!node) {
    return (
      <aside className="mg-detail" aria-label="Provenance">
        <p className="mg-eyebrow">Provenance</p>
        <h3 className="mg-detail-title">Select a point to see how it was made</h3>
        <ul className="mg-legend">
          <li><Glyph kind="origin" /><span><b>Writer.</b> The action that wrote it: the Memory page, an inbox card you accepted, a plugin, the sample seed.</span></li>
          <li><Glyph kind="source" /><span><b>Retained excerpt.</b> A conversation you chose to save; facts are extracted from it.</span></li>
          <li><Glyph kind="fact" /><span><b>Fact.</b> A world fact, or an experience <Glyph kind="experience" /> of yours, kept in time order.</span></li>
          <li><Glyph kind="observation" /><span><b>Observation.</b> What a reflect run concluded, citing its facts.</span></li>
          <li><Glyph kind="entity" /><span><b>Entity.</b> A person, company or thing facts mention; shared entities join facts.</span></li>
        </ul>
      </aside>
    );
  }

  const groups = new Map<string, GraphNode[]>();
  for (const edge of data.edges) {
    const outward = edge.source === node.id;
    if (!outward && edge.target !== node.id) continue;
    const other = byId.get(outward ? edge.target : edge.source);
    if (!other) continue;
    const label = relation(edge.type, outward);
    const list = groups.get(label) ?? [];
    if (!list.includes(other)) list.push(other);
    groups.set(label, list);
  }

  const meta: [string, string][] = [];
  if (node.kind === 'fact') {
    meta.push(['Told to the desk', when(node.createdTs)]);
    if (node.occurredTs) meta.push(['Happened', when(node.occurredTs)]);
  } else if (node.kind === 'source') {
    meta.push(['Saved', when(node.createdTs)]);
    if (node.speaker) meta.push(['Speaker', node.speaker]);
  } else if (node.kind === 'entity') {
    if (node.aliases?.length) meta.push(['Also called', node.aliases.join(', ')]);
    meta.push(['Mentioned in', count(node.factCount ?? 0, 'fact')]);
  } else if (node.kind === 'observation') {
    meta.push(['First concluded', when(node.createdTs)]);
    meta.push(['Last updated', when(node.updatedTs)]);
  } else if (node.kind === 'origin') {
    meta.push(['Wrote here', count(node.factCount ?? 0, 'fact')]);
  }

  return (
    <aside className="mg-detail" aria-label="Provenance" aria-live="polite">
      <p className="mg-eyebrow">
        <Glyph kind={glyphFor(node)} />
        {kindWord(node)}
        {node.sample && <span className="mg-sample">Sample</span>}
      </p>
      <p className={`mg-detail-text${node.kind === 'source' ? ' is-quote' : ''}`}>{node.text}</p>
      {meta.length > 0 && (
        <dl className="mg-meta">
          {meta.map(([term, value]) => (
            <div key={term}>
              <dt>{term}</dt>
              <dd className="mono">{value}</dd>
            </div>
          ))}
        </dl>
      )}
      {node.steps.length > 0 && (
        <>
          <h4 className="mg-detail-h">How it was made</h4>
          <ol className="mg-steps">
            {node.steps.map((step, index) => (
              <li key={`${step.step}-${index}`}>
                <span className="mg-steps-name">
                  <Glyph kind={STEP_GLYPH[step.step]} />
                  {STEP_LABEL[step.step]}
                  {step.ts !== null && <time className="mono">{when(step.ts)}</time>}
                </span>
                <span className="mg-steps-text">{step.text}</span>
              </li>
            ))}
          </ol>
        </>
      )}
      {groups.size > 0 && (
        <>
          <h4 className="mg-detail-h">Connected</h4>
          <dl className="mg-links">
            {[...groups.entries()].map(([label, members]) => (
              <div key={label}>
                <dt>{label}</dt>
                <dd>
                  {members.slice(0, 6).map((other) => (
                    <button key={other.id} type="button" className="mg-chip" onClick={() => onSelect(other.id)}>
                      <Glyph kind={glyphFor(other)} />
                      <span>{other.kind === 'fact' || other.kind === 'source' || other.kind === 'observation' ? fitLabel(other.label, 260) : other.label}</span>
                    </button>
                  ))}
                  {members.length > 6 && <span className="mg-quiet">+{members.length - 6} more</span>}
                </dd>
              </div>
            ))}
          </dl>
        </>
      )}
      <div className="mg-detail-actions">
        {onRemove && REMOVABLE.has(node.kind) && (
          <button type="button" className="mg-remove" onClick={() => onRemove(node)}>
            {node.kind === 'entity' ? `Forget ${node.label}…` : 'Remove…'}
          </button>
        )}
        <button type="button" className="mg-clear" onClick={() => onSelect(null)}>Clear selection</button>
      </div>
    </aside>
  );
}
