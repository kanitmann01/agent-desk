// @vitest-environment node
// Dev-proxy completeness: in dev mode the vite server must hand every
// server-rendered page to the Python API, or a rail tab silently serves
// the dashboard shell again and the tab looks dead. These tests read
// vite.config.ts and the SPA's own link and call sets, so a future page
// or endpoint cannot be missed: they render nothing, they only read
// source files (the tokens tests' convention).
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

const here = dirname(fileURLToPath(import.meta.url));
const frontend = resolve(here, '..', '..');

const viteConfig = readFileSync(resolve(frontend, 'vite.config.ts'), 'utf8');
// The rail's links live in the one navigation definition the shell reads;
// the dashboard footer keeps its own hrefs beside them.
const navigation = JSON.parse(readFileSync(
  resolve(frontend, '..', 'src', 'nexuusbot', 'server', 'static', 'navigation.json'),
  'utf8',
)) as Array<{ href: string }>;

// The backendPaths array literal in vite.config.ts, with line comments
// stripped first so prose apostrophes cannot pose as quotes.
const pathsMatch = /const backendPaths = \[([\s\S]*?)\];/.exec(viteConfig);
const backendPaths = pathsMatch
  ? [...pathsMatch[1].replace(/^\s*\/\/.*$/gm, '').matchAll(/'([^']*)'|"([^"]*)"/g)]
      .map((m) => m[1] ?? m[2])
  : [];

// Every server-page href the rail's definition and the dashboard footer carry.
function hrefsOf(source: string): string[] {
  return [
    ...source.matchAll(/href=["']([^"']+)["']|href:\s*'([^']+)'/g),
  ].map((m) => m[1] ?? m[2]);
}
// Every server-page href the SPA writes: the rail's definition plus every
// href literal in the source tree. The settings pages link to server pages
// the dashboard footer never shows (the calendar setup guide), so scanning
// only Dashboard.tsx would let those links go unchecked.
const linkedHrefs = [...new Set([
  ...navigation.map((entry) => entry.href),
  ...walkSources(resolve(frontend, 'src')).flatMap((file) => hrefsOf(readFileSync(file, 'utf8'))),
].map((href) => href.split('#')[0]))].filter((href) => href.startsWith('/'));

// Every plain-form action the SPA posts to a server surface. Today the
// only one is the plugin wizard's door on the Plugins page (spec 022
// moved it out of the home header), so the scan walks every source file:
// a form behind a component the dashboard no longer holds is still a form.
const formActions = [...new Set(
  walkSources(resolve(frontend, 'src')).flatMap((file) =>
    [...readFileSync(file, 'utf8').matchAll(/action=["']([^"']+)["']/g)].map((m) => m[1])),
)].filter((action) => action.startsWith('/'));

