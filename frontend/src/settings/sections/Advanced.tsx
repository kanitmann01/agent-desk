// Advanced (036-1): the Desk, Agent, Desk check, Updates, Presentation
// timeout, registry, addresses, Record, Skills and Activity log cards.
// The defaults are right for most people; every control answers in
// place and keeps its typed value on a refusal.
import { useRef, useState, type FormEvent, type ReactNode } from 'react';
import { postJson } from '../../api';
import Button from '../../components/Button';
import DataTable from '../../components/DataTable';
import Notice from '../../components/Notice';
import SectionCard from '../../components/SectionCard';
import ToggleRow from '../../components/ToggleRow';
import ChoiceRow from '../../components/ChoiceRow';
import { kindFor, whenText, wordFor, clockText } from '../vocabulary';
import { isChoiceKey } from '../vocabulary';
import type { DeskCheckFinding, SkillRow } from '../types';
import type { SectionProps } from './YourAI';

// The four ask-first classes in plain words, in the order a person reads
// them. ASK_FIRST in ledger/__init__.py is the authority; the settings
// drift test fails if this list and the gate disagree.
const ASK_FIRST_LINES = [
  'Send email',
  'Delete your data',
  'Uninstall a plugin',
  'Install a plugin',
];

/** One settings row, picking the toggle or the choice row by key. */
function SettingRow(props: {
  settingKey: string;
  doc: SectionProps['doc'];
  toggle: SectionProps['toggle'];
  pendingKey: SectionProps['pendingKey'];
  toggleError: SectionProps['toggleError'];
}) {
  const { settingKey, doc, toggle, pendingKey } = props;
  const value = doc.settings[settingKey];
  const current = (typeof value === 'boolean' || typeof value === 'number') ? value : false;
  const failed = Boolean(props.toggleError);
  if (isChoiceKey(settingKey)) {
    return (
      <ChoiceRow
        settingKey={settingKey}
        value={current as number}
        pending={pendingKey === settingKey}
        failed={failed}
        onToggle={() => toggle(settingKey, current)}
      />
    );
  }
  return (
    <ToggleRow
      settingKey={settingKey}
      value={Boolean(current)}
      pending={pendingKey === settingKey}
      failed={failed}
      onToggle={() => toggle(settingKey, Boolean(current))}
    />
  );
}

/** The Desk card: the everyday switches, then Recommendations and Learning about you. */
function DeskCard(props: SectionProps) {
  const { doc } = props;
  const deskStamp = doc.settings.sample_data ? 'SAMPLE DATA ON' : 'REAL DATA';
  return (
    <SectionCard id="desk" title="Desk" stamp={deskStamp}>
      <div className="settings-block">
        {['excel_enabled', 'calendar_enabled', 'endpoint_enabled', 'daily_cap',
          'sample_data', 'semantic_memory', 'suggest_headers_only', 'plugin_instance_cap']
          .map((key) => <SettingRow key={key} settingKey={key} {...props} />)}
      </div>
      <p className="empty">Sample data fills a fresh desk with labelled example cards
        and sample files (a workbook, a calendar file, header-only mail) so every
        inbox action can be tried safely. Every cell it fills carries a Sample
        data tag, and turning it off removes exactly what it added.</p>
      <h3>Recommendations</h3>
      <div className="settings-block">
        {['recommendations', 'recommend_deadlines', 'recommend_meetings',
          'recommend_horizon_days', 'recommend_model_rank', 'recommend_threshold']
          .map((key) => <SettingRow key={key} settingKey={key} {...props} />)}
      </div>
      <p className="empty">On by default: a deadline in a saved fact becomes a waiting
        card in Decisions, with the fact quoted and the day it was saved. Not now
        keeps one gone for good, and removing or replacing the fact withdraws it.
        With ranking on, the desk asks your AI for a short reason and keeps a card
        at or above the chosen score; a lower score rests until the next
        morning.</p>
      <h3>Learning about you</h3>
      <div className="settings-block">
        {['learn_topics', 'learn_profile', 'memory_auto_approve',
          'memory_capture_assistant', 'memory_capture_research']
          .map((key) => <SettingRow key={key} settingKey={key} {...props} />)}
      </div>
      <p className="empty">These two shape what the desk learns from your questions
        over time (topics and short lines about you), shown in the Memory
        section. Facts themselves have their own switches on the Memory card.</p>
    </SectionCard>
  );
}

