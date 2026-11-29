// The one navigation definition for the rail (spec 030): the eight
// entries in their order, each with its address, its label and the
// single-letter mark the collapsed rail shows. The shell component and
// the no-script fallback both read this list, so the rail cannot split
// in two; the test suite holds the definition equal to today's entries.

export interface RailEntry {
  /** The address the entry opens. */
  href: string;
  /** The label a person reads and a screen reader announces. */
  label: string;
  /** The single-letter mark shown while the rail is collapsed. */
  mark: string;
}

/** The rail's entries, in the order they render. */
export const RAIL_ENTRIES: readonly RailEntry[] = [
  { href: '/', label: 'Dashboard', mark: 'D' },
  { href: '/inbox', label: 'Inbox', mark: 'I' },
  { href: '/assistant', label: 'Assistant', mark: 'A' },
  { href: '/agents', label: 'Agents', mark: 'A' },
  { href: '/memory', label: 'Memory', mark: 'M' },
  { href: '/mail', label: 'Mail', mark: 'M' },
  // The marketplace is the Plugins page (spec 022): a person looks for
  // their plugins, not a shop. The address is unchanged.
  { href: '/marketplace', label: 'Plugins', mark: 'P' },
  // Activity, Capabilities and Peers live under Settings now: the rail
  // carries the daily surfaces, not every route.
  { href: '/settings', label: 'Settings', mark: 'S' },
];

/**
 * The one current-page rule: the entry owns the path that is exactly its
 * address, or that address followed by a deeper path. A deep link into a
 * section (a plugin page under /marketplace) marks the section itself;
 * a lookalike prefix (/mailbox against /mail) does not.
 */
export function isCurrentPath(address: string, pathname: string): boolean {
  if (address === '/') return pathname === '/';
  return pathname === address || pathname.startsWith(`${address}/`);
}
