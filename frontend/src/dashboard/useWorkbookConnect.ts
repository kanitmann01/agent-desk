// The workbook connect walk, written once for the Get started strip and
// the sales tiles: the server's picker is the only first way in, and a
// dialog that does not open says so and offers the same two ways on
// everywhere (upload the file, or type its path). A copy fix or a new
// error code lands here.
import { useState } from 'react';
import { postFile, postJson } from '../api';

/** The picker's failure envelope, in either order the server sends it. */
interface PickAnswer {
  path?: string | null;
  error?: string;
  code?: string;
  message?: string;
}

/** The stable code and the server's own sentence from a refusal body. */
function refusal(body: PickAnswer): { code: string; sentence: string } {
  const code = typeof body.code === 'string'
    ? body.code
    : (typeof body.error === 'string' && body.error.startsWith('config:') ? body.error : '');
  const sentence = body.message
    || (typeof body.error === 'string' && body.error !== code ? body.error : '');
  return { code, sentence };
}

/** The phase line for whichever half of the workbook walk is working. */
export function workbookPhase(kind: WorkbookConnect['busyKind']): string {
  return kind === 'pick'
    ? 'Opening the file dialog'
    : kind === 'upload' ? 'Uploading the workbook' : 'Connecting the workbook';
}

export interface WorkbookConnect {
  note: string;
  busy: boolean;
  // Which half of the walk is working, so the control that started it
  // carries the honest verb.
  busyKind: 'pick' | 'upload' | 'connect' | null;
  /** The dialog could not open, so the two fallback ways on are showing. */
  fallback: boolean;
  /** A changed workbook should open the mapping sheet after it is connected. */
  mappingRequested: boolean;
  acknowledgeMapping: () => void;
  pick: (promptMapping?: boolean) => Promise<void>;
  upload: (file: File) => Promise<void>;
  connectPath: (path: string) => Promise<void>;
}

/**
 * The connect/pick walk against /sources/excel-watch.
 *
 * onExpired hands a 401 back to the caller; onConnected reloads the
 * dashboard once a workbook is connected. The register call still accepts
 * a path, which is what the picker returns and what a typed path posts.
 */
export function useWorkbookConnect(
  onExpired: () => void,
  onConnected: () => Promise<void>,
): WorkbookConnect {
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [busyKind, setBusyKind] = useState<'pick' | 'upload' | 'connect' | null>(null);
  const [fallback, setFallback] = useState(false);
  const [mappingRequested, setMappingRequested] = useState(false);

  /**
   * Connect a workbook by the path the register route accepts and reload the
   * dashboard; a note says why nothing changed.
   */
  async function connect(path: string, promptMapping = false) {
    setBusy(true);
    setBusyKind('connect');
    setNote('');
    try {
      const res = await postJson('/sources/excel-watch', { path });
      if (res.status === 401) { onExpired(); return; }
      const body = res.data as PickAnswer;
      if (!res.ok || body.error) {
        const { sentence } = refusal(body);
        setNote(sentence || 'The workbook was not connected; nothing changed. Try again.');
        return;
      }
      setFallback(false);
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
    setNote('');
    setFallback(false);
    try {
      const res = await postJson('/sources/excel-watch/pick');
      if (res.status === 401) { onExpired(); return; }
      const body = res.data as PickAnswer;
      if (!res.ok) {
        const { code, sentence } = refusal(body);
        setNote(sentence || 'The file dialog could not open on this computer.');
        setFallback(code === 'config:picker-unavailable');
        return;
      }
      if (!body.path) {
        // A closed dialog is the person's own decision, not a failure.
        setNote('');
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

  /** Store an uploaded workbook in the data folder and connect it. */
  async function upload(file: File) {
    setBusy(true);
    setBusyKind('upload');
    setNote('');
    try {
      const res = await postFile('/sources/excel-watch/upload', file, {
        'X-Workbook-Name': encodeURIComponent(file.name),
      });
      if (res.status === 401) { onExpired(); return; }
      const body = res.data as PickAnswer;
      if (!res.ok) {
        const { sentence } = refusal(body);
        setNote(sentence || 'The workbook was not uploaded; nothing changed. Try again.');
        return;
      }
      setFallback(false);
      await onConnected();
      setMappingRequested(true);
    } catch {
      setNote('The dashboard could not reach its own server; the workbook was not uploaded. Try again.');
    } finally {
      setBusy(false);
      setBusyKind(null);
    }
  }

  /** Connect the workbook path a person typed when the dialog cannot open. */
  async function connectPath(path: string) {
    await connect(path.trim(), true);
  }

  return {
    note, busy, busyKind, fallback, pick, upload, connectPath, mappingRequested,
    acknowledgeMapping: () => setMappingRequested(false),
  };
}