/** The Agent card: autonomy, the check cadence, Run now and the last pass's steps. */
function AgentCard({ doc, reload, toggle }: SectionProps) {
  const [runPending, setRunPending] = useState(false);
  const [runNotice, setRunNotice] = useState('');
  const [runError, setRunError] = useState('');
  const loop = doc.agentLoop ?? {};
  const minutes = Number(doc.settings.agent_loop_minutes ?? 60) || 0;
  let cadence: ReactNode;
  if (minutes === 0) {
    cadence = <p className="empty">Automatic checks are off.</p>;
  } else if (loop.lastRunTs) {
    cadence = (
      <p className="empty">Last pass <span className="mono">{clockText(loop.lastRunTs)}</span>
        {loop.nextRunTs ? <> · next <span className="mono">{clockText(loop.nextRunTs)}</span></> : null}.
      </p>
    );
  } else {
    cadence = (
      <p className="empty">The agent hasn&apos;t run yet. The first pass runs a few
        seconds after the app opens, or now.</p>
    );
  }
  const steps = loop.lastSteps ?? [];

/** Start one agent pass now; the card refreshes itself once the pass has begun. */
  async function runNow() {
    setRunPending(true);
    setRunNotice('');
    setRunError('');
    try {
      const result = await postJson('/api/agent-loop/run', {});
      if (!result.ok) {
        setRunError((result.data as { error?: string }).error || 'The pass did not start. Try again.');
        return;
      }
      setRunNotice('One pass started; its steps appear under Agent shortly.');
      // The pass runs off the request thread; the next read picks up its
      // steps, so the card refreshes itself once the pass has begun.
      window.setTimeout(reload, 3000);
    } catch {
      setRunError('The desk could not be reached just now. The pass did not start; try again.');
    } finally {
      setRunPending(false);
    }
  }

  return (
    <SectionCard id="agent" title="Agent" stamp={doc.settings.autonomy ? 'AUTONOMY ON' : 'AUTONOMY OFF'}>
      <div className="settings-block">
        <ToggleRow
          settingKey="autonomy"
          value={Boolean(doc.settings.autonomy)}
          pending={false}
          onToggle={() => toggle('autonomy', Boolean(doc.settings.autonomy))}
        />
        <ChoiceRow
          settingKey="agent_loop_minutes"
          value={minutes}
          onToggle={() => toggle('agent_loop_minutes', minutes)}
        />
      </div>
      {cadence}
      <Notice kind="status" text={runNotice} />
      <Notice kind="alert" text={runError} />
      <div className="cardrow">
        <Button tone="secondary" pending={runPending} failed={Boolean(runError)} pendingLabel="Starting one pass..." onClick={() => void runNow()}>
          Run now
        </Button>
      </div>
      {steps.length
        ? <DataTable
          columns={['Step', 'Ok', 'ms', 'Note']}
          rows={steps.map((step) => [
            <span className="mono">{step.name}</span>,
            step.ok ? 'ok' : <b>failed</b>,
            <span className="mono">{String(step.ms ?? 0)}</span>,
            String(step.note ?? ''),
          ])}
        />
        : null}
      <p className="empty">On by default: the desk acts on its own, and every change it
        makes by itself is recorded on <a href="/settings/activity">Activity</a> with
        an Undo button.</p>
      <p className="empty">It still asks first before:</p>
      <ul className="ask-first">
        {ASK_FIRST_LINES.map((line) => <li key={line}>{line}</li>)}
      </ul>
    </SectionCard>
  );
}

