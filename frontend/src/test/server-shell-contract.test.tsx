/// <reference types="vite/client" />
// The shell's static entry markup is the no-script fallback's contract.
// Regenerate the shared golden with: npm run rail:golden
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { RailEntries } from '../shell/Shell';
import { RAIL_ENTRIES } from '../shell/navigation';

const golden = resolve(import.meta.dirname, '../../../tests/fixtures/server-shell-rail.json');
const fixtures = RAIL_ENTRIES.flatMap((entry) =>
  [0, 3].flatMap((inboxWaiting) =>
    [false, true].map((collapsed) => ({ active: entry.href, inboxWaiting, collapsed })),
  ),
);

function rendered() {
  return fixtures.map((input) => ({
    ...input,
    html: renderToStaticMarkup(
      <RailEntries active={input.active} inboxWaiting={input.inboxWaiting} collapsed={input.collapsed} />,
    ),
  }));
}

describe('the fallback rail equals the shell static markup', () => {
  it('holds all eight paths, both counts and both collapse states in one golden', () => {
    const rows = rendered();
    expect(rows).toHaveLength(32);
    if (import.meta.env.MODE === 'update') {
      writeFileSync(golden, `${JSON.stringify(rows, null, 2)}\n`, 'utf8');
    }
    expect(rows).toEqual(JSON.parse(readFileSync(golden, 'utf8')));
  });
});
