// One refusal sentence from the server's answer, never an invented one.
// A form action answers `{error}` or `{message}`; a network failure has
// no body at all, so the caller keeps its own fallback.

/** The server's own refusal sentence, or the caller's fallback. */
export function refusalText(data: unknown, fallback: string): string {
  const body = (data && typeof data === 'object')
    ? data as Record<string, unknown> : {};
  const message = typeof body.message === 'string' ? body.message : '';
  const error = typeof body.error === 'string' ? body.error : '';
  return message || error || fallback;
}