/** The desk check card: the last run line and each finding's one action. */
function DeskCheckCard({ doc, reload }: SectionProps) {
  const [pendingId, setPendingId] = useState('');
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const deskCheck = doc.deskCheck ?? { findings: [] };
  const findings = deskCheck.findings ?? [];
  const ranTs = deskCheck.ranTs;
  const stamp = ranTs ? (findings.length ? `${findings.length} TO CHECK` : 'ALL CLEAR') : 'NOT RUN';

/** Run one finding's automatic fix and say what happened in place. */
  async function fix(finding: DeskCheckFinding) {
    if (!finding.id) return;
    setPendingId(finding.id);
    setNotice('');
    setError('');
    try {
      const result = await postJson('/api/desk-check/fix', { id: finding.id });
      const data = (result.data ?? {}) as { fixed?: boolean; cause?: string; error?: string };
      if (data.fixed) {
        setNotice('The finding was fixed.');
        reload();
      } else {
        setError(`That finding was not fixed: ${data.cause || data.error || 'nothing changed'}.`);
      }
    } catch {
      setError('The desk could not be reached just now. Nothing was changed; try again.');
    } finally {
      setPendingId('');
    }
  }

  return (
    <SectionCard id="desk-check" title="Desk check" stamp={stamp}>
      <p className="empty">{ranTs
        ? <>Last run <span className="mono">{clockText(ranTs)}</span></>
        : 'Not run yet.'}</p>
      <Notice kind="status" text={notice} />
      <Notice kind="alert" text={error} />
      {findings.length
        ? <ul className="findings">
          {findings.map((finding, index) => (
            <li className="settings-finding" key={finding.id ?? index}>
              <p className="finding-title"><b>{finding.title}</b></p>
              <p className="empty">{finding.cause}</p>
              {finding.fix === 'auto'
                ? <Button
                  tone="secondary"
                  pending={pendingId === finding.id}
                  failed={Boolean(error)}
                  pendingLabel={`Fixing: ${finding.fixLabel || 'Fix it'}`}
                  onClick={() => void fix(finding)}
                >
                  {finding.fixLabel || 'Fix it'}
                </Button>
                : null}
              {finding.fix === 'link' && finding.href
                ? <a className="btn btn-secondary" href={finding.href}>{finding.fixLabel || 'Open'}</a>
                : null}
              {finding.fix === 'ask'
                ? <a className="btn btn-secondary" href="/inbox">Review card</a>
                : null}
            </li>
          ))}
        </ul>
        : <p className="empty">Everything the desk checks is fine.</p>}
    </SectionCard>
  );
}