// The API targets the SPA calls: walk every source file (the test tree
// itself excluded, as the tokens walk does) and collect the string
// literals handed to getJson/postJson. Template-literal prefixes count
// up to the first ${.
function walkSources(dir: string): string[] {
  const out: string[] = [];
  for (const entry of readdirSync(dir)) {
    if (entry === 'test') continue;
    const full = resolve(dir, entry);
    if (statSync(full).isDirectory()) out.push(...walkSources(full));
    else if (/\.(ts|tsx)$/.test(entry)) out.push(full);
  }
  return out;
}
const apiTargets = walkSources(resolve(frontend, 'src'))
  .flatMap((file) => readFileSync(file, 'utf8').match(/\b(?:getJson|postJson)\((`[^`]*`|'[^']*'|"[^"]*")/g) ?? [])
  .map((call) => call.slice(call.indexOf('(') + 2, -1).split('${')[0]);

// Path constants the cards keep (WALKTHROUGH_PATH today): a named
// constant holding a /-literal is still a link the SPA makes to a
// server page, and the href scan above cannot see it. SCREAMING_CASE
// names only, so prose strings cannot sneak in.
const pathConstants = [
  ...new Set(
    walkSources(resolve(frontend, 'src', 'dashboard')).flatMap((file) =>
      [
        ...readFileSync(file, 'utf8').matchAll(
          /const\s+[A-Z][A-Z0-9_]*\s*=\s*(?:'([^']+)'|"([^"]+)")/g,
        ),
      ]
        .map((m) => m[1] ?? m[2])
        .filter((value) => value.startsWith('/')),
    ),
  ),
];

// The routes the dev server serves itself: the dashboard shell at / and
// every marketplace deep link, which the Python server also hands to the
// SPA shell so a refresh on a deep link works.
const SPA_ROUTES = ['/', '/marketplace'];

function isSpaRoute(target: string): boolean {
  return SPA_ROUTES.includes(target) || target.startsWith('/marketplace/');
}

function isProxied(target: string): boolean {
  return backendPaths.some((p) => target === p || target.startsWith(`${p}/`));
}

describe('the dev proxy covers every server page the SPA links to', () => {
  it('parses a non-empty backendPaths list from vite.config.ts', () => {
    expect(backendPaths.length).toBeGreaterThan(0);
  });

  // The guards below keep the it.each blocks honest: if a refactor
  // moves hrefs or actions behind constants the scans cannot read, the
  // collection empties and these named cases fail instead of the each
  // blocks quietly running zero cases and staying green.
  it('collects a non-empty set of rail and footer hrefs to check', () => {
    expect(linkedHrefs.length).toBeGreaterThan(0);
    expect(linkedHrefs).toContain('/settings');
    expect(linkedHrefs).toContain('/marketplace');
  });

  it('collects the form actions to check', () => {
    expect(formActions.length).toBeGreaterThan(0);
    expect(formActions).toContain('/wizard/start');
  });

  it('collects the API call targets to check', () => {
    expect(new Set(apiTargets).size).toBeGreaterThan(0);
  });

  it('sees the card path constants the href scan cannot', () => {
    // The Outlook connect link is kept behind a constant; the scan must
    // keep seeing it, or this pin has gone hollow.
    expect(pathConstants).toContain('/sources/calendar-bridge/microsoft/connect');
  });

  it.each(linkedHrefs)('rail or footer href %s is served in dev mode', (href) => {
    expect(
      isSpaRoute(href) || isProxied(href),
      `${href} is neither an SPA route nor listed in backendPaths; add it to vite.config.ts`,
    ).toBe(true);
  });

  it.each(formActions)('form action %s reaches the backend in dev mode', (action) => {
    expect(isProxied(action), `${action} is not listed in backendPaths`).toBe(true);
  });

  it.each([...new Set(apiTargets)])('API call %s reaches the backend in dev mode', (target) => {
    expect(isProxied(target), `${target} is not covered by any backendPaths prefix`).toBe(true);
  });

  it.each(pathConstants)('path constant %s is served in dev mode', (target) => {
    expect(
      isSpaRoute(target) || isProxied(target),
      `${target} is neither an SPA route nor listed in backendPaths; add it to vite.config.ts`,
    ).toBe(true);
  });

  it('serves every marketplace deep link from the SPA in dev mode', () => {
    for (const path of [
      '/marketplace',
      '/marketplace/plugin/ar-aging',
      '/marketplace/pack/manager',
      '/marketplace/installed',
      '/marketplace/publishers',
      '/marketplace/studio',
    ]) {
      expect(isSpaRoute(path), `${path} is not treated as an SPA route`).toBe(true);
    }
  });

  it('keeps the legacy plugin page and the rail surfaces proxied one release', () => {
    for (const path of ['/plugins', '/activity', '/memory', '/mail', '/capabilities']) {
      expect(backendPaths, `${path} missing from backendPaths`).toContain(path);
    }
  });

  it('keeps the audit, walkthrough, what-this-touches and wizard surfaces proxied', () => {
    for (const path of ['/audit', '/walkthrough', '/what-this-touches', '/wizard']) {
      expect(backendPaths).toContain(path);
    }
  });
});
