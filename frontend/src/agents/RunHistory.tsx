// The run history in the SPA (037-14): every recorded run newest first
// with its receipt, its artifact, and the actions that already exist as
// endpoints - feedback, redo and the research source choices. Nothing
// here invents a route: each control posts to the address the server
// page's own form posts to, and a success re-reads the document.
import { useId, useState } from 'react';
import { postJson } from '../api';
import Button from '../components/Button';
import Notice from '../components/Notice';
import { refusalText } from './outcome';
import type {
  AgentArtifact, AgentRun, ArtifactFailure, ArtifactLook, ArtifactSource,
  RosterAgent,
} from './types';

const USED_NOTHING = 'used nothing';

interface RunHistoryProps {
  runs: AgentRun[];
  roster: RosterAgent[];
  historyAvailable: boolean;
  /** Re-read the surface after an action landed. */
  onChanged: () => void;
  /** The page's one notice line, for an action's outcome or refusal. */
  onNotice: (text: string, kind: 'status' | 'alert') => void;
}

/** A run's agent name from the roster, with the deck's own name beside it. */
function agentName(roster: RosterAgent[], id: string): string {
  return roster.find((agent) => agent.id === id)?.name
    ?? (id === 'presentation' ? 'Presentation' : id);
}

/** The server page's timestamp shape, in the reader's own local time. */
function when(ts: number | null): string {
  if (ts === null || !Number.isFinite(ts)) return '';
  const date = new Date(ts * 1000);
  const pad = (value: number) => String(value).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} `
    + `${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

/** A stored artifact as text: the outline the page prints, never markup. */
function artifactText(artifact: AgentArtifact): string {
  if (artifact.kind === 'slides' || artifact.slides) {
    const lines: string[] = [];
    const title = String(artifact.title ?? '').trim();
    if (title) lines.push(title);
    const slides = Array.isArray(artifact.slides) ? artifact.slides : [];
    for (const slide of slides) {
      if (!slide || typeof slide !== 'object') continue;
      const row = slide as Record<string, unknown>;
      const slideTitle = String(row.title ?? '').trim();
      if (slideTitle) lines.push(slideTitle);
      const bullets = Array.isArray(row.bullets) ? row.bullets : [];
      for (const bullet of bullets) {
        const text = String(bullet).trim();
        if (text) lines.push(`- ${text}`);
      }
    }
    if (lines.length) return lines.join('\n');
  }
  if (artifact.kind === 'presentation') {
    return `Template ${artifact.templateId ?? ''} (${artifact.variant ?? ''}), `
      + `outline ${artifact.recipe ?? ''}.`;
  }
  return String(artifact.text ?? '');
}

/** One presentation source line: what was read, and when. */
function sourceLine(source: ArtifactSource): string {
  const label = source.label ?? source.title ?? '';
  const text = source.text ?? source.snippet ?? source.url ?? '';
  const at = source.at ? ` (${source.at})` : '';
  return `${label}: ${text}${at}`;
}

/** The planned slides a run could not fill, with the redo control. */
function Failures({ failures, onRedo, redoPending, redoFailed }: {
  failures: ArtifactFailure[];
  onRedo: () => void;
  redoPending: boolean;
  redoFailed: string;
}) {
  const entries = failures.filter((row) => row && typeof row === 'object');
  if (!entries.length) return null;
  const count = entries.length;
  const noun = count === 1 ? 'slide' : 'slides';
  const verb = count === 1 ? 'needs' : 'need';
  return (
    <>
      <p className="empty">{count} {noun} {verb} a redo:</p>
      <ul>
        {entries.map((row, index) => (
          <li key={`${row.index ?? index}-${index}`}>
            Slide {String(row.index ?? '')} ({row.role ?? ''}), {row.title ?? ''}: {row.reason ?? ''}
          </li>
        ))}
      </ul>
      <Button onClick={onRedo} pending={redoPending} pendingLabel="Redoing..."
        failed={redoFailed}>
        {count === 1 ? 'Redo the failed slide' : 'Redo the failed slides'}
      </Button>
    </>
  );
}

/** The paused research card: keep sources, continue with the desk's, or cancel. */
function SourceChoices({ artifact, onAction, pending, failed }: {
  artifact: AgentArtifact;
  onAction: (body: Record<string, unknown>, message: string) => void;
  pending: boolean;
  failed: string;
}) {
  const web = artifact.webSources ?? [];
  const [kept, setKept] = useState<Set<string>>(
    () => new Set(web.map((source) => String(source.id))));
  const toggle = (id: string) => {
    const next = new Set(kept);
    if (next.has(id)) next.delete(id); else next.add(id);
    setKept(next);
  };
  return (
    <>
      <pre>{artifactText(artifact)}</pre>
      {artifact.phase === 'awaiting-review' ? (
        <>
          {web.map((source) => {
            const id = String(source.id);
            return (
              <label key={id}>
                <input type="checkbox" name="keep" value={id} checked={kept.has(id)}
                  onChange={() => toggle(id)} />{' '}
                {source.title ?? ''} {source.url ?? ''} {source.snippet ?? ''}
              </label>
            );
          })}
          <Button tone="primary" pending={pending} pendingLabel="Building..."
            failed={failed}
            onClick={() => onAction({ keep: [...kept] }, 'The deck is built.')}>
            Build the deck
          </Button>
        </>
      ) : null}
      <Button pending={pending} pendingLabel="Building..." failed={failed}
        onClick={() => onAction(
          { continue: 'desk' }, 'The deck is built from the desk\'s own sources.')}>
        Continue with desk sources only
      </Button>
      {artifact.phase === 'awaiting-review' ? (
        <Button tone="danger" pending={pending} pendingLabel="Cancelling..."
          failed={failed}
          onClick={() => onAction({ continue: 'cancel' }, 'The run is cancelled.')}>
          Cancel
        </Button>
      ) : null}
    </>
  );
}

/** One written look beside the chosen one: its pptx, pdf and previews. */
function OtherLooks({ runId, looks, chosen }: {
  runId: number;
  looks: ArtifactLook[];
  chosen: string;
}) {
  const rows = looks.filter((look) => look && look.variant !== chosen);
  if (!rows.length) return null;
  return (
    <>
      <p className="empty">Both looks come from the same fill.</p>
      {rows.map((look) => {
        const variant = String(look.variant ?? '');
        const label = variant ? variant.charAt(0).toUpperCase() + variant.slice(1) : 'Other';
        const file = String(look.file ?? '').split('/').pop() ?? '';
        const pdf = String(look.pdf ?? '').split('/').pop() ?? '';
        return (
          <div key={variant || label}>
            <p className="empty">Also in the {label.toLowerCase()} look:</p>
            {file ? (
              <p><a href={`/agents/runs/${runId}/download?part=${file}`}>
                Download the {label} .pptx
              </a></p>
            ) : null}
            {(look.images ?? []).map((image) => {
              const name = String(image).split('/').slice(1).join('/');
              return (
                <p key={name}>
                  <img src={`/agents/runs/${runId}/download?part=${name}`}
                    alt={`${label} slide preview`} width={320} />
                </p>
              );
            })}
            {pdf ? (
              <p><a href={`/agents/runs/${runId}/download?part=${pdf}`}>
                Download the {label} PDF
              </a></p>
            ) : null}
          </div>
        );
      })}
    </>
  );
}

/** The artifact half of one run card, by kind and phase. */
function RunArtifact({ run, onAction, actionPending, actionFailed }: {
  run: AgentRun;
  onAction: (url: string, body: Record<string, unknown>, message: string) => void;
  actionPending: boolean;
  actionFailed: string;
}) {
  const artifact = run.artifact;
  if (!artifact) return null;
  const runId = run.id;
  if (artifact.kind === 'presentation') {
    const phase = String(artifact.phase ?? '');
    const live = ['planning', 'filling', 'writing'].includes(phase);
    if (live) {
      const waited = Date.now() / 1000 - run.createdTs;
      const sentence = {
        planning: "Planning the deck's slides.",
        filling: 'Filling the planned slides.',
        writing: 'Writing the deck.',
      }[phase] ?? 'Building the deck.';
      return (
        <p className="wait-line" role="status" data-run-phase={phase}>
          {sentence}{waited >= 30
            ? ' This is taking longer than usual; you may leave this page.' : ''}
        </p>
      );
    }
    if (phase === 'awaiting-review' || phase === 'research-failed') {
      return (
        <SourceChoices artifact={artifact} pending={actionPending} failed={actionFailed}
          onAction={(body, message) => onAction(
            `/agents/runs/${runId}/sources`, body, message)} />
      );
    }
    const failures = artifact.failures ?? [];
    const file = artifact.file ?? '';
    const sources = artifact.sources ?? [];
    if (!file && failures.length) {
      return (
        <>
          <pre>{artifactText(artifact)}</pre>
          <Failures failures={failures} redoPending={actionPending}
            redoFailed={actionFailed}
            onRedo={() => onAction(
              `/agents/runs/${runId}/redo`, {}, 'The deck is rebuilt.')} />
        </>
      );
    }
    if (!file) return <pre>{artifactText(artifact)}</pre>;
    return (
      <>
        <pre>{artifactText(artifact)}</pre>
        {sources.length ? (
          <>
            <p className="empty">This run used these sources:</p>
            <ul>{sources.map((source, index) => (
              <li key={index}>{sourceLine(source)}</li>
            ))}</ul>
          </>
        ) : null}
        {(artifact.fit ?? []).length ? (
          <>
            <p className="empty">Slides adjusted to fit:</p>
            <ul>{(artifact.fit ?? []).map((item, index) => (
              <li key={index}>{item}</li>
            ))}</ul>
          </>
        ) : null}
        <Failures failures={failures} redoPending={actionPending}
          redoFailed={actionFailed}
          onRedo={() => onAction(
            `/agents/runs/${runId}/redo`, {}, 'The deck is rebuilt.')} />
        <OtherLooks runId={runId} looks={artifact.looks ?? []}
          chosen={String(artifact.variant ?? '')} />
        {artifact.previewNote ? <p className="empty">{artifact.previewNote}</p> : null}
        {artifact.pdf ? (
          <p><a href={`/agents/runs/${runId}/download?part=pdf`}>Download PDF</a></p>
        ) : null}
        {(artifact.images ?? []).map((image) => {
          const name = String(image).split('/').pop() ?? '';
          return (
            <p key={name}>
              <img src={`/agents/runs/${runId}/download?part=${name}`}
                alt="Slide preview" width={320} />
            </p>
          );
        })}
        <p><a href={`/agents/runs/${runId}/download`}>Download .pptx</a></p>
      </>
    );
  }
  const text = artifactText(artifact);
  return text ? <pre>{text}</pre> : null;
}

/** One run row: what was asked, what happened, what it used, what it
 * produced, and how it landed. */
function RunCard({ run, roster, onChanged, onNotice }: {
  run: AgentRun;
  roster: RosterAgent[];
  onChanged: () => void;
  onNotice: (text: string, kind: 'status' | 'alert') => void;
}) {
  const [pending, setPending] = useState(false);
  const [actionError, setActionError] = useState('');
  const [feedback, setFeedback] = useState('');
  const [feedbackError, setFeedbackError] = useState('');
  const feedbackId = `feedback-${run.id}-${useId()}`;
  const name = agentName(roster, run.agentId);

  if (run.status === 'running') {
    return (
      <article className="card agents-card" data-run-state="running">
        <h3>{name}</h3>
        <p className="empty mono">{when(run.createdTs)}, building</p>
        <p>Brief: {run.brief}</p>
        <div className="agents-wait" aria-busy="true">
          <p className="wait-line">Building your deck. This can take a minute or two.</p>
        </div>
      </article>
    );
  }

  const state = run.status === 'degraded'
    ? `did not finish: ${run.cause}`
    : run.status === 'building' ? 'building now' : 'ok';

  /** Post one run action and report what the server said. */
  async function act(url: string, body: Record<string, unknown>, message: string) {
    if (pending) return;
    setActionError('');
    setPending(true);
    try {
      const result = await postJson(url, body);
      if (!result.ok) {
        const text = refusalText(result.data, 'The action was refused.');
        setActionError(text);
        onNotice(text, 'alert');
        return;
      }
      onNotice(message, 'status');
      onChanged();
    } catch {
      const text = 'The desk could not be reached just now. Try again.';
      setActionError(text);
      onNotice(text, 'alert');
    } finally {
      setPending(false);
    }
  }

  /** Record this run's feedback; a refusal keeps the typed words. */
  async function sendFeedback() {
    if (pending) return;
    setFeedbackError('');
    setPending(true);
    try {
      const result = await postJson(`/agents/runs/${run.id}/feedback`, { feedback });
      if (!result.ok) {
        setFeedbackError(refusalText(result.data, 'The feedback was refused.'));
        return;
      }
      onNotice('Feedback recorded.', 'status');
      onChanged();
    } catch {
      setFeedbackError('The desk could not be reached just now. Your words are still here.');
    } finally {
      setPending(false);
    }
  }

  const canRate = run.status !== 'degraded' && run.status !== 'building'
    && run.artifact !== null;
  return (
    <article className="card agents-card" id={`run-${run.id}`}>
      <h3>{name}</h3>
      <p className="empty mono">{when(run.createdTs)}, {state}</p>
      <p>Brief: {run.brief}</p>
      {run.facts.length ? (
        <>
          <p className="empty">This run used these facts from memory:</p>
          <ul>{run.facts.map((row, index) => (
            <li key={index}>{String(row.text ?? '')}</li>
          ))}</ul>
        </>
      ) : (
        <p className="empty">This run {USED_NOTHING} from memory.</p>
      )}
      <RunArtifact run={run} actionPending={pending} actionFailed={actionError}
        onAction={(url, body, message) => void act(url, body, message)} />
      {run.feedback ? (
        <p className="empty">
          Feedback{when(run.feedbackTs) ? ` (${when(run.feedbackTs)})` : ''}: {run.feedback}
        </p>
      ) : canRate ? (
        <form className="cardform" onSubmit={(event) => {
          event.preventDefault();
          void sendFeedback();
        }}>
          <label className="empty" htmlFor={feedbackId}>How did it land?</label>
          <textarea id={feedbackId} name="feedback" rows={2} required
            value={feedback} onChange={(event) => setFeedback(event.target.value)}
            placeholder="e.g. my manager liked it and wants it concise" />
          <Button type="submit" pending={pending} pendingLabel="Sending..."
            failed={feedbackError}>
            Send feedback
          </Button>
          <Notice kind="alert" text={feedbackError} />
        </form>
      ) : null}
    </article>
  );
}

/** The history: newest first, or the honest words for an absent store. */
export default function RunHistory({
  runs, roster, historyAvailable, onChanged, onNotice,
}: RunHistoryProps) {
  const live = runs.some((run) => run.status === 'running' || run.status === 'building');
  return (
    <>
      <h2>Run history</h2>
      <div id="agents-history" data-run-live={live ? '1' : undefined}>
        {!historyAvailable ? (
          <p className="empty">The run history is not available right now:
            the runs store could not be opened. Nothing was lost.</p>
        ) : runs.length ? (
          runs.map((run) => (
            <RunCard key={run.id} run={run} roster={roster}
              onChanged={onChanged} onNotice={onNotice} />
          ))
        ) : (
          <p className="empty">No runs yet. Give one of the agents above a brief.</p>
        )}
      </div>
    </>
  );
}