/** The Updates card: the share form, its switches, the status lines and Check now. */
function UpdatesCard({ doc, patch, toggle, pendingKey, toggleError, reload }: SectionProps) {
  const [channel, setChannel] = useState(String(doc.settings.update_channel ?? ''));
  const [savePending, setSavePending] = useState(false);
  const [checkPending, setCheckPending] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const update = doc.update ?? {};
  const available = update.available ?? '';
  const auto = Boolean(doc.settings.auto_update);
  const lastResult = update.lastResult ?? 'none';
  const cause = update.lastCause ?? '';
  const checked = update.lastCheckTs ? clockText(update.lastCheckTs) : 'never';
  let line: string;
  if (!doc.settings.update_channel) line = 'No update share is set.';
  else if (['channel-unreadable', 'health-failed'].includes(lastResult) && cause) line = cause;
  else if (lastResult === 'channel-unreadable') line = "The update share couldn't be read.";
  else if (available && !auto) line = `Version ${available} is on the share. Install updates is off.`;
  else if (available) line = `Version ${available} is on the share.`;
  else line = 'No newer version is on the share.';
  const resultLine = ({
    none: 'Nothing staged.',
    'up-to-date': 'The share has no newer version.',
    staged: `Version ${available} is staged and ready.`,
    'health-failed': 'The last staged version failed its check.',
    applied: 'The last staged version is running.',
    'rolled-back': 'The last version went back to the one before it.',
    'channel-unreadable': "The update share couldn't be read.",
  } as Record<string, string>)[lastResult] ?? 'Nothing staged.';

/** Save the update share folder through the settings route. */
  async function saveChannel(event: FormEvent) {
    event.preventDefault();
    setSavePending(true);
    setError('');
    setNotice('');
    try {
      const result = await postJson('/settings/update/channel', { path: channel });
      if (!result.ok) {
        setError((result.data as { error?: string }).error || 'The share was not saved. Check the path and try again.');
        return;
      }
      patch({ settings: { ...doc.settings, update_channel: channel } });
      setNotice('The update share is saved.');
    } catch {
      setError('The desk could not be reached just now. Your typing is kept; try again.');
    } finally {
      setSavePending(false);
    }
  }

/** Read the update share now and adopt the answer's payload. */
  async function checkNow() {
    setCheckPending(true);
    setError('');
    setNotice('');
    try {
      const result = await postJson('/api/update/check', {});
      if (!result.ok) {
        setError((result.data as { error?: string }).error || 'The share could not be checked. Try again.');
        return;
      }
      patch({ update: result.data as typeof doc.update });
      setNotice('The update share was checked; the card above shows what it found.');
    } catch {
      setError('The desk could not be reached just now. Nothing was checked; try again.');
    } finally {
      setCheckPending(false);
      reload();
    }
  }

  return (
    <SectionCard id="updates" title="Updates" stamp={String(lastResult).toUpperCase()}>
      <p>Updates come from a folder that IT publishes to. The desk reads only
        that folder, checks every file against the manifest, and never installs a
        version that fails its own check. It never restarts by itself.</p>
      <form className="cardform" onSubmit={saveChannel}>
        <label className="field-label" htmlFor="update-channel">Update share</label>
        <input
          id="update-channel"
          type="text"
          name="path"
          value={channel}
          placeholder="//fileserver/NexuusBot/stable"
          autoComplete="off"
          onChange={(event) => setChannel(event.target.value)}
        />
        <Notice kind="alert" text={error} />
        <Button type="submit" tone="secondary" pending={savePending} failed={Boolean(error)} pendingLabel="Saving the update share...">
          Save folder
        </Button>
      </form>
      <Notice kind="status" text={notice} />
      <div className="settings-block">
        <ToggleRow
          settingKey="auto_update"
          value={auto}
          pending={pendingKey === 'auto_update'}
          failed={Boolean(toggleError)}
          onToggle={() => toggle('auto_update', auto)}
        />
        <ToggleRow
          settingKey="auto_update_plugins"
          value={Boolean(doc.settings.auto_update_plugins)}
          pending={pendingKey === 'auto_update_plugins'}
          failed={Boolean(toggleError)}
          onToggle={() => toggle('auto_update_plugins', Boolean(doc.settings.auto_update_plugins))}
        />
      </div>
      <p className="empty">Off until IT approves. When on, the desk installs only
        versions that pass their check, and keeps the previous version. Plugin
        updates are not installed automatically in this release.</p>
      <p>{line}</p>
      <p className="empty">Current version <span className="mono">{String(update.current ?? '')}</span>.
        {' '}Last check <span className="mono">{checked}</span>. {resultLine}</p>
      <div className="cardrow">
        <Button tone="secondary" pending={checkPending} failed={Boolean(error)} pendingLabel="Checking the update share..." onClick={() => void checkNow()}>
          Check now
        </Button>
      </div>
    </SectionCard>
  );
}

/** The presentation and assistant timeout card. */
function TimeoutCard({ doc, patch }: SectionProps) {
  const [assistant, setAssistant] = useState(doc.endpointStatus.assistantTimeout);
  const [presentation, setPresentation] = useState(doc.endpointStatus.presentationTimeout);
  const [pending, setPending] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');

/** Save the card's fields through their existing route; a refusal keeps the typing. */
  async function save(event: FormEvent) {
    event.preventDefault();
    setPending(true);
    setError('');
    setNotice('');
    try {
      const result = await postJson('/settings/endpoint/save', {
        assistantTimeout: assistant,
        presentationTimeout: presentation,
      });
      if (!result.ok) {
        setError((result.data as { error?: string }).error || 'The timeouts were not saved. Both are numbers of seconds from 5 to 300.');
        return;
      }
      patch({
        endpointStatus: {
          ...doc.endpointStatus,
          assistantTimeout: assistant,
          presentationTimeout: presentation,
        },
      });
      setNotice('The AI timeouts are saved.');
    } catch {
      setError('The desk could not be reached just now. Your typing is kept; try again.');
    } finally {
      setPending(false);
    }
  }

  return (
    <SectionCard id="endpoint" title="Presentation timeout">
      <form className="cardform" onSubmit={save}>
        <label className="field-label" htmlFor="assistant-timeout">Assistant and Research timeout (seconds)</label>
        <input
          id="assistant-timeout"
          type="text"
          name="assistantTimeout"
          value={assistant}
          placeholder="60"
          autoComplete="off"
          onChange={(event) => setAssistant(event.target.value)}
        />
        <label className="field-label" htmlFor="presentation-timeout">Presentation timeout (seconds)</label>
        <input
          id="presentation-timeout"
          type="text"
          name="presentationTimeout"
          value={presentation}
          placeholder="120"
          autoComplete="off"
          onChange={(event) => setPresentation(event.target.value)}
        />
        <Notice kind="alert" text={error} />
        <Button type="submit" tone="secondary" pending={pending} failed={Boolean(error)} pendingLabel="Saving the timeouts...">
          Save timeouts
        </Button>
      </form>
      <Notice kind="status" text={notice} />
      <p className="empty">Assistant and Research calls default to 60 seconds;
        presentation calls keep their own 5 to 300 second setting.</p>
    </SectionCard>
  );
}

