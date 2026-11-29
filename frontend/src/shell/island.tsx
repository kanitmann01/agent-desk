// The fixed-name island every server-rendered page mounts beside its
// no-script fallback. The boot script has already reserved the column.
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import Shell from './Shell';

const root = document.getElementById('server-shell-root');
if (root) {
  const active = root.dataset.active ?? '/';
  const inboxWaiting = Number(root.dataset.inboxWaiting || 0);
  createRoot(root).render(
    <StrictMode>
      <Shell active={active} inboxWaiting={inboxWaiting} serverPage />
    </StrictMode>,
  );
}
