// @vitest-environment node
// Ticket 01: the tracker tile and the generic plugin card share render parts
// through a sibling module, so neither imports the other's module for them.
// This reads the two sources and pins the import direction; it renders nothing.
import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

const here = dirname(fileURLToPath(import.meta.url));
const dashboard = resolve(here, '..', 'dashboard');

const tracker = readFileSync(resolve(dashboard, 'TrackerCard.tsx'), 'utf8');
const cardView = readFileSync(resolve(dashboard, 'PluginCardView.tsx'), 'utf8');

describe('tracker tile imports', () => {
  it('the tile does not import its parent card view', () => {
    expect(tracker).not.toMatch(/from\s+'\.\/PluginCardView'/);
  });

  it('the parent card view still hands trackers to the tile', () => {
    expect(cardView).toMatch(/from\s+'\.\/TrackerCard'/);
  });

  it('both modules take the shared render parts from their own module', () => {
    expect(tracker).toMatch(/from\s+'\.\/trackerParts'/);
    expect(cardView).toMatch(/from\s+'\.\/trackerParts'/);
  });
});
