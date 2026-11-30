// Your AI (036-1): the ai summary, the connections card (the one key
// form, its table, its checks) and the per-place bindings. Every action
// answers in place through the existing POST endpoints; the key field
// never echoes a secret, and a refusal keeps the typed values.
import { useEffect, useState, type ChangeEvent, type FormEvent, type ReactNode } from 'react';
import { postJson } from '../../api';
import Button from '../../components/Button';
import DataTable from '../../components/DataTable';
import Notice from '../../components/Notice';
import SectionCard from '../../components/SectionCard';
import type { ConnectionRow, PresetRow, SettingsDocument } from '../types';
import { clockText } from '../vocabulary';

export interface SectionProps {
  doc: SettingsDocument;
  /** Merge one document slice the action just changed. */
  patch: (partial: Partial<SettingsDocument>) => void;
  /** Run one toggle post for a settings key. */
  toggle: (key: string, current: boolean | number) => void;
  /** The settings key whose toggle post is in flight. */
  pendingKey: string | null;
  /** The surface-level sentence when a toggle post failed. */
  toggleError: string;
  /** Re-read the one document after an action that moved several blocks. */
  reload: () => void;
  /** In-surface navigation (history, no reload). */
  navigate: (to: string, replace?: boolean) => void;
}

/** The preset row for one provider id, if the presets list carries it. */
function presetFor(presets: PresetRow[], id: string): PresetRow | undefined {
  return presets.find((preset) => preset.id === id);
}

/** The provider presets grouped as the server select groups them. */
function providerGroups(presets: PresetRow[]): Array<[string, PresetRow[]]> {
  const groups: Record<string, PresetRow[]> = {
    'Hosted providers': [],
    'Local servers, no key needed': [],
    Custom: [],
  };
  for (const preset of presets) {
    if (preset.local) groups['Local servers, no key needed'].push(preset);
    else if (preset.id === 'custom') groups.Custom.push(preset);
    else groups['Hosted providers'].push(preset);
  }
  return Object.entries(groups);
}

/** The headers textarea's lines as a Name: Value record. */
function parseHeaders(text: string): Record<string, string> {
  const headers: Record<string, string> = {};
  for (const line of text.split('\n')) {
    const trimmed = line.trim();
    if (!trimmed) continue;
    const name = trimmed.slice(0, trimmed.indexOf(':')).trim();
    const value = trimmed.slice(trimmed.indexOf(':') + 1).trim();
    if (name && value) headers[name] = value;
  }
  return headers;
}

/** The connection form's Model field: the model every call on this
 * connection sends. A select over the cached models when there are
 * any (the saved model kept even when the listing dropped it), a text
 * field otherwise. */
function ModelField({ value, models, onChange, idPrefix }: {
  value: string;
  models: string[];
  onChange: (value: string) => void;
  idPrefix: string;
}) {
  if (!models.length) {
    return (
      <>
        <label className="field-label" htmlFor={`${idPrefix}-model`}>Model</label>
        <input
          id={`${idPrefix}-model`}
          type="text"
          name="model"
          value={value}
          placeholder="default"
          autoComplete="off"
          onChange={(event) => onChange(event.target.value)}
        />
      </>
    );
  }
  const unlisted = value && !models.includes(value) ? [value] : [];
  const options = ['', ...unlisted, ...models];
  return (
    <>
      <label className="field-label" htmlFor={`${idPrefix}-model`}>Model</label>
      <select
        id={`${idPrefix}-model`}
        name="model"
        value={value}
        onChange={(event) => onChange(event.target.value)}
      >
        {options.map((model) => (
          <option key={model || 'default'} value={model}>{model || 'default'}</option>
        ))}
      </select>
    </>
  );
}

/** One connection status cell's content: the badge word, the honest
 * cause, the checked-at clock and the cached-model count, from the row
 * alone. (DataTable owns the td.) */
