import { useCallback, useEffect, useRef, useState } from 'react';
import { getJson, postJson, SESSION_EXPIRED_MESSAGE, SESSION_EXPIRED_TITLE } from '../api';
import Button from '../components/Button';
import Notice from '../components/Notice';
import Shell from '../shell/Shell';
import ActivityTab from './ActivityTab';
import { ACTIVITY_PATH, settingsAddress, useSettingsRouter } from './router';
import Advanced from './sections/Advanced';
import Diagnostics from './sections/Diagnostics';
import MemorySection from './sections/MemorySection';
import Preferences from './sections/Preferences';
import YourAI, { type SectionProps } from './sections/YourAI';
import YourTools from './sections/YourTools';
import { nextValue } from './vocabulary';
import type { ActivityDocument, SettingsDocument } from './types';

// Settings is one React surface (spec 036, ticket 036-1): one read
// document per page, the existing POST endpoints as the contract, and
// every action answered in place with the F1-F7 feedback rules.

const BAR_SECTIONS: Array<[string, string]> = [
  ['Your AI', '#ai'],
  ['Your tools', '#tools'],
  ['Memory', '#memory'],
  ['Preferences', '#preferences'],
  ['Activity', '/settings/activity'],
  ['Advanced', '#advanced'],
  ['Diagnostics', '#diagnostics'],
];

/** The in-page section bar. Activity moves through history to the
 * sub-tab; the rest scroll to their section on this document. */
function SettingsBar({ onHash, onActivity }: { onHash: (hash: string) => void; onActivity: () => void }) {
  return (
    <nav className="settings-bar" data-settings-bar aria-label="Settings sections">
      {BAR_SECTIONS.map(([label, href]) => {
        const isActivity = href === '/settings/activity';
        return (
          <a
            key={href}
            href={isActivity ? href : `/settings${href}`}
            onClick={(event) => {
              if (isActivity) {
                event.preventDefault();
                onActivity();
                return;
              }
              event.preventDefault();
              onHash(href);
            }}
          >
            {label}
          </a>
        );
      })}
    </nav>
  );
}

