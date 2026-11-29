import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const here = import.meta.dirname;
const pagesSource = readFileSync(
  resolve(here, '../../../src/nexuusbot/server/pages.py'),
  'utf8',
);
const appJs = /APP_JS = """\\\r?\n([\s\S]*?)\r?\n"""/.exec(pagesSource)?.[1];
if (!appJs) throw new Error('pages.APP_JS was not found');
const waitScript = appJs.slice(0, appJs.indexOf('// Reserve every submit button'));

const STUCK_NOTE =
  'This is taking too long. Check that the desk is still running, then try again.';

interface WaitStartDetail {
  label: string;
  point: { x: number; y: number };
}

interface WaitEndDetail {
  label: string;
}

function bootPage(buttonAttrs = '', formAttrs = '', waitLabel = 'Wait label...') {
  const page = document.implementation.createHTMLDocument('Declared wait');
  page.body.innerHTML = `
    <main id="main">
      <form method="post" action="/run" data-wait="#result" data-wait-label="${waitLabel}"
        ${formAttrs}>
        <button type="submit" ${buttonAttrs}>Run</button>
      </form>
      <div id="result"></div>
      <p id="page-note" hidden></p>
    </main>`;
  Object.defineProperty(page, 'visibilityState', {
    value: 'visible',
    configurable: true,
  });
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockReturnValue({
    x: 20,
    y: 30,
    left: 20,
    top: 30,
    right: 120,
    bottom: 70,
    width: 100,
    height: 40,
    toJSON: () => ({}),
  });
  const pageWindow = {
    location: window.location,
    setTimeout: window.setTimeout.bind(window),
    clearTimeout: window.clearTimeout.bind(window),
    addEventListener: vi.fn(),
  } as unknown as Window;
  new Function('window', 'document', waitScript)(pageWindow, page);
  return page;
}

function submit(page: Document) {
  const form = page.querySelector('form')!;
  form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
  return form;
}

function waitEvents(page: Document, name: string): WaitStartDetail[] {
  const events: WaitStartDetail[] = [];
  page.addEventListener(name, (event) => {
    events.push((event as CustomEvent<WaitStartDetail>).detail);
  });
  return events;
}

beforeEach(() => {
  vi.useFakeTimers();
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.useRealTimers();
});

describe('a declared server-form wait', () => {
  it.each([
    ['button data-busy label', 'data-busy="Button label..."', 'data-busy="Form label..."', 'Button label...', 'Wait label...', 'Wait label...'],
    ['form data-busy label', '', 'data-busy="Form label..."', 'Form label...', 'Wait label...', 'Wait label...'],
    ['wait label', '', '', 'Wait label...', 'Wait label...', 'Wait label...'],
    ['default label', '', '', 'Working...', '', 'Working...'],
  ])('starts at 100 ms with the %s', (_name, buttonAttrs, formAttrs, expected, waitLabel, placeholderLabel) => {
    const page = bootPage(buttonAttrs, formAttrs, waitLabel);
    const starts = waitEvents(page, 'nexuusbot:wait-start');
    submit(page);

    vi.advanceTimersByTime(99);
    expect(starts).toEqual([]);
    expect(page.querySelector('[data-wait-ph]')).toBeNull();

    vi.advanceTimersByTime(1);
    expect(starts).toEqual([{ label: expected, point: { x: 70, y: 50 } }]);
    expect(page.querySelector('[data-wait-ph] .wait-line')?.textContent).toBe(placeholderLabel);
    expect(page.querySelector('button')?.getAttribute('aria-busy')).toBe('true');
  });

  it('ends at the watchdog timeout with the stuck note words', () => {
    const page = bootPage();
    const starts = waitEvents(page, 'nexuusbot:wait-start');
    const ends: WaitEndDetail[] = [];
    page.addEventListener('nexuusbot:wait-end', (event) => {
      ends.push((event as CustomEvent<WaitEndDetail>).detail);
    });
    const form = submit(page);

    vi.advanceTimersByTime(100);
    expect(starts).toHaveLength(1);
    vi.advanceTimersByTime(179899);
    expect(ends).toEqual([]);

    vi.advanceTimersByTime(1);
    expect(ends).toEqual([{ label: STUCK_NOTE }]);
    expect(page.getElementById('page-note')?.textContent).toBe(STUCK_NOTE);
    expect(page.getElementById('page-note')?.getAttribute('data-outcome')).toBe('failure');
    expect(form.getAttribute('data-busy-form')).toBeNull();
    expect(page.querySelector('[data-wait-ph]')).toBeNull();
  });
});
