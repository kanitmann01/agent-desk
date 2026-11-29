// The one navigation definition for the rail (spec 030): the eight
// entries in their order, each with its address, its label and the
// single-letter mark the collapsed rail shows. The shell component and
// the no-script fallback both read this list, so the rail cannot split
// in two; the test suite holds the definition equal to today's entries.

import navigation from '../../../src/nexuusbot/server/static/navigation.json' with { type: 'json' };

export interface RailEntry {
  /** The address the entry opens. */
  href: string;
  /** The label a person reads and a screen reader announces. */
  label: string;
  /** The single-letter mark shown while the rail is collapsed. */
  mark: string;
}

/** The rail's entries, in the order they render. */
export const RAIL_ENTRIES = navigation as readonly RailEntry[];

/**
 * The one current-page rule: the entry owns the path that is exactly its
 * address, or that address followed by a deeper path. A deep link into a
 * section (a plugin page under /marketplace) marks the section itself;
 * a lookalike prefix (/mailbox against /mail) does not.
 */
export function isCurrentPath(address: string, pathname: string): boolean {
  const path = pathname.split(/[?#]/, 1)[0];
  if (address === '/') return path === '/';
  return path === address || path.startsWith(`${address}/`);
}