/** The settings surface: one read document per page, every action answered in place. */
export default function SettingsApp() {
  const { route, navigate } = useSettingsRouter();
  const isActivity = route.path === ACTIVITY_PATH;
  const [doc, setDoc] = useState<SettingsDocument | null>(null);
  const [activity, setActivity] = useState<ActivityDocument | null>(null);
  const [loadError, setLoadError] = useState('');
  const [expired, setExpired] = useState(false);
  const [reloadCounter, setReloadCounter] = useState(0);
  const [pendingKey, setPendingKey] = useState<string | null>(null);
  const [toggleError, setToggleError] = useState('');
  const readNumber = useRef(0);

  const reload = useCallback(() => setReloadCounter((value) => value + 1), []);

  /** One setting's new value into the held document, without a refetch. */
  const updateSetting = useCallback((key: string, value: boolean | number | string) => {
    setDoc((current) => current
      ? { ...current, settings: { ...current.settings, [key]: value } }
      : current);
  }, []);

  const patch = useCallback((partial: Partial<SettingsDocument>) => {
    setDoc((current) => current ? { ...current, ...partial } : current);
  }, []);

  // One read per page: the whole surface (or the whole activity trail)
  // arrives as one document, and no widget fetches on its own.
  useEffect(() => {
    const read = ++readNumber.current;
    setLoadError('');
    setExpired(false);
    const url = settingsAddress(route);
    void (async () => {
      try {
        const result = await getJson(url);
        if (read !== readNumber.current) return;
        if (result.status === 401) {
          setExpired(true);
          setLoadError(SESSION_EXPIRED_MESSAGE);
          return;
        }
        if (!result.ok) {
          setLoadError(isActivity
            ? 'The activity trail could not be read. Try again.'
            : 'The settings could not be read. Try again.');
          return;
        }
        if (isActivity) {
          setActivity(result.data as ActivityDocument);
        } else {
          setDoc(result.data as SettingsDocument);
        }
      } catch {
        if (read === readNumber.current) {
          setLoadError(isActivity
            ? 'The desk could not be reached for the trail. Try again.'
            : 'The desk could not be reached for its settings. Try again.');
        }
      }
    })();
  }, [reloadCounter, route.path, route.search, isActivity]);

  // A deep link's fragment scrolls once its section has rendered.
  useEffect(() => {
    if (!route.hash) return;
    const id = route.hash.slice(1);
    document.getElementById(id)?.scrollIntoView({ block: 'start' });
  }, [route.hash, doc, activity]);

  /** One toggle post for any settings key: flip (or cycle) optimistically,
   * adopt the server's value on success, roll back and say so on a
   * refusal. Sample data and the feeders move more than their own value,
   * so their answers are followed by one fresh read. */
  const toggle = useCallback(async (key: string, current: boolean | number) => {
    setToggleError('');
    const optimistic = nextValue(key, current);
    updateSetting(key, optimistic);
    setPendingKey(key);
    try {
      const result = await postJson('/settings/toggle', { key, value: optimistic });
      if (!result.ok) {
        updateSetting(key, current);
        setToggleError((result.data as { error?: string }).error === 'unknown setting'
          ? 'That setting is not one the desk knows, so nothing changed.'
          : 'The setting did not change. The last value is back; try again.');
        return;
      }
      const saved = result.data as { key: string; value: boolean | number };
      updateSetting(key, saved.value);
      if (['sample_data', 'mail_feeder', 'calendar_feeder'].includes(key)) reload();
    } catch {
      updateSetting(key, current);
      setToggleError('The desk could not be reached just now. The last value is back; try again.');
    } finally {
      setPendingKey(null);
    }
  }, [reload, updateSetting]);

  if (loadError) {
    return (
      <div className="app">
        <Shell active={route.path} />
        <main>
          <div className="center-card" role="alert">
            <h1>{expired ? SESSION_EXPIRED_TITLE : 'Settings did not load'}</h1>
            <p>{loadError}</p>
            {!expired && <Button onClick={reload}>Try again</Button>}
          </div>
        </main>
      </div>
    );
  }

  if (isActivity) {
    return (
      <div className="app">
        <a className="skip-link" href="#settings-main">Skip to main content</a>
        <Shell active={route.path} />
        <main id="settings-main">
          {activity
            ? (
              <ActivityTab
                doc={activity}
                route={route}
                reload={reload}
                navigate={navigate}
              />
            )
            : (
              <div className="center-card" role="status" aria-live="polite">
                <h1>Activity</h1>
                <p>Reading the trail...</p>
              </div>
            )}
        </main>
      </div>
    );
  }

  if (!doc) {
    return (
      <div className="app">
        <Shell active={route.path} />
        <main>
          <div className="center-card" role="status" aria-live="polite">
            <h1>Settings</h1>
            <p>Reading your settings...</p>
          </div>
        </main>
      </div>
    );
  }

  const sectionProps: SectionProps = {
    doc,
    patch,
    toggle: (key, current) => void toggle(key, current),
    pendingKey,
    toggleError,
    reload,
    navigate,
  };

  return (
    <div className="app">
      <a className="skip-link" href="#settings-main">Skip to main content</a>
      <Shell active={route.path} />
      <main id="settings-main">
        <h1>Settings</h1>
        <Notice kind={doc.noticeKind === 'alert' ? 'alert' : 'status'} text={doc.notice} />
        <Notice kind="alert" text={toggleError} />
        <p>Everything this desk does, set from one page. Your AI comes first; the
          rest is grouped, so nothing you need every day sits under a switch you
          will touch once. A card&apos;s stamp is its live state on this machine, read
          when the page rendered, and a setting you have never touched is the right
          setting.</p>
        <SettingsBar
          onHash={(hash) => navigate(`/settings${hash}`)}
          onActivity={() => navigate(ACTIVITY_PATH)}
        />
        <div className="settings-stack">
          <YourAI {...sectionProps} />
          <YourTools {...sectionProps} />
          <MemorySection {...sectionProps} />
          <Preferences {...sectionProps} />
          <Advanced {...sectionProps} />
          <Diagnostics {...sectionProps} />
        </div>
      </main>
    </div>
  );
}