/** The plugin registry card: the resolution state and the checkout-folder form. */
function RegistryCard({ doc, patch }: SectionProps) {
  const [path, setPath] = useState(doc.registryStatus.saved_path ?? '');
  const [pending, setPending] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const status = doc.registryStatus ?? { saved_path: '' };
  const originNote = ({
    setting: 'from this setting',
    environment: 'from the environment variable',
    checkout: "from this app's own checkout",
    pinned: 'set for this run',
    none: 'not configured',
  } as Record<string, string>)[String(status.origin ?? 'none')] ?? '';

/** Save the card's fields through their existing route; a refusal keeps the typing. */
  async function save(event: FormEvent) {
    event.preventDefault();
    setPending(true);
    setError('');
    setNotice('');
    try {
      const result = await postJson('/settings/registry/path', { path });
      if (!result.ok) {
        setError((result.data as { error?: string }).error || 'The path was not saved. The folder needs an index.json.');
        return;
      }
      patch({
        registryStatus: { ...status, saved_path: path, ok: true, origin: 'setting', path },
        settings: { ...doc.settings, registry_path: path },
      });
      setNotice(path ? 'The registry path is saved.' : 'The registry path is cleared; the automatic resolution applies again.');
    } catch {
      setError('The desk could not be reached just now. Your typing is kept; try again.');
    } finally {
      setPending(false);
    }
  }

  return (
    <SectionCard id="registry" title="Plugin registry" stamp={status.ok ? 'READY' : 'NOT CONFIGURED'}>
      <p>The plugin registry is a local git checkout of the internal registry
        repository. Installs are pinned by content hash and verified with the
        same validator the registry&apos;s CI runs before anything executes. The
        path is read from this setting first, then the AGENTDESK_REGISTRY
        environment variable, then the app&apos;s own checkout.</p>
      {status.ok
        ? <p>Reading <b className="mono">{String(status.path ?? '')}</b> <span className="empty">({originNote})</span>.</p>
        : <div className="alert"><p>{String(status.message ?? '')}</p></div>}
      <form className="cardform" onSubmit={save}>
        <label className="field-label" htmlFor="registry-path">Registry checkout folder</label>
        <input
          id="registry-path"
          type="text"
          name="path"
          value={path}
          placeholder="D:/registry-checkout/registry"
          autoComplete="off"
          onChange={(event) => setPath(event.target.value)}
        />
        <Notice kind="alert" text={error} />
        <Button type="submit" tone="secondary" pending={pending} failed={Boolean(error)} pendingLabel="Saving the registry path...">
          Save path
        </Button>
      </form>
      <Notice kind="status" text={notice} />
      <p className="empty">Saving with the field empty goes back to automatic.
        A folder without an index.json is refused; nothing is saved then.{' '}
        <a href="/marketplace/installed">Open Marketplace</a>.</p>
    </SectionCard>
  );
}

