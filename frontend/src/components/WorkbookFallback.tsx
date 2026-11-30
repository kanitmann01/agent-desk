// The workbook walk's second and third ways on, shared by the Get started
// strip and the Pipeline and Moves tiles. The upload tail is the tracker
// sheet's own (a house file control and one button); the path field posts
// the same register route the picker's answer uses.
import { useState } from 'react';
import Button from './Button';

interface WorkbookUploadProps {
  busy: boolean;
  pending: boolean;
  accept: string;
  onUpload: (file: File) => void;
}

/** The house file control and its one upload action. */
export function WorkbookUpload({ busy, pending, accept, onUpload }: WorkbookUploadProps) {
  const [file, setFile] = useState<File | null>(null);
  return (
    <div className="setup-actions">
      <label className="setup-field">
        Workbook file
        <input
          type="file"
          aria-label="Workbook file"
          accept={accept}
          onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          disabled={busy}
        />
      </label>
      <Button
        onClick={() => {
          if (file) onUpload(file);
        }}
        disabled={busy || file === null}
        pending={pending}
        pendingLabel="Uploading..."
        quiet
      >
        Upload this file
      </Button>
    </div>
  );
}

interface WorkbookFallbackProps {
  busy: boolean;
  uploading: boolean;
  connecting: boolean;
  onUpload: (file: File) => void;
  onPath: (path: string) => void;
}

/**
 * The two ways on when the native dialog cannot open: upload the workbook,
 * or type its full path. Neither starts a second walk.
 */
export default function WorkbookFallback({
  busy, uploading, connecting, onUpload, onPath,
}: WorkbookFallbackProps) {
  const [path, setPath] = useState('');
  return (
    <div className="workbook-fallback">
      <WorkbookUpload busy={busy} pending={uploading} accept=".xlsx,.xlsm" onUpload={onUpload} />
      <div className="setup-actions">
        <label className="setup-field">
          Workbook path
          <input
            aria-label="Workbook path"
            value={path}
            onChange={(event) => setPath(event.target.value)}
            placeholder="C:\books\sales.xlsx"
            disabled={busy}
          />
        </label>
        <Button
          onClick={() => {
            if (path.trim()) onPath(path.trim());
          }}
          disabled={busy || path.trim() === ''}
          pending={connecting}
          pendingLabel="Connecting..."
          quiet
        >
          Use this path
        </Button>
      </div>
    </div>
  );
}