function StatusCell({ row }: { row: ConnectionRow }) {
  const callLast = String(row.lastCall?.last ?? 'never');
  let status: string;
  let statusLabel: string;
  let cause = '';
  if (callLast === 'error') {
    status = 'error';
    statusLabel = 'Call failed';
    cause = String(row.lastCall?.lastCause || 'The last model call did not succeed.');
  } else if (callLast === 'ok') {
    status = 'ok';
    statusLabel = 'Working';
  } else {
    status = ['ok', 'error'].includes(row.status) ? row.status : 'unknown';
    statusLabel = { ok: 'Test passed', error: 'Test failed', unknown: 'Not tested' }[status] ?? 'Not tested';
    cause = String(row.lastError || '');
  }
  return (
    <span className="conn-state">
      <span className={`conn-status conn-${status}`}>{statusLabel}</span>
      {callLast === 'error'
        ? <><br /><span className="empty">Last call: error. {cause}</span></>
        : (cause ? <><br /><span className="empty">{cause}</span></> : null)}
      {row.lastCheckedAt
        ? <><br /><span className="empty mono">checked {clockText(row.lastCheckedAt)}</span></>
        : null}
      {row.modelsFetchedAt
        ? <><br /><span className="empty">{(row.models ?? []).length} model{(row.models ?? []).length === 1 ? '' : 's'} cached</span></>
        : null}
    </span>
  );
}

const JOBS = ['default', 'assistant', 'agents', 'presentations', 'memory', 'insights', 'research-web'] as const;

