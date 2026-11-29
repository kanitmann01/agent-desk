// Spec 030, ticket 030-7: the two working dialogs hold the one face beside
// their heading. While either is open the shell's rail face is not in the
// document, only that dialog's work drives the face, background activity
// cannot take it over, and the rail face returns on close with its own
// state intact. A procedural dialog mounts none and leaves the rail alone.
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { resetFaceStore, setActivity } from '../face/store';
import DescribePlugin from '../marketplace/DescribePlugin';
import TrackerCard from '../dashboard/TrackerCard';
import Shell from '../shell/Shell';
import { ConsentSheet } from '../marketplace/ConsentSheet';
import type { PluginCard } from '../types';

function jsonResponse(data: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => data,
  } as Response;
}

function railSlot(): HTMLElement | null {
  return document.querySelector('[data-face-slot="rail"]');
}

function railFace(): HTMLElement | null {
  return document.querySelector('[data-face-slot="rail"] .face-box');
}

function modalFace(): HTMLElement | null {
  return document.querySelector('[data-face-slot="modal"] .face-box');
}

function moodOf(face: HTMLElement | null): string | null {
  return face?.getAttribute('data-mood') ?? null;
}

/** A global activity the shell's rail shows, as a background pass would. */
function holdGlobal(id: string, mood: 'blocked' | 'working' | 'waiting', label: string) {
  act(() => setActivity({ id, mood, label, scope: 'global' }));
}

const setupCard: PluginCard = {
  id: 'excel-report',
  title: 'Workbook tracker',
  version: '0.1.0',
  pilot: false,
  state: 'enabled',
  freshness: 'setup',
  cause: '',
  payload: {
    elements: [],
    setup: { pluginId: 'excel-report', instanceId: 'main', name: 'Workbook tracker', step: 'source' },
  },
};

const preview = {
  sheet: 'Data',
  headers: ['Region', 'Booked'],
  rows: [['East', '10'], ['West', '5']],
};

describe('the two working dialogs hold the face', () => {
  beforeEach(() => {
    window.localStorage.clear();
  });
  afterEach(() => {
    cleanup();
    resetFaceStore();
    vi.unstubAllGlobals();
    window.localStorage.clear();
  });

  it('takes the rail face away for the plugin description dialog and returns it on close', async () => {
    const user = userEvent.setup();
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      if (String(input).includes('/api/wizard/availability')) {
        return jsonResponse({ autofill: true });
      }
      return jsonResponse({});
    }));
    render(
      <>
        <Shell inboxWaiting={0} />
        <DescribePlugin />
      </>,
    );
    holdGlobal('desk-check', 'blocked', 'A desk check is failing');
    expect(moodOf(railFace())).toBe('blocked');

    await user.click(screen.getByRole('button', { name: 'Describe a plugin in plain English' }));
    const dialog = await screen.findByRole('dialog');
    // The rail face is not in the document while the dialog holds the face.
    expect(railSlot()).toBeNull();
    const slot = dialog.querySelector('[data-face-slot="modal"]') as HTMLElement;
    expect(slot).not.toBeNull();
    // Decorative and out of the focus order: the Tab trap cannot reach it.
    expect(slot).toHaveAttribute('aria-hidden', 'true');
    expect(slot.getAttribute('tabindex')).toBeNull();
    expect(slot.querySelectorAll(
      'button, a, input, select, textarea, [tabindex]:not([tabindex="-1"])',
    )).toHaveLength(0);
    expect(modalFace()).toHaveAttribute('data-mood', 'idle');

    // Background work does not change the dialog's face.
    holdGlobal('background-pass', 'working', 'A background pass is running');
    expect(modalFace()).toHaveAttribute('data-mood', 'idle');

    // Escape closes it; the rail face returns with the state it had.
    fireEvent.keyDown(document, { key: 'Escape' });
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
    expect(railSlot()).not.toBeNull();
    expect(moodOf(railFace())).toBe('blocked');
  });

  it('takes the rail face away for the tracker setup dialog and returns it on close', async () => {
    const user = userEvent.setup();
    let release: (value: unknown) => void = () => {};
    const pending = new Promise((resolve) => { release = resolve; });
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      const target = String(url);
      if (target.includes('/widgets/settings')) return jsonResponse({});
      if (target.endsWith('/pick')) return jsonResponse({ preview });
      if (target.endsWith('/suggest')) {
        await pending;
        return jsonResponse({
          proposal: {
            labelColumn: 'Region', valueColumn: 'Booked', aggregate: 'sum',
            reason: 'Booked looks like the amount.', source: 'model',
          },
        });
      }
      return jsonResponse({}, 404);
    }));
    render(
      <>
        <Shell inboxWaiting={0} />
        <TrackerCard card={setupCard} onRefetch={async () => {}} onExpired={() => {}} />
      </>,
    );
    holdGlobal('desk-check', 'blocked', 'A desk check is failing');
    expect(moodOf(railFace())).toBe('blocked');

    await user.click(screen.getByRole('button', { name: 'Set up' }));
    expect(railSlot()).toBeNull();
    const slot = document.querySelector('[data-face-slot="modal"]') as HTMLElement;
    expect(slot).toHaveAttribute('aria-hidden', 'true');
    expect(slot.getAttribute('tabindex')).toBeNull();
    expect(slot.querySelectorAll(
      'button, a, input, select, textarea, [tabindex]:not([tabindex="-1"])',
    )).toHaveLength(0);
    await user.click(screen.getByRole('button', { name: 'Open a workbook' }));

    // The dialog's own work (choosing the columns) drives the face.
    await waitFor(() => expect(modalFace()).toHaveAttribute('data-mood', 'thinking'));
    holdGlobal('background-pass', 'working', 'A background pass is running');
    expect(modalFace()).toHaveAttribute('data-mood', 'thinking');

    release(undefined);
    await waitFor(() => expect(modalFace()).toHaveAttribute('data-mood', 'done'));

    fireEvent.keyDown(document, { key: 'Escape' });
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
    expect(railSlot()).not.toBeNull();
    expect(moodOf(railFace())).toBe('blocked');
  });

  it('mounts no face in a consent review and leaves the rail face alone', async () => {
    render(
      <>
        <Shell inboxWaiting={0} />
        <ConsentSheet
          open
          title="Install AR Aging"
          intro="It reads invoices."
          scopes={['read:mail']}
          canNever={[]}
          confirmLabel="Install"
          onCancel={() => {}}
          onConfirm={() => {}}
        />
      </>,
    );
    holdGlobal('desk-check', 'waiting', 'Two decisions are waiting');
    expect(moodOf(railFace())).toBe('waiting');

    const dialog = screen.getByRole('dialog', { name: 'Install AR Aging' });
    expect(dialog.querySelector('[data-face-slot]')).toBeNull();
    expect(dialog.querySelector('.face-box')).toBeNull();
    // Procedural dialogs never register the modal slot: the rail face stays.
    expect(railSlot()).not.toBeNull();
    expect(document.querySelector('[data-face-slot="modal"]')).toBeNull();
    expect(moodOf(railFace())).toBe('waiting');
  });
});
