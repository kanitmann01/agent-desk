// The honest "cannot run on this desk" state: a plugin that asks to reach
// the web cannot run when the plugin runner has no HTTP transport. The
// desk says so without deciding whether the plugin may be installed.
import { act, cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import MarketplaceApp from '../marketplace/MarketplaceApp';
import { detail, detailResponse, installed, installedResponse } from './marketplace-fixtures';

function jsonResponse(data: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => data,
  } as Response;
}

const WEB_CAPABILITIES = {
  sources: ['http-get'],
  permissions: ['network.allow: example.com'],
  elementKinds: ['list'],
  filesystem: [],
  network: ['example.com'],
};

function webPlugin() {
  return detail({
    id: 'competitor-watch',
    name: 'Competitor Watch',
    category: 'research',
    summary: 'Did the competitor pricing page change since the last check?',
    capabilities: WEB_CAPABILITIES,
  });
}

const NOTICE = 'This desk cannot read web pages yet, so this plugin cannot run here.';

function stubDetail(deskNetwork: boolean | undefined) {
  const fetchMock = vi.fn(async () => jsonResponse(
    detailResponse({ plugin: webPlugin(), deskNetwork }),
  ));
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

describe('a plugin that asks for the web', () => {
  beforeEach(() => {
    window.history.replaceState({}, '', '/marketplace/plugin/competitor-watch');
  });
  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    window.history.replaceState({}, '', '/');
  });

  it('says it cannot run when the desk has no web access, and leaves Install enabled', async () => {
    stubDetail(false);
    render(<MarketplaceApp />);

    expect(await screen.findByRole('heading', { level: 1, name: 'Competitor Watch' })).toBeInTheDocument();
    expect(screen.getByText(NOTICE)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Install plugin' })).toBeEnabled();
  });

  it('also reads an HTTP source as asking for the web', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse(detailResponse({
      plugin: detail({
        id: 'competitor-watch', name: 'Competitor Watch',
        capabilities: { ...WEB_CAPABILITIES, network: [] },
      }),
      deskNetwork: false,
    }))));
    render(<MarketplaceApp />);

    expect(await screen.findByText(NOTICE)).toBeInTheDocument();
  });

  it('hides Re-test once installed, because it can never succeed', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse(detailResponse({
      plugin: webPlugin(),
      installed: installed(),
      deskNetwork: false,
    }))));
    render(<MarketplaceApp />);

    expect(await screen.findByText(NOTICE)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Re-test' })).not.toBeInTheDocument();
    // Re-running the validator cannot add the missing transport either, so
    // the validator report offers no dead action on a cannot-run detail.
    expect(screen.queryByRole('button', { name: 'Re-run validator' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Re-test|Re-run/ })).not.toBeInTheDocument();
    // The two honest actions remain.
    expect(screen.getByRole('button', { name: 'Uninstall' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Purge data' })).toBeInTheDocument();
  });

  it('says an installed policy refusal is permanent and offers no retry', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse(detailResponse({
      plugin: detail({
        id: 'competitor-watch', name: 'Competitor Watch',
        capabilities: WEB_CAPABILITIES,
        eligible: false,
        ineligibleReasons: [{
          code: 'policy:risk-ceiling',
          message: 'risk tier T2 exceeds the policy ceiling T1',
        }],
      }),
      installed: installed({ id: 'competitor-watch', name: 'Competitor Watch' }),
      deskNetwork: true,
    }))));
    render(<MarketplaceApp />);

    expect(await screen.findByText('Permanently blocked on this desk.')).toBeInTheDocument();
    expect(screen.getByText('risk tier T2 exceeds the policy ceiling T1')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Re-test|Re-run/ })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Uninstall' })).toHaveClass('btn-danger');
    expect(screen.getByRole('button', { name: 'Purge data' })).toHaveClass('btn-danger');
  });

  it('shows no notice when the desk has web access', async () => {
    stubDetail(true);
    render(<MarketplaceApp />);

    await screen.findByRole('heading', { level: 1, name: 'Competitor Watch' });
    expect(screen.queryByText(NOTICE)).not.toBeInTheDocument();
  });

  it('shows no notice when the server does not send the field', async () => {
    stubDetail(undefined);
    render(<MarketplaceApp />);

    await screen.findByRole('heading', { level: 1, name: 'Competitor Watch' });
    expect(screen.queryByText(NOTICE)).not.toBeInTheDocument();
  });
});

