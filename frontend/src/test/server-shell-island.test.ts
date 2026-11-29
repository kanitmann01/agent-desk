// The server island must preserve an explicitly empty active path: the
// walkthrough and touches pages have no rail entry to mark current.
import type { ReactNode } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { waitFor } from '@testing-library/react';

const mounted = vi.hoisted(() => ({ render: vi.fn(), unmount: vi.fn() }));
vi.mock('react-dom/client', async (importOriginal) => {
  const actual = await importOriginal<typeof import('react-dom/client')>();
  return {
    ...actual,
    createRoot: (container: Element | DocumentFragment) => {
      const root = actual.createRoot(container);
      mounted.unmount.mockImplementation(() => root.unmount());
      return {
        render: (element: ReactNode) => {
          mounted.render(element);
          root.render(element);
        },
      };
    },
  };
});

beforeEach(() => {
  vi.resetModules();
  mounted.render.mockClear();
  mounted.unmount.mockClear();
  vi.stubGlobal('fetch', vi.fn(async (url: RequestInfo | URL) =>
    String(url) === '/api/agent-loop'
      ? Response.json({
        enabled: true, intervalMinutes: 60, lastRunTs: null, nextRunTs: null,
        running: false, currentStep: null, lastOk: null, lastSteps: [],
      })
      : Response.json({ inbox: { waiting: 0 }, deskCheck: { attention: 0, top: null } }),
  ));
});

afterEach(() => {
  mounted.unmount();
  document.body.innerHTML = '';
  vi.unstubAllGlobals();
});

describe('the server shell island mount', () => {
  it.each([
    ['/walkthrough/calendar', 'data-active=""', ''],
    ['/what-this-touches', 'data-active=""', ''],
    ['/peers', 'data-active="/peers"', '/peers'],
    ['/', '', '/'],
  ])('%s mounts with the server active path and marker', async (_page, attribute, expected) => {
    document.body.innerHTML = `<div id="server-shell-root" ${attribute}></div>`;
    await import('../shell/island');
    const element = mounted.render.mock.calls[0][0].props.children;
    expect(element.props.active).toBe(expected);
    expect(element.props.serverPage).toBe(true);
    await waitFor(() => expect(document.querySelector('.sh-rail')).not.toBeNull(), { timeout: 5000 });
    if (expected === '/') {
      expect(document.querySelector('.sh-rail [aria-current="page"]')).toHaveAttribute('href', '/');
    } else {
      expect(document.querySelector('.sh-rail [aria-current="page"]')).toBeNull();
      expect(document.querySelector('.sh-phone-current')).toHaveTextContent('Nexuus Bot');
    }
  });
});
