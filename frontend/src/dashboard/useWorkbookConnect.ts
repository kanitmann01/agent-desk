// The workbook connect walk, written once for the Get started strip and
// the sales tiles: the server's picker is the only way in, and a dialog
// that does not open says so. A copy fix or a new error code lands here.
import { useState } from 'react';
import { postJson } from '../api';

export interface WorkbookConnect {
  note: string;
  busy: boolean;
  // Which half of the walk is working, so the control that started it
  // carries the honest verb.
  busyKind: 'pick' | 'connect' | null;
  /** A changed workbook should open the mapping sheet after it is connected. */
  mappingRequested: boolean;
  acknowledgeMapping: () => void;
  pick: (promptMapping?: boolean) => Promise<void>;
}

/**
 * The connect/pick walk against /sources/excel-watch.
 *
 * onExpired hands a 401 back to the caller; onConnected reloads the
 * dashboard once a workbook is connected. The register call still accepts
 * a path, which is what the picker returns.
 */
export function useWorkbookConnect(
  onExpired: () => void,
  onConnected: () => Promise<void>,
): WorkbookConnect {
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [busyKind, setBusyKind] = useState<'pick' | 'connect' | null>(null);
  const [mappingRequested, setMappingRequested] = useState(false);

  /**
   * Connect a workbook by the path the picker returned and reload the
   * dashboard; a note says why nothing changed.
   */
  async function connect(path: string, promptMapping = false) {
    setBusy(true);
    setBusyKind('connect');
    try {
      const res = await postJson('/sources/excel-watch', { path });
      if (res.status === 401) { onExpired(); return; }
      const body = res.data as { error?: string };
      if (!res.ok || body.error) {
        setNote(body.error || 'The workbook was not connected; nothing changed. Try again.');
        return;
      }
      setNote('');
      await onConnected();
      setMappingRequested(promptMapping);
    } catch {
      setNote('The dashboard could not reach its own server; nothing was connected. Try again.');
    } finally {
      setBusy(false);
      setBusyKind(null);
    }
  }

  /** Open the file dialog and connect the chosen workbook. */
  async function pick(promptMapping = false) {
    setBusy(true);
    setBusyKind('pick');
    try {
      const res = await postJson('/sources/excel-watch/pick');
      if (res.status === 401) { onExpired(); return; }
      const body = res.data as { path?: string | null };
      if (!body.path) {
        setNote('The file dialog did not open. Try again; if it keeps failing, restart the app.');
        return;
      }
      await connect(body.path, promptMapping);
    } catch {
      setNote('The dashboard could not reach its own server; the file dialog was not opened. Try again.');
    } finally {
      setBusy(false);
      setBusyKind(null);
    }
  }

  return {
    note, busy, busyKind, pick, mappingRequested,
    acknowledgeMapping: () => setMappingRequested(false),
  };
}