describe('an installed plugin that cannot run', () => {
  beforeEach(() => {
    window.history.replaceState({}, '', '/marketplace/installed');
  });
  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    window.history.replaceState({}, '', '/');
  });

  function stubInstalled(deskNetwork: boolean | undefined, capabilities = WEB_CAPABILITIES) {
    const urls: string[] = [];
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      urls.push(url);
      if (url === '/api/marketplace/installed') {
        return jsonResponse(installedResponse([
          installed({
            id: 'competitor-watch',
            name: 'Competitor Watch',
            status: { status: 'attention', cause: '', checked_at: '2026-11-01T09:05:00Z' },
          }),
        ], deskNetwork));
      }
      if (url.includes('/api/marketplace/plugin/')) {
        return jsonResponse(detailResponse({
          plugin: detail({
            id: 'competitor-watch',
            name: 'Competitor Watch',
            capabilities,
          }),
          deskNetwork,
        }));
      }
      throw new Error('unexpected request: ' + url);
    });
    vi.stubGlobal('fetch', fetchMock);
    return urls;
  }

  it('shows the state with Uninstall as the primary action and no Re-test', async () => {
    stubInstalled(false);
    render(<MarketplaceApp />);

    await screen.findByRole('heading', { level: 2, name: 'Competitor Watch' });
    expect(await screen.findByText('Cannot run on this desk')).toBeInTheDocument();
    expect(screen.getByText(NOTICE)).toBeInTheDocument();
    const uninstall = screen.getByRole('button', { name: 'Uninstall' });
    expect(uninstall).toHaveClass('btn-danger');
    expect(screen.queryByRole('button', { name: /Re-test/ })).not.toBeInTheDocument();
    // Uninstall and Purge data are the two honest actions: one stops the
    // plugin and keeps its folder, the other deletes the folder. Nothing that
    // cannot make it run comes back.
    const article = screen.getByRole('heading', { level: 2, name: 'Competitor Watch' })
      .closest('article') as HTMLElement;
    expect(within(article).getAllByRole('button').map((button) => button.textContent?.trim()))
      .toEqual(['Uninstall', 'Purge data']);
    expect(within(article).queryByRole('button', { name: 'Disable' })).not.toBeInTheDocument();
    expect(within(article).queryByRole('button', { name: 'Roll back' })).not.toBeInTheDocument();
    expect(within(article).queryByRole('button', { name: /share/i })).not.toBeInTheDocument();

    const user = userEvent.setup();
    await user.click(within(article).getByRole('button', { name: 'Purge data' }));
    const purge = await screen.findByRole('dialog', { name: 'Purge data for Competitor Watch' });
    expect(within(purge).getByRole('button', { name: 'Purge data' })).toBeDisabled();
    await user.click(within(purge).getByRole('button', { name: 'Cancel' }));

    await user.click(uninstall);
    expect(await screen.findByRole('dialog', { name: 'Uninstall Competitor Watch' })).toBeInTheDocument();
  });

  it('shows an installed policy block even when the desk has web access', async () => {
    const urls: string[] = [];
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      urls.push(url);
      if (url === '/api/marketplace/installed') {
        return jsonResponse(installedResponse([
          installed({ id: 'competitor-watch', name: 'Competitor Watch' }),
        ], true));
      }
      if (url.includes('/api/marketplace/plugin/')) {
        return jsonResponse(detailResponse({
          plugin: detail({
            id: 'competitor-watch', name: 'Competitor Watch', capabilities: WEB_CAPABILITIES,
            eligible: false,
            ineligibleReasons: [{
              code: 'policy:risk-ceiling',
              message: 'risk tier T2 exceeds the policy ceiling T1',
            }],
          }),
          deskNetwork: true,
        }));
      }
      throw new Error('unexpected request: ' + url);
    }));
    render(<MarketplaceApp />);

    expect(await screen.findByText('Permanently blocked on this desk.')).toBeInTheDocument();
    expect(screen.getByText('risk tier T2 exceeds the policy ceiling T1')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Re-test/ })).not.toBeInTheDocument();
    expect(urls.some((url) => url.includes('/api/marketplace/plugin/'))).toBe(true);
  });

  /** The capability reads made for the installed row. */
  function pluginReads(urls: string[]): string[] {
    return urls.filter((url) => url.includes('/api/marketplace/plugin/'));
  }

  /**
   * Settle one eligibility read and hold the rendered page to account.
   *
   * The read starts in an effect after the row renders, so the first wait is
   * for it to be issued. Releasing its answer inside `act` drains the read,
   * its cache write, `apply()` and the render they cause: the assertions
   * after it judge the published answer, not a page that is still waiting.
   * A wrong answer is on screen by then and turns this red. The read count is
   * checked on both sides of the settle, so a duplicate cannot hide in one
   * tick.
   */
  async function settleEligibilityRead(
    urls: string[],
    release: (value: Response) => void,
    deskNetwork: boolean | undefined,
  ): Promise<void> {
    await waitFor(() => { expect(pluginReads(urls)).toHaveLength(1); });
    expect(screen.queryByText('Cannot run on this desk')).not.toBeInTheDocument();
    expect(screen.queryByText('Permanently blocked on this desk.')).not.toBeInTheDocument();

    await act(async () => {
      release(jsonResponse(detailResponse({
        plugin: detail({
          id: 'competitor-watch', name: 'Competitor Watch', capabilities: WEB_CAPABILITIES,
        }),
        deskNetwork,
      })));
    });

    expect(pluginReads(urls)).toHaveLength(1);
    expect(screen.queryByText('Cannot run on this desk')).not.toBeInTheDocument();
    expect(screen.queryByText('Permanently blocked on this desk.')).not.toBeInTheDocument();
  }

  it('shows no blocked state for an eligible plugin when the desk has web access', async () => {
    const { urls, release } = deferredDetail(true);
    await renderInstalledRow();

    await settleEligibilityRead(urls, release, true);
  });

  it('shows no blocked state for an eligible plugin when the server omits the field', async () => {
    const { urls, release } = deferredDetail(undefined);
    await renderInstalledRow();

    await settleEligibilityRead(urls, release, undefined);
  });

  function deferredDetail(deskNetwork: boolean | undefined) {
    let release: (value: Response) => void = () => {};
    const promise = new Promise<Response>((resolve) => { release = resolve; });
    const urls: string[] = [];
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      urls.push(url);
      if (url === '/api/marketplace/installed') {
        return jsonResponse(installedResponse([
          installed({
            id: 'competitor-watch',
            name: 'Competitor Watch',
            status: { status: 'attention', cause: '', checked_at: '2026-11-01T09:05:00Z' },
          }),
        ], deskNetwork));
      }
      if (url.includes('/api/marketplace/plugin/')) return promise;
      throw new Error('unexpected request: ' + url);
    });
    vi.stubGlobal('fetch', fetchMock);
    return { urls, release };
  }

  async function renderInstalledRow() {
    render(<MarketplaceApp />);
    await screen.findByRole('heading', { level: 2, name: 'Competitor Watch' });
  }

  const NON_WEB = {
    sources: ['excel-watch'], permissions: [], elementKinds: ['metric'], filesystem: [], network: [],
  };

  it('shows no state when the capability read says the plugin does not ask for the web', async () => {
    const { urls, release } = deferredDetail(false);
    await renderInstalledRow();

    // The answer is not known while the capability read is in flight: the
    // detail request has been made and nothing is claimed yet. The request
    // starts in an effect after the heading, so wait for it.
    await waitFor(() => {
      expect(urls.filter((url) => url.includes('/api/marketplace/plugin/'))).toHaveLength(1);
    });
    expect(screen.queryByText('Cannot run on this desk')).not.toBeInTheDocument();

    release(jsonResponse(detailResponse({
      plugin: detail({ id: 'competitor-watch', name: 'Competitor Watch', capabilities: NON_WEB }),
      deskNetwork: false,
    })));
    // Flush the read, its cache write and the effect that publishes it, then
    // hold the rendered page to account: the evaluated answer has landed, so
    // the absence must be real, not a race that passes before the read ends.
    await act(async () => {
      await new Promise((resolve) => { setTimeout(resolve, 0); });
    });
    expect(screen.queryByText('Cannot run on this desk')).not.toBeInTheDocument();
  });

  it('shows the state when the capability read says the plugin asks for the web', async () => {
    const { release } = deferredDetail(false);
    await renderInstalledRow();

    release(jsonResponse(detailResponse({
      plugin: detail({ id: 'competitor-watch', name: 'Competitor Watch', capabilities: WEB_CAPABILITIES }),
      deskNetwork: false,
    })));
    expect(await screen.findByText('Cannot run on this desk')).toBeInTheDocument();
    expect(screen.getByText(NOTICE)).toBeInTheDocument();
  });
});