/** What uses your AI: the serving sentence and, behind a disclosure, one form per place. */
function JobsCard({ doc, patch }: SectionProps) {
  const [pendingJob, setPendingJob] = useState('');
  const [jobError, setJobError] = useState('');
  const [drafts, setDrafts] = useState<Record<string, { connectionId: string; model: string }>>({});
  const [disclosureOpen, setDisclosureOpen] = useState(false);
  const connections = doc.connections ?? [];
  const byJob = new Map((doc.bindings ?? []).map((binding) => [binding.job, binding]));
  const byId = new Map(connections.map((connection) => [connection.id, connection]));
  const cached: string[] = [];
  for (const connection of connections) {
    for (const model of connection.models ?? []) {
      if (model && !cached.includes(model)) cached.push(model);
    }
  }

/** One job's draft choice: the binding's own values until this session edits them. */
  function draft(job: string) {
    return drafts[job] ?? {
      connectionId: byJob.get(job)?.connectionId ?? '',
      model: byJob.get(job)?.model ?? '',
    };
  }

/** Point one place at one connection and model through the bindings route. */
  async function saveJob(job: string) {
    setPendingJob(job);
    setJobError('');
    const current = draft(job);
    try {
      const result = await postJson('/api/bindings', {
        job,
        connectionId: current.connectionId,
        model: current.model,
      });
      if (!result.ok) {
        const message = (result.data as { error?: string }).error || 'The place could not be saved. Try again.';
        setJobError(message);
        return;
      }
      const saved = result.data as { job: string; connectionId: string; model: string };
      const bindings = (doc.bindings ?? []).filter((binding) => binding.job !== job);
      bindings.push({ ...saved, updatedAt: Date.now() / 1000 });
      patch({ bindings });
    } catch {
      setJobError('The desk could not be reached just now. The place is unchanged; try again.');
    } finally {
      setPendingJob('');
    }
  }

  const serves = doc.ai.connected
    ? <>
      <b>{doc.ai.label}</b> answers everything
      {doc.ai.model ? <> with <span className="mono">{doc.ai.model}</span></> : null}
      . Change one of these only if you want to, for example web research on a different key.
    </>
    : 'No AI key is saved yet. Add one above first.';

  return (
    <SectionCard id="jobs" title="What uses your AI">
      <p>{serves}</p>
      <details
        className="settings-disclosure"
        open={disclosureOpen}
        onToggle={(event) => setDisclosureOpen((event.target as HTMLDetailsElement).open)}
      >
        <summary>Use a different model for one of these</summary>
        <p className="empty">Each model field is picked from the cached lists or typed.
          A blank model uses the model saved with that AI. Leave &quot;Same as everything
          else&quot; to use the AI that serves the rest.</p>
        <Notice kind="alert" text={jobError} />
        {JOBS.map((job) => {
          const current = draft(job);
          const chosen = current.connectionId ? byId.get(current.connectionId) : undefined;
          const binding = byJob.get(job);
          let readback: ReactNode;
          if (chosen) {
            const shown = current.model || chosen.model || '';
            readback = (
              <span className="empty">Answers through <b>{chosen.label}</b>
                {shown ? <>, model <span className="mono">{shown}</span></> : null}
                .</span>
            );
          } else if (binding) {
            readback = <span className="empty">The AI it used was removed, so it answers like everything else.</span>;
          } else {
            readback = <span className="empty">Answers like everything else.</span>;
          }
          const groups = providerGroups(doc.presets);
          return (
            <div className="settings-block" key={job}>
              <form
                className="cardform"
                onSubmit={(event) => {
                  event.preventDefault();
                  void saveJob(job);
                }}
              >
                <input type="hidden" name="job" value={job} />
                <label className="field-label" htmlFor={`job-${job}-connection`}>
                  <b>{doc.jobLabels[job] ?? job}</b>
                </label>
                <select
                  id={`job-${job}-connection`}
                  name="connectionId"
                  value={current.connectionId}
                  onChange={(event: ChangeEvent<HTMLSelectElement>) => setDrafts((all) => ({
                    ...all,
                    [job]: { ...current, connectionId: event.target.value },
                  }))}
                >
                  <option value="">Same as everything else</option>
                  {groups.map(([group, rows]) => {
                    const saved = rows
                      .flatMap((preset) => connections.filter((row) => row.provider === preset.id))
                      .filter((row) => byId.has(row.id));
                    return saved.length
                      ? (
                        <optgroup label={group} key={group}>
                          {saved.map((row) => (
                            <option key={row.id} value={row.id}>{row.label}</option>
                          ))}
                        </optgroup>
                      )
                      : null;
                  })}
                </select>
                <label className="field-label" htmlFor={`job-${job}-model`}>Model</label>
                <input
                  id={`job-${job}-model`}
                  type="text"
                  name="model"
                  list={`job-${job}-models`}
                  value={current.model}
                  autoComplete="off"
                  onChange={(event) => setDrafts((all) => ({
                    ...all,
                    [job]: { ...current, model: event.target.value },
                  }))}
                />
                <datalist id={`job-${job}-models`}>
                  {cached.map((model) => <option key={model} value={model} />)}
                </datalist>
                <Button tone="secondary" pending={pendingJob === job} failed={Boolean(jobError)} pendingLabel="Saving..." onClick={() => void saveJob(job)}>
                  Save
                </Button>
              </form>
              {readback}
            </div>
          );
        })}
      </details>
    </SectionCard>
  );
}

/** The connections card: the table, then the add/edit form, the health
 * checks and the console links. */
