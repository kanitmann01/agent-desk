import { useCallback, useEffect, useState } from 'react';

// The settings surface's client-side history (036-1): the server keeps
// serving the shell for /settings and /settings/activity, and this
// router follows the bar's moves, the activity kind filter and the
// connection deep link without a reload, including Back and Forward.

export interface SettingsRoute {
  /** '/settings' or '/settings/activity'. */
  path: string;
  /** The query as typed, led by '?' (may be empty). */
  search: string;
  /** The fragment as typed, led by '#' (may be empty). */
  hash: string;
}

/** The route as the address bar holds it right now. */
function readRoute(): SettingsRoute {
  return {
    path: window.location.pathname,
    search: window.location.search,
    hash: window.location.hash,
  };
}

/** The query parameter of the current route, or '' when absent. */
export function queryParam(route: SettingsRoute, name: string): string {
  if (!route.search) return '';
  return new URLSearchParams(route.search.replace(/^\?/, '')).get(name) ?? '';
}

export const SETTINGS_PATH = '/settings';
export const ACTIVITY_PATH = '/settings/activity';

/** The address of a settings page with its query and fragment. */
export function settingsAddress(route: Pick<SettingsRoute, 'path' | 'search' | 'hash'>): string {
  return route.path + route.search + route.hash;
}

/** True for /settings and /settings/activity, the paths this surface owns. */
export function isSettingsPath(pathname: string): boolean {
  return pathname === SETTINGS_PATH || pathname.startsWith(`${SETTINGS_PATH}/`);
}

/** Client-side history for the settings surface, including Back and Forward. */
export function useSettingsRouter() {
  const [route, setRoute] = useState<SettingsRoute>(readRoute);
  useEffect(() => {
    /** Re-read the address after a browser Back or Forward action. */
    const onPop = () => setRoute(readRoute());
    window.addEventListener('popstate', onPop);
    return () => window.removeEventListener('popstate', onPop);
  }, []);
  const navigate = useCallback((to: string, replace = false) => {
    if (to === settingsAddress(readRoute())) return;
    if (replace) window.history.replaceState({}, '', to);
    else window.history.pushState({}, '', to);
    setRoute(readRoute());
  }, []);
  return { route, navigate };
}
