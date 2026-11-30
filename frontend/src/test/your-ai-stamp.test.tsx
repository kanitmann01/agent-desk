import { cleanup, render } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';
import YourAI from '../settings/sections/YourAI';
import type { SettingsDocument } from '../settings/types';

// errors-settings-copy, ticket 03: Your AI tells the truth about where the
// key lives. An environment key that works is not "NONE SAVED", and the
// keychain sentence appears only where a keychain exists.

afterEach(() => {
  cleanup();
});

function aiDocument(overrides: Partial<SettingsDocument>): SettingsDocument {
  return {
    version: 'test',
    sections: ['ai'],
    notice: '',
    noticeKind: 'status',
    ai: { connected: true, label: 'Desk AI', model: 'gpt-4o-mini', lastCallFailed: false },
    presets: [],
    jobLabels: { default: 'Everything else' },
    connections: [],
    connectionsNotice: '',
    keychainAvailable: true,
    editingConnection: null,
    bindings: [],
    ...overrides,
  } as unknown as SettingsDocument;
}

function renderSection(doc: SettingsDocument) {
  const noop = () => {};
  return render(
    <YourAI
      doc={doc}
      patch={noop}
      toggle={noop}
      pendingKey={null}
      toggleError=""
      reload={noop}
      navigate={noop}
    />,
  );
}

describe('Your AI stamp and keychain sentence', () => {
  it('reads the environment key when the AI works without a saved connection', () => {
    renderSection(aiDocument({ connections: [], ai: { connected: true, label: 'Desk AI', model: 'gpt-4o-mini' } }));
    const stamp = document.getElementById('connections')?.textContent ?? '';
    expect(stamp).toContain('USING ENVIRONMENT KEY');
    expect(stamp).toContain('Desk AI');
    expect(stamp).not.toContain('NONE SAVED');
  });

  it('still reads NONE SAVED when no AI is connected', () => {
    renderSection(aiDocument({ connections: [], ai: { connected: false, label: '', model: '' } }));
    const stamp = document.getElementById('connections')?.textContent ?? '';
    expect(stamp).toContain('NONE SAVED');
    expect(stamp).not.toContain('USING ENVIRONMENT KEY');
  });

  it('states the keychain sentence only when a keychain is available', () => {
    const { container, unmount } = renderSection(aiDocument({ keychainAvailable: true }));
    expect(container.textContent).toContain("The key is kept in this computer's keychain");
    unmount();

    const without = renderSection(aiDocument({ keychainAvailable: false }));
    expect(without.container.textContent).not.toContain("kept in this computer's keychain");
    expect(without.container.textContent).toContain('This machine has no keychain');
  });
});
