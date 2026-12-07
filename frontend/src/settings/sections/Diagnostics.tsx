// Diagnostics (038-1): the desk-health matrix, moved off Home. It is the
// same dense table Home used to draw, with its one-line count, its quiet
// foot, the desk-check link and the two Re-test actions. Nothing here is
// prose: the table is the section.
import { useState } from 'react';
import { postJson } from '../../api';
import Button from '../../components/Button';
import SectionCard from '../../components/SectionCard';
import { HealthMatrix } from '../../dashboard/cells';
import { agentCheckedLine, deskCheckAlert } from '../../dashboard/briefModel';
import { buildHealth, healthFoot, withAction } from '../../dashboard/health';
import type { SectionProps } from './YourAI';

export default function Diagnostics({ doc, reload }: SectionProps) {
  const [busy, setBusy] = useState('');
  const [note, setNote] = useState('');

  const view = buildHealth({
    sources: doc.sources ?? { items: [] },
    sales: {
      enabled: doc.settings.excel_enabled !== false,
      status: doc.excelStatus,
    },
    commitments: {
      status: doc.calendarStatus
        ? {
            generatedAt: doc.calendarStatus.generatedAt,
            keyEvent: doc.calendarStatus.keyEvent,
          }
        : null,
    },
    research: doc.research ?? { enabled: false, lastAnsweredTs: null },
    plugins: doc.plugins?.cards ?? [],
  });

  /** Run one Re-test, say what happened, then re-read the document. */
  async function retest(key: string, path: string, body?: Record<string, unknown>) {
    setBusy(key);
    setNote('');
    try {
      const result = await postJson(path, body);
      if (!result.ok) {
        setNote((result.data as { error?: string }).error || 'The re-test did not run; try again in a moment.');
        return;
      }
      setNote(key === 'workbook' ? 'Re-tested the workbook just now.' : 'Re-tested the plugin just now.');
      reload();
    } catch {
      setNote('The desk could not be reached just now; the re-test did not run. Try again.');
    } finally {
      setBusy('');
    }
  }

  const workbookConfigured = Boolean(doc.excelStatus?.configured);
  const sources = workbookConfigured
    ? withAction(view.sources, 'excel-watch', (
      <Button
        tone="secondary"
        className="btn-sm"
        aria-label="Re-test workbook"
        disabled={busy !== ''}
        pending={busy === 'workbook'}
        pendingLabel="Re-testing…"
        quiet
        onClick={() => void retest('workbook', '/sources/excel-watch/retest')}
      >
        Re-test
      </Button>
    ))
    : view.sources;
  const plugins = view.plugins.map((row) => row.id
    ? {
        ...row,
        action: (
          <Button
            tone="secondary"
            className="btn-sm"
            aria-label={`Re-test ${row.name}`}
            disabled={busy !== ''}
            pending={busy === row.id}
            pendingLabel="Re-testing…"
            quiet
            onClick={() => void retest(row.id ?? '', '/api/marketplace/retest', { id: row.id })}
          >
            Re-test
          </Button>
        ),
      }
    : row);
  const check = deskCheckAlert({
    attention: doc.deskCheck.findings?.length ?? 0,
    top: doc.deskCheck.findings?.[0] ?? null,
  });
  const checked = agentCheckedLine({
    enabled: Number(doc.settings.agent_loop_minutes ?? 0) > 0,
    lastRunTs: doc.agentLoop?.lastRunTs ?? null,
  });
  const stamp = [...view.sources, ...view.plugins].every((row) => row.live)
    ? 'ALL LIVE' : 'CHECK ATTENTION';

  return (
    <div className="settings-section" data-settings-section="diagnostics" id="diagnostics">
      <p className="settings-section-title">Diagnostics</p>
      <SectionCard id="diagnostics-health" title="Desk health" stamp={stamp}>
        <p className="mono diagnostics-count">{view.sourceMeta}</p>
        <HealthMatrix sources={sources} plugins={plugins} />
        <p className="empty">{healthFoot(view.sources, view.plugins)}</p>
        {check ? <p className="alert"><a href={check.href}>{check.label}</a></p> : null}
        {checked ? <p className="empty">{checked}</p> : null}
        {note ? <p className="alert" role="status">{note}</p> : null}
      </SectionCard>
    </div>
  );
}