function ConnectionsCard(props: SectionProps) {
  const { doc, patch, navigate } = props;
  const editing = doc.editingConnection;
  const [provider, setProvider] = useState('');
  const [apiKey, setApiKey] = useState('');
  const [showKey, setShowKey] = useState(false);
  const [model, setModel] = useState('');
  const [baseUrl, setBaseUrl] = useState('');
  const [label, setLabel] = useState('');
  const [headers, setHeaders] = useState('');
  const [isDefault, setIsDefault] = useState(false);
  const [keyClear, setKeyClear] = useState(false);
  const [moreOpen, setMoreOpen] = useState(false);
  const [pending, setPending] = useState(false);
  const [formError, setFormError] = useState('');
  const [notice, setNotice] = useState('');
  const [testingId, setTestingId] = useState('');
  const [deeperModel, setDeeperModel] = useState('');
  const [deeperPending, setDeeperPending] = useState(false);
  const [rowError, setRowError] = useState('');
  const [confirmDelete, setConfirmDelete] = useState<{ id: string; sentence: string } | null>(null);

  // A ?connection=<id> deep link (or an Edit link) names the row the
  // form edits; the form follows the document's editing connection.
  useEffect(() => {
    setProvider(editing?.provider ?? doc.presets[0]?.id ?? 'custom');
    setApiKey('');
    setShowKey(false);
    setModel(editing?.model ?? '');
    setBaseUrl(editing?.baseUrl ?? '');
    setLabel(editing?.label ?? '');
    setHeaders(Object.entries(editing?.headers ?? {})
      .map(([name, value]) => `${name}: ${value}`).join('\n'));
    setIsDefault(Boolean(editing?.isDefault));
    setKeyClear(false);
    setMoreOpen(false);
    setFormError('');
  }, [editing?.id, doc.presets]);

  const chosen = presetFor(doc.presets, provider || doc.presets[0]?.id || 'custom');
  const needsAddress = !chosen?.baseUrl;
  const editModels = editing?.models ?? [];

/** Create or edit one connection; the key goes to the keychain, never to the page. */
  async function saveConnection(event: FormEvent) {
    event.preventDefault();
    setPending(true);
    setFormError('');
    setNotice('');
    const body: Record<string, unknown> = {
      provider,
      apiKey,
      model,
    };
    if (!editing || baseUrl) body.baseUrl = baseUrl;
    if (label || editing) body.label = label;
    if (headers.trim()) body.headers = parseHeaders(headers);
    body.isDefault = isDefault ? '1' : '';
    if (editing && keyClear) body.keyClear = '1';
    const action = editing ? `/api/connections/${editing.id}/update` : '/api/connections';
    try {
      const result = await postJson(action, body);
      if (!result.ok) {
        const message = (result.data as { error?: string }).error
          || 'The connection was not saved. Check the fields and try again.';
        setFormError(message);
        return;
      }
      const saved = result.data as ConnectionRow;
      const rows = (doc.connections ?? []).filter((row) => row.id !== saved.id);
      rows.unshift(saved);
      patch({
        connections: rows,
        editingConnection: null,
        ai: saved.isDefault
          ? { ...doc.ai, connected: true, label: saved.label, model: saved.model }
          : doc.ai,
      });
      setNotice('Saved. The connection is live.');
      setApiKey('');
      if (editing) navigate('/settings', true);
    } catch {
      setFormError('The desk could not be reached just now. Your typing is kept; try again.');
    } finally {
      setPending(false);
    }
  }

/** Test one connection with the free model-list request and refresh its badge. */
  async function testRow(id: string) {
    setTestingId(id);
    setRowError('');
    try {
      const result = await postJson(`/api/connections/${id}/test`, {});
      if (!result.ok) {
        setRowError((result.data as { error?: string }).error || 'The check could not run. Try again.');
        return;
      }
      const fresh = result.data as ConnectionRow;
      patch({
        connections: (doc.connections ?? []).map((row) => row.id === fresh.id ? fresh : row),
      });
    } catch {
      setRowError('The desk could not be reached just now. The badge is unchanged; try again.');
    } finally {
      setTestingId('');
    }
  }

/** Complete exactly one token with the hand-typed model to verify the key. */
  async function deeperCheck(event: FormEvent) {
    event.preventDefault();
    if (!editing) return;
    setDeeperPending(true);
    setRowError('');
    try {
      const result = await postJson(`/api/connections/${editing.id}/check`, { model: deeperModel });
      if (!result.ok) {
        setRowError((result.data as { error?: string }).error || 'The deeper check could not run. Type a model name and try again.');
        return;
      }
      const fresh = result.data as ConnectionRow;
      patch({
        connections: (doc.connections ?? []).map((row) => row.id === fresh.id ? fresh : row),
      });
    } catch {
      setRowError('The desk could not be reached just now. Try again.');
    } finally {
      setDeeperPending(false);
    }
  }

/** Delete one connection; a first post about a serving one asks in place. */
  async function deleteRow(id: string, confirmed: boolean) {
    setTestingId(id);
    setRowError('');
    try {
      const result = await postJson(`/api/connections/${id}/delete`, confirmed ? { confirm: 1 } : {});
      if (result.status === 409) {
        const data = result.data as { error?: string };
        setConfirmDelete({ id, sentence: data.error || 'That AI is in use.' });
        return;
      }
      if (!result.ok) {
        setRowError((result.data as { error?: string }).error || 'The connection could not be deleted. It is still here.');
        return;
      }
      setConfirmDelete(null);
      patch({
        connections: (doc.connections ?? []).filter((row) => row.id !== id),
        editingConnection: editing?.id === id ? null : doc.editingConnection,
      });
      setNotice('The connection was deleted.');
    } catch {
      setRowError('The desk could not be reached just now. The connection is still here; try again.');
    } finally {
      setTestingId('');
    }
  }

  const rows = (doc.connections ?? []).map((row) => {
    const preset = presetFor(doc.presets, row.provider);
    return [
      <><b>{row.label}</b>{row.isDefault ? <span aria-label="default connection"> ★</span> : null}
        <br /><span className="empty">Model: {row.model || '(default)'}</span></>,
      preset?.name ?? row.provider,
      row.maskedKey ? <span className="mono">{row.maskedKey}</span> : <span className="empty">no key</span>,
      <span className="mono conn-url">{row.baseUrl}</span>,
      <StatusCell row={row} />,
      <>
        <Button
          tone="secondary"
          pending={testingId === row.id}
          failed={Boolean(rowError)}
          pendingLabel="Testing..."
          onClick={() => void testRow(row.id)}
        >
          Test
        </Button>{' '}
        <Button tone="secondary" href={`/settings?connection=${row.id}`} onClick={(event) => {
          event.preventDefault();
          navigate(`/settings?connection=${row.id}`);
        }}
        >
          Edit
        </Button>{' '}
        <Button tone="secondary" pending={confirmDelete?.id === row.id && testingId === row.id} failed={Boolean(rowError)} onClick={() => void deleteRow(row.id, false)}>
          Delete
        </Button>
      </>,
    ];
  });

  return (
    <SectionCard
      id="connections"
      title="Your AI"
      stamp={doc.connections === null ? 'UNAVAILABLE' : (doc.connections.length ? `${doc.connections.length} SAVED`
        : (doc.ai.connected ? (doc.ai.label ? `USING ENVIRONMENT KEY (${doc.ai.label})` : 'USING ENVIRONMENT KEY') : 'NONE SAVED'))}
    >
      <p>Pick who you have a key from, paste the key and save. One saved AI
        answers everything; add a second only if you want a different one for
        something.</p>
      <Notice kind="alert" text={doc.connectionsNotice} />
      {!doc.keychainAvailable
        ? <div className="alert"><p>This machine has no keychain, so secrets
          cannot be stored here. Local presets still work without a
          key, and environment variables still resolve.</p></div>
        : null}
      <Notice kind="status" text={notice} />
      {doc.connections && doc.connections.length
        ? <DataTable
          columns={['Connection', 'Preset', 'Key', 'Base URL', 'Status', 'Actions']}
          rows={rows}
        />
        : null}
      {confirmDelete
        ? (
          <div className="alert" role="alert">
            <p>{confirmDelete.sentence}.</p>
            <div className="cardrow">
              <Button tone="danger" pending={testingId === confirmDelete.id} failed={Boolean(rowError)} pendingLabel="Deleting..." onClick={() => void deleteRow(confirmDelete.id, true)}>
                Delete anyway
              </Button>
              <Button tone="secondary" onClick={() => setConfirmDelete(null)}>Keep it</Button>
            </div>
          </div>
        )
        : null}
      <Notice kind="alert" text={rowError} />
      <h3>{editing ? 'Edit this AI' : 'Add an AI'}</h3>
      <Notice kind="alert" text={formError} />
      <form className="cardform" id="connection-form" onSubmit={saveConnection}>
        <label className="field-label" htmlFor="conn-provider">Provider</label>
        <select
          id="conn-provider"
          name="provider"
          value={provider}
          onChange={(event) => {
            const next = event.target.value;
            setProvider(next);
            const preset = presetFor(doc.presets, next);
            // The preset's own default model fills the field on choice,
            // exactly as the server page's script does.
            if (!editing && preset?.defaultModel) setModel(preset.defaultModel);
          }}
        >
          {providerGroups(doc.presets).map(([group, rows]) => (
            <optgroup label={group} key={group}>
              {rows.map((preset) => (
                <option key={preset.id} value={preset.id}>
                  {preset.local ? `${preset.name} (this machine, no key needed)` : preset.name}
                </option>
              ))}
            </optgroup>
          ))}
        </select>
        <label className="field-label" htmlFor="conn-key">API key</label>
        <input
          id="conn-key"
          type={showKey ? 'text' : 'password'}
          name="apiKey"
          placeholder={editing ? (editing.maskedKey || 'not set') : 'Paste the key from your provider'}
          autoComplete="new-password"
          value={apiKey}
          onChange={(event) => setApiKey(event.target.value)}
        />
        <label className="field-label field-inline" htmlFor="conn-key-show">
          <input
            id="conn-key-show"
            type="checkbox"
            checked={showKey}
            onChange={(event) => setShowKey(event.target.checked)}
          />
          {' '}Show the key while typing
        </label>
        <ModelField idPrefix="conn" value={model} models={editModels} onChange={setModel} />
        <p className="empty">Saved with this AI. A place that names its own model uses
          that instead.</p>
        {editing || needsAddress
          ? (
            <>
              <label className="field-label" htmlFor="conn-base">Address (base URL)</label>
              <input
                id="conn-base"
                type="text"
                name="baseUrl"
                value={baseUrl}
                placeholder="https://your-gateway/v1"
                autoComplete="off"
                onChange={(event) => setBaseUrl(event.target.value)}
              />
            </>
          )
          : null}
        {editing
          ? (
            <>
              <label className="field-label" htmlFor="conn-label">Name (optional: the
                provider&apos;s own name when left empty)</label>
              <input
                id="conn-label"
                type="text"
                name="label"
                value={label}
                placeholder={chosen?.name ?? 'My AI'}
                autoComplete="off"
                onChange={(event) => setLabel(event.target.value)}
              />
              <label className="field-label" htmlFor="conn-headers">Extra headers (corporate
                gateways, one Name: Value per line)</label>
              <textarea
                id="conn-headers"
                name="headers"
                rows={2}
                placeholder="X-Gateway: corp"
                value={headers}
                onChange={(event) => setHeaders(event.target.value)}
              />
              <label className="field-label field-inline">
                <input
                  type="checkbox"
                  name="isDefault"
                  checked={isDefault}
                  onChange={(event) => setIsDefault(event.target.checked)}
                />
                {' '}Use this AI for everything by default
              </label>
              <label className="field-label field-inline">
                <input
                  type="checkbox"
                  name="keyClear"
                  checked={keyClear}
                  onChange={(event) => setKeyClear(event.target.checked)}
                />
                {' '}Remove the stored key
              </label>
              <p className="empty">Saving with the key field empty keeps the stored
                key; Remove the stored key is the only action that deletes it.</p>
              <div className="cardrow">
                <Button type="submit" tone="primary" pending={pending} failed={Boolean(formError)} pendingLabel="Saving your AI. The key goes to this computer's keychain, then the address is checked.">
                  Save
                </Button>
                <Button tone="secondary" onClick={() => navigate('/settings', true)}>Cancel</Button>
              </div>
            </>
          )
          : (
            <details className="settings-disclosure" id="conn-more" open={moreOpen}
              onToggle={(event) => setMoreOpen((event.target as HTMLDetailsElement).open)}>
              <summary>More options</summary>
              <label className="field-label" htmlFor="conn-label">Name (optional: the
                provider&apos;s own name when left empty)</label>
              <input
                id="conn-label"
                type="text"
                name="label"
                value={label}
                placeholder={chosen?.name ?? 'My AI'}
                autoComplete="off"
                onChange={(event) => setLabel(event.target.value)}
              />
              <label className="field-label" htmlFor="conn-headers">Extra headers (corporate
                gateways, one Name: Value per line)</label>
              <textarea
                id="conn-headers"
                name="headers"
                rows={2}
                placeholder="X-Gateway: corp"
                value={headers}
                onChange={(event) => setHeaders(event.target.value)}
              />
              <label className="field-label field-inline">
                <input
                  type="checkbox"
                  name="isDefault"
                  checked={isDefault}
                  onChange={(event) => setIsDefault(event.target.checked)}
                />
                {' '}Use this AI for everything by default
              </label>
            </details>
          )}
        {!editing
          ? (
            <div className="cardrow">
              <Button type="submit" tone="primary" pending={pending} failed={Boolean(formError)} pendingLabel="Saving your AI. The key goes to this computer's keychain, then the address is checked.">
                Save
              </Button>
            </div>
          )
          : null}
      </form>
      {doc.keychainAvailable
        ? <p className="empty">The key is kept in this computer&apos;s keychain. The desk keeps
          a masked hint (first three and last four characters) and never writes the
          key to a file. Local servers (Ollama, LM Studio, vLLM) need no key.</p>
        : null}
      {editing
        ? (
          <>
            <h3>Check the key</h3>
            <form className="cardform" onSubmit={(event) => {
              event.preventDefault();
              void testRow(editing.id);
            }}
            >
              <p className="empty">Test makes one free model-list request with the saved
                key; it never completes a chat. The badge in the list above shows the
                outcome with its cause.</p>
              <Button type="submit" tone="secondary" pending={testingId === editing.id} failed={Boolean(rowError)} pendingLabel="Checking the key with one free model-list request...">
                Test connection
              </Button>
            </form>
            <form className="cardform" onSubmit={deeperCheck}>
              <label className="field-label" htmlFor="conn-check-model">Model, typed by hand (the
                deeper check completes exactly one token with it)</label>
              <input
                id="conn-check-model"
                type="text"
                name="model"
                placeholder="for example gpt-4o-mini"
                autoComplete="off"
                value={deeperModel}
                onChange={(event) => setDeeperModel(event.target.value)}
              />
              <p className="empty">For endpoints with no model listing, this one-token
                completion is the only way to verify the key.</p>
              <Button type="submit" tone="secondary" pending={deeperPending} failed={Boolean(rowError)} pendingLabel="Running the deeper check: one token with the model you typed...">
                Deeper check (one-token completion)
              </Button>
            </form>
          </>
        )
        : null}
      {doc.presets.some((preset) => preset.consoleUrl)
        ? (
          <details className="console-links">
            <summary>Where to get a key</summary>
            <div className="settings-links">
              {doc.presets.filter((preset) => preset.consoleUrl).map((preset) => (
                <a className="btn btn-secondary" href={preset.consoleUrl} key={preset.id}>{preset.name}</a>
              ))}
            </div>
          </details>
        )
        : null}
    </SectionCard>
  );
}

/** The Your AI section: the ai summary, the connections card and the bindings. */
export default function YourAI(props: SectionProps) {
  const { doc } = props;
  const aiSentence = doc.ai.connected
    ? <>
      <b>{doc.ai.label}</b> answers everything
      {doc.ai.model ? <> with <span className="mono">{doc.ai.model}</span></> : null}
      .
      {doc.ai.lastCallFailed ? ' The last call did not succeed.' : null}
    </>
    : 'No AI key is saved yet. Add one below; it takes a minute.';
  return (
    <div className="settings-section" data-settings-section="ai" id="ai">
      <p className="settings-section-title">Your AI</p>
      <p className="settings-status" id="ai-status">{aiSentence}</p>
      <ConnectionsCard {...props} />
      <JobsCard {...props} />
    </div>
  );
}