/** The where-the-app-opens card: the guard's extra allowed addresses. */
function MachineCard({ doc, patch }: SectionProps) {
  const [hosts, setHosts] = useState(doc.extraHosts);
  const [pending, setPending] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');

/** Save the card's fields through their existing route; a refusal keeps the typing. */
  async function save(event: FormEvent) {
    event.preventDefault();
    setPending(true);
    setError('');
    setNotice('');
    try {
      const result = await postJson('/settings/hosts/save', { hosts });
      if (!result.ok) {
        setError((result.data as { error?: string }).error || 'The addresses were not saved. Each entry is a host name with an optional port.');
        return;
      }
      const saved = result.data as { key: string; value: string };
      patch({ extraHosts: saved.value });
      setNotice(saved.value
        ? 'The extra addresses are saved; the guard admits them from the next request.'
        : 'The extra addresses are cleared; the app answers at its own loopback addresses only.');
    } catch {
      setError('The desk could not be reached just now. Your typing is kept; try again.');
    } finally {
      setPending(false);
    }
  }

  return (
    <SectionCard id="machine" title="Where the app opens" stamp={`LOOPBACK :${doc.serverPort}`}>
      <p>By default the app opens only at
        <b className="mono"> http://127.0.0.1:{doc.serverPort}</b> or
        <b className="mono"> http://localhost:{doc.serverPort}</b>, and refuses any other
        address. If you deliberately serve it through another address (a
        projected screen, a forwarded port), name it here and opening it
        there will work too. Each entry is a host name with an optional
        port, exactly as it appears in the address bar, separated by
        commas or spaces.</p>
      <form className="cardform" onSubmit={save}>
        <label className="field-label" htmlFor="extra-hosts">Also allow these addresses</label>
        <input
          id="extra-hosts"
          type="text"
          name="hosts"
          value={hosts}
          placeholder="deskpc:8765 192.168.1.20:8765"
          autoComplete="off"
          onChange={(event) => setHosts(event.target.value)}
        />
        <Notice kind="alert" text={error} />
        <Button type="submit" tone="secondary" pending={pending} failed={Boolean(error)} pendingLabel="Saving the extra addresses...">
          Save addresses
        </Button>
      </form>
      <Notice kind="status" text={notice} />
      <p className="empty">Saving with the field empty goes back to the
        default. The app itself keeps listening on this machine only, and
        everything else about the guard is unchanged.</p>
    </SectionCard>
  );
}

/** The record card: the action count, the review links and the last five rows. */
function RecordCard({ doc, navigate }: SectionProps) {
  const total = doc.auditTotal ?? doc.auditEntries.length;
  const recent = doc.auditEntries.slice(0, 5).map((entry) => [
    <span className="mono">{whenText(entry.ts)}</span>,
    kindFor(entry.action),
    wordFor(entry.action),
    <span className="mono">{entry.status}</span>,
  ]);
  return (
    <SectionCard id="record" title="Record" stamp={`${total} ACTIONS`}>
      <p>One trail for the whole desk. Every inbox decision, model call, file
        read, plugin change, registry write, settings save and peer request is
        recorded with its time and status, and nothing here can be edited.</p>
      <h3>Review</h3>
      <div className="settings-links">
        <a className="btn btn-secondary" href="/settings/activity" onClick={(event) => {
          event.preventDefault();
          navigate('/settings/activity');
        }}
        >
          Open the activity trail
        </a>
        <a className="btn btn-secondary" href="/capabilities">Computer check (for IT)</a>
        <a className="btn btn-secondary" href="/audit/export.csv">Export as CSV</a>
      </div>
      {doc.auditEntries.length
        ? <DataTable columns={['When', 'Kind', 'Action', 'Status']} rows={recent} />
        : <p className="empty">No actions recorded yet. The first one lands
          here and on the trail.</p>}
    </SectionCard>
  );
}

