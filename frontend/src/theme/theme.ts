// The public tree ships one theme. public/theme-boot.js applies it before
// the first paint and, when the server offers one, loads the private overlay
// that lives outside this tree (see DESIGN.md). This module only keeps the
// browser chrome in step with the canvas.

export const DEFAULT_THEME = 'unkey';

/** Match the browser chrome to the canvas the stylesheet resolved. */
export function syncThemeColor(): void {
  const meta = document.querySelector('meta[name="theme-color"]');
  const canvas = getComputedStyle(document.documentElement).getPropertyValue('--canvas').trim();
  if (meta && canvas) meta.setAttribute('content', canvas);
}
