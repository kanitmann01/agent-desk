/// <reference types="vite/client" />
// The shell's static entry markup is the server rail's contract.
// Regenerate the shared golden with: npm run rail:golden
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { RailEntries } from '../shell/Shell';
import { RAIL_ENTRIES } from '../shell/navigation';

const golden = resolve(import.meta.dirname, '../../../tests/fixtures/server-shell-rail.json');
const fixtures = RAIL_ENTRIES.flatMap((entry) =>
  [0, 3].map((inboxWaiting) => ({ active: entry.href, inboxWaiting })),
);

function rendered() {
  return fixtures.map((input) => ({
    ...input,
    html: renderToStaticMarkup(
      <RailEntries active={input.active} inboxWaiting={input.inboxWaiting} />,
    ),
  }));
}

describe('the server rail equals the shell static markup', () => {
  it('holds all nine paths and both counts in one golden', () => {
    const rows = rendered();
    expect(rows).toHaveLength(18);
    if (import.meta.env.MODE === 'update') {
      writeFileSync(golden, `${JSON.stringify(rows, null, 2)}\n`, 'utf8');
    }
    expect(rows).toEqual(JSON.parse(readFileSync(golden, 'utf8')));
  });
});