/** The skills card: the four switches, the curator line and the skill articles. */
function SkillsCard({ doc, patch, toggle, pendingKey, toggleError, reload }: SectionProps) {
  const [pendingId, setPendingId] = useState('');
  const [feedbackFor, setFeedbackFor] = useState<number | null>(null);
  const [feedbackText, setFeedbackText] = useState('');
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const feedbackRef = useRef<HTMLInputElement | null>(null);
  const skills = doc.skills ?? [];
  const activeCount = skills.filter((skill) => skill.active).length;
  const stamp = skills.length
    ? (activeCount === skills.length ? `${activeCount} ACTIVE` : `${activeCount} OF ${skills.length} ACTIVE`)
    : 'NONE YET';
  let curatorLine: ReactNode;
  if (doc.curatorLastRun) {
    const when = doc.curatorLastRun.replace('T', ' ').slice(0, 16);
    curatorLine = <>Curator last ran <b className="mono">{when}</b>.</>;
  } else {
    curatorLine = <>Curator last ran <b className="mono">never</b>; the first pass comes a week after it first sees the desk.</>;
  }

/** Pin or unpin one skill through the existing route and update the row in place. */
  async function pin(skill: SkillRow) {
    setPendingId(`pin-${skill.id}`);
    setError('');
    setNotice('');
    try {
      const result = await postJson(`/skills/${skill.id}/pin`, { pinned: !skill.pinned });
      if (!result.ok) {
        setError((result.data as { error?: string }).error || 'The pin did not change. Try again.');
        return;
      }
      patch({
        skills: skills.map((row) => row.id === skill.id ? { ...row, pinned: !skill.pinned } : row),
      });
      setNotice(skill.pinned ? 'The skill is unpinned; the curator and refine can reach it again.' : 'The skill is pinned; the curator and refine leave it alone.');
    } catch {
      setError('The desk could not be reached just now. The skill is unchanged; try again.');
    } finally {
      setPendingId('');
    }
  }

/** Deactivate one skill; its history keeps every version. */
  async function undo(skill: SkillRow) {
    setPendingId(`undo-${skill.id}`);
    setError('');
    setNotice('');
    try {
      const result = await postJson(`/skills/${skill.id}/undo`, {});
      if (!result.ok) {
        setError((result.data as { error?: string }).error || 'The skill is still active. Try again.');
        return;
      }
      setNotice('The skill is deactivated. Its history keeps every version, and the ask can bring it back.');
      reload();
    } catch {
      setError('The desk could not be reached just now. The skill is unchanged; try again.');
    } finally {
      setPendingId('');
    }
  }

/** Queue one improvement note for a desk-made skill. */
  async function queueFeedback(skill: SkillRow) {
    setPendingId(`feedback-${skill.id}`);
    setError('');
    setNotice('');
    try {
      const result = await postJson(`/skills/${skill.id}/feedback`, { text: feedbackText });
      if (!result.ok) {
        setError((result.data as { error?: string }).error || 'The feedback was not queued. Your words are kept; try again.');
        return;
      }
      setNotice('The feedback is queued; the rewrite lands as a new version with an Undo.');
      setFeedbackFor(null);
      setFeedbackText('');
      reload();
    } catch {
      setError('The desk could not be reached just now. Your words are kept; try again.');
    } finally {
      setPendingId('');
    }
  }

  return (
    <SectionCard id="skills" title="Skills" stamp={stamp}>
      <p>A skill is a saved ask: one click re-runs it. Skills the desk made
        itself can be improved from feedback and are curated weekly; pinning one
        keeps it out of both. Skills you made are never touched by either.</p>
      <div className="settings-block">
        {['skills_auto_create', 'skills_auto_refine', 'skills_curator', 'plugins_auto_create']
          .map((key) => (
            <ToggleRow
              key={key}
              settingKey={key}
              value={doc.settings[key] !== false && doc.settings[key] !== 0}
              pending={pendingKey === key}
              failed={Boolean(toggleError)}
              onToggle={() => toggle(key, doc.settings[key] !== false && doc.settings[key] !== 0)}
            />
          ))}
      </div>
      <p className="empty">{curatorLine}</p>
      <Notice kind="status" text={notice} />
      <Notice kind="alert" text={error} />
      {skills.length
        ? skills.map((skill) => {
          const versions = (skill.history ?? [])
            .map((version) => `v${version.version} ${version.active ? 'on' : 'off'}`)
            .join(' ');
          const madeBy = skill.created_by === 'agent' ? 'Made by the desk' : 'Made by you';
          const stateWord = ({ active: 'Active', stale: 'Stale', archived: 'Archived' } as Record<string, string>)[String(skill.state ?? 'active')] ?? 'Active';
          return (
            <article className="settings-skill" key={skill.id}>
              <div className="w-head">
                <h2 className="skill-name">{skill.name}</h2>
                {versions ? <span className="stamp">{versions}</span> : null}
              </div>
              <p><b>{madeBy}</b> · {stateWord}{skill.use_count ? ` · used ${skill.use_count} times` : ''}</p>
              <details>
                <summary className="empty">SKILL.md</summary>
                <pre>{`${skill.name}\n${skill.description}\n\n${skill.prompt}`.slice(0, 400)}</pre>
              </details>
              {skill.created_by === 'agent' && !skill.pinned
                ? (
                  <form className="cardform" onSubmit={(event) => {
                    event.preventDefault();
                    void queueFeedback(skill);
                  }}
                  >
                    {feedbackFor === skill.id
                      ? (
                        <>
                          <label className="field-label" htmlFor={`skill-${skill.id}-improve`}>Improve this skill</label>
                          <input
                            id={`skill-${skill.id}-improve`}
                            type="text"
                            name="text"
                            maxLength={1000}
                            placeholder="be shorter, lead with the number"
                            autoComplete="off"
                            ref={feedbackRef}
                            value={feedbackText}
                            onChange={(event) => setFeedbackText(event.target.value)}
                          />
                          <p className="empty">Queued feedback is sent to the company
                            endpoint with this skill&apos;s prompt on the next pass, and
                            the rewrite lands as a new version with an Undo.</p>
                        </>
                      )
                      : null}
                    <div className="cardrow">
                      {feedbackFor === skill.id
                        ? <Button type="submit" tone="secondary" pending={pendingId === `feedback-${skill.id}`} failed={Boolean(error)} pendingLabel="Queuing the feedback...">
                          Queue feedback
                        </Button>
                        : <Button tone="secondary" onClick={() => setFeedbackFor(skill.id)}>Improve this skill</Button>}
                    </div>
                  </form>
                )
                : null}
              <div className="cardrow">
                <Button
                  tone="secondary"
                  pending={pendingId === `pin-${skill.id}`}
                  failed={Boolean(error)}
                  pendingLabel={skill.pinned ? 'Unpinning...' : 'Pinning...'}
                  onClick={() => void pin(skill)}
                >
                  {skill.pinned ? 'Unpin' : 'Pin'}
                </Button>
                {skill.active
                  ? <Button
                    tone="secondary"
                    pending={pendingId === `undo-${skill.id}`}
                    failed={Boolean(error)}
                    pendingLabel="Deactivating..."
                    onClick={() => void undo(skill)}
                  >
                    Undo (deactivate)
                  </Button>
                  : null}
              </div>
            </article>
          );
        })
        : <p className="empty">No skills yet. Accept a proposal in the inbox and it appears here with its history.</p>}
    </SectionCard>
  );
}

