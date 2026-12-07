// One roster entry and its run form: the brief goes to the existing run
// endpoint as JSON, the button shows the in-flight state, and a refusal
// keeps the typed words so nothing has to be retyped.
import { useId, useState, type FormEvent } from 'react';
import { postJson } from '../api';
import Button from '../components/Button';
import Notice from '../components/Notice';
import { useBusy } from '../components/useBusy';
import type { AgentRunResult, RosterAgent } from './types';

interface RosterFormProps {
  agent: RosterAgent;
  /** A refusal's typed brief carried by the address, as the server page does. */
  initialBrief?: string;
  /** The recorded run, so the page can follow it and refresh its document. */
  onRan: (run: AgentRunResult, agent: RosterAgent) => void;
}

/** The server's own refusal sentence, never an invented one. */
function refusalText(data: unknown): string {
  const body = (data && typeof data === 'object')
    ? data as Record<string, unknown> : {};
  const message = typeof body.message === 'string' ? body.message : '';
  const error = typeof body.error === 'string' ? body.error : '';
  return message || error || 'The run was refused. Your brief is still here.';
}

/** One roster card: name, blurb, brief box and the run button. */
export default function RosterForm({ agent, initialBrief = '', onRan }: RosterFormProps) {
  const [brief, setBrief] = useState(initialBrief);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');
  const busy = useBusy(pending);
  const briefId = `brief-${agent.id}-${useId()}`;

  /** Post the brief; a refusal keeps it, a success clears it and follows the run. */
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const typed = brief;
    setError('');
    setPending(true);
    try {
      const result = await postJson('/agents/run', { agent: agent.id, brief: typed });
      if (!result.ok) {
        setError(refusalText(result.data));
        return;
      }
      setBrief('');
      onRan(result.data as AgentRunResult, agent);
    } catch {
      setError('The desk could not be reached just now. Your brief is still here; try again.');
    } finally {
      setPending(false);
    }
  }

  return (
    <article className="card" id={`agent-${agent.id}`}>
      <h3>{agent.name}</h3>
      <p>{agent.blurb}</p>
      <form className="cardform" onSubmit={(event) => void submit(event)} aria-busy={pending || undefined}>
        <label className="empty" htmlFor={briefId}>Brief</label>
        <textarea
          id={briefId}
          name="brief"
          rows={2}
          required
          value={brief}
          onChange={(event) => setBrief(event.target.value)}
          placeholder="e.g. the Q3 business review"
        />
        <Button
          type="submit"
          tone="primary"
          pending={busy}
          pendingLabel={`Running ${agent.name}...`}
        >
          Run {agent.name}
        </Button>
        {pending
          ? <p className="empty" role="status" aria-live="polite">Running {agent.name}...</p>
          : null}
        <Notice kind="alert" text={error} />
      </form>
    </article>
  );
}
