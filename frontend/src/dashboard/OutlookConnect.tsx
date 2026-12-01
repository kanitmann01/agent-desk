// The one Connect Outlook control (Graph sign-in): the same four states the
// server-rendered pages show, so the strip and the brief never offer a
// flow or an .eml folder again.
import { useState } from 'react';
import type { OutlookStatus } from '../types';
import Button from '../components/Button';

export const OUTLOOK_CONNECT = '/sources/calendar-bridge/microsoft/connect';

/** 'Synced just now' / 'Synced N min ago' from epoch seconds. */
export function syncedLabel(ts: number | null, nowMs = Date.now()): string {
  if (!ts) return 'Connected. The first sync is on its way.';
  const minutes = Math.floor(Math.max(0, nowMs / 1000 - ts) / 60);
  return minutes < 1 ? 'Synced just now.' : `Synced ${minutes} min ago.`;
}

/** Connect Outlook in its current state: not set up, connect, synced, or approval needed. */
export default function OutlookConnect({ status }: { status: OutlookStatus }) {
  const [copied, setCopied] = useState(false);
  if (!status.configured) {
    return (
      <span className="outlook-connect">
        <Button tone="secondary" className="btn-sm" disabled>Connect Outlook</Button>
        <span className="gs-why">
          Not configured: this desk needs the app&apos;s client ID.{' '}
          <a href="/settings#mail-folder-card">Use a local .eml folder</a>
        </span>
      </span>
    );
  }
  if (status.connected) return <span className="gs-state">{syncedLabel(status.syncedTs)}</span>;
  return (
    <span className="outlook-connect">
      <Button tone="secondary" className="btn-sm" href={OUTLOOK_CONNECT}>Connect Outlook</Button>
      {status.error ? <span className="alert" role="status">{status.error}</span> : null}
      {status.adminConsentUrl ? (
        <span className="outlook-consent">
          <input readOnly aria-label="Admin consent link" value={status.adminConsentUrl}
            onFocus={(e) => e.currentTarget.select()} />
          <button type="button" className="text-btn"
            onClick={() => void navigator.clipboard?.writeText(status.adminConsentUrl).then(() => setCopied(true))}>
            {copied ? 'Copied' : 'Copy link for IT'}
          </button>
        </span>
      ) : null}
    </span>
  );
}
