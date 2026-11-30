// The two markers a stored failure turn starts with. The server writes
// them into a turn it could not answer; every surface that lists turns
// drops them through the one helper, so a failure is never drawn as an
// answer on one page and hidden on another.
export const UNANSWERED_MARKER = '[not answered]';
export const LEGACY_UNANSWERED_MARKER = '[degraded]';

/** Whether one assistant turn is a stored failure, never shown as an answer. */
export function isUnansweredTurn(turn: { role: string; text: string }): boolean {
  return turn.role === 'assistant'
    && (turn.text.startsWith(UNANSWERED_MARKER)
      || turn.text.startsWith(LEGACY_UNANSWERED_MARKER));
}
