// Connect Outlook replaces the Power Automate walkthrough and the .eml
// folder on the strip and the brief: one control, four states, read from
// the server's setup.outlook as sent.
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';
import OutlookConnect, { OUTLOOK_CONNECT, syncedLabel } from '../dashboard/OutlookConnect';
import type { OutlookStatus } from '../types';

const BASE: OutlookStatus = {
  configured: true, connected: false, account: '', error: '', adminConsentUrl: '', syncedTs: null,
};

afterEach(cleanup);

describe('OutlookConnect', () => {
  it('is disabled and says why when the desk has no client ID', () => {
    render(<OutlookConnect status={{ ...BASE, configured: false }} />);
    expect(screen.getByRole('button', { name: 'Connect Outlook' })).toBeDisabled();
    expect(screen.getByText(/Not configured/)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Use a local .eml folder' })).toHaveAttribute('href', '/settings#mail-folder-card');
  });

  it('links to the sign-in when configured', () => {
    render(<OutlookConnect status={BASE} />);
    expect(screen.getByRole('link', { name: 'Connect Outlook' })).toHaveAttribute('href', OUTLOOK_CONNECT);
  });

  it('says when it last synced once connected', () => {
    const now = Date.now();
    render(<OutlookConnect status={{ ...BASE, connected: true, syncedTs: now / 1000 - 12 * 60 }} />);
    expect(screen.getByText('Synced 12 min ago.')).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'Connect Outlook' })).toBeNull();
  });

  it('asks for the one-time approval with a copyable admin link', () => {
    const url = 'https://login.microsoftonline.com/organizations/adminconsent?client_id=abc';
    render(<OutlookConnect status={{ ...BASE, error: 'Your organisation needs to approve this app once.', adminConsentUrl: url }} />);
    expect(screen.getByRole('status')).toHaveTextContent('Your organisation needs to approve this app once.');
    expect(screen.getByLabelText('Admin consent link')).toHaveValue(url);
    expect(screen.getByRole('button', { name: 'Copy link for IT' })).toBeInTheDocument();
  });

  it('labels the sync age', () => {
    expect(syncedLabel(null)).toMatch(/first sync/);
    expect(syncedLabel(1000, 1000 * 1000 + 30_000)).toBe('Synced just now.');
  });
});
