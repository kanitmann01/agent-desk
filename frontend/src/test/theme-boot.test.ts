// @vitest-environment jsdom
// The private overlay loader: one optional file outside the tree, rejected
// when its id or token values could break the rule it is written into.
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const boot = readFileSync(
  resolve(__dirname, '..', '..', 'public', 'theme-boot.js'),
  'utf8',
);

function run(overlay: unknown): void {
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, json: async () => overlay })));
  new Function(boot)();
}

beforeEach(() => {
  localStorage.clear();
  document.head.innerHTML = '<meta name="theme-color" content="#060609">';
  document.documentElement.removeAttribute('data-theme');
  document.querySelectorAll('[data-theme-overlay]').forEach((node) => node.remove());
});

afterEach(() => {
  vi.unstubAllGlobals();
  document.querySelectorAll('[data-theme-overlay]').forEach((node) => node.remove());
});

describe('the private overlay loader', () => {
  it('applies a valid id and keeps only safe token declarations', async () => {
    run({
      id: 'private',
      tokens: {
        '--canvas': '#101014',
        '--accent': '#fff;}body{display:none',
        'not-a-token': '#fff',
      },
    });

    await vi.waitFor(() => {
      expect(document.documentElement.dataset.theme).toBe('private');
    });
    const style = document.querySelector('[data-theme-overlay]');
    expect(style?.textContent).toBe(':root[data-theme="private"]{--canvas:#101014;}');
  });

  it('leaves the default theme when the id is invalid or the file is absent', async () => {
    run({ id: 'not a theme', tokens: { '--canvas': '#101014' } });
    await vi.waitFor(() => {
      expect(document.documentElement.dataset.theme).toBe('unkey');
    });
    expect(document.querySelector('[data-theme-overlay]')).toBeNull();
  });
});