/** The activity log card: what you typed into research and the assistant. */
function QuestionsCard({ doc, navigate }: SectionProps) {
  const asks = doc.asks.slice(-30).reverse();
  return (
    <SectionCard id="questions" title="Activity log" stamp="LOCAL ONLY">
      <p>Only what you typed into research and the assistant. No keystrokes, no
        screen, and this list is yours. The full trail is on{' '}
        <a href="/settings/activity" onClick={(event) => {
          event.preventDefault();
          navigate('/settings/activity');
        }}
        >
          Activity
        </a>.</p>
      <DataTable
        columns={['When', 'Kind', 'What you asked']}
        rows={asks.map((ask) => [
          <span className="mono">{whenText(ask.ts)}</span>,
          ask.kind,
          String(ask.text ?? '').slice(0, 200),
        ])}
        empty="Nothing asked yet. Research and assistant questions land here, for you to see."
      />
    </SectionCard>
  );
}

/** The Advanced section: desk, agent, checks, updates, registry, record, skills, log. */
export default function Advanced(props: SectionProps) {
  return (
    <div className="settings-section" data-settings-section="advanced" id="advanced">
      <p className="settings-section-title">Advanced</p>
      <p className="empty" id="settings-advanced">The defaults are right for most people. Change these only if you know why.</p>
      <DeskCard {...props} />
      <AgentCard {...props} />
      <DeskCheckCard {...props} />
      <UpdatesCard {...props} />
      <TimeoutCard {...props} />
      <RegistryCard {...props} />
      <MachineCard {...props} />
      <RecordCard {...props} />
      <SkillsCard {...props} />
      <QuestionsCard {...props} />
    </div>
  );
}
