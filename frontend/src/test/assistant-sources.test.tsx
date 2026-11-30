// learns-you (ticket 03): an assistant answer that used recalled facts
// shows a "Used:" line under it; an answer without them shows nothing extra.
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, beforeAll, describe, expect, it } from 'vitest';
import Conversation from '../assistant/Conversation';
import type { AssistantTurn } from '../assistant/types';

function renderTurns(turns: AssistantTurn[]) {
  return render(
    <Conversation
      title="Berlin office"
      chatId={1}
      turns={turns}
      sending={false}
      aiConnected
      disabled={false}
      error={null}
      drawerOpen={false}
      onToggleDrawer={() => {}}
      onRetry={() => {}}
      onStarter={() => {}}
    />,
  );
}

describe('assistant answers show what they used', () => {
  beforeAll(() => {
    Element.prototype.scrollIntoView = () => {};
  });
  afterEach(() => cleanup());

  it('shows a Used line under an answer that carries recalled facts', () => {
    renderTurns([
      { ts: 1, role: 'user', text: 'How many people work in Berlin?' },
      { ts: 2, role: 'assistant', text: 'Forty people.', used: ['The Berlin office has 40 people.'] },
    ]);
    expect(screen.getByText('Used: The Berlin office has 40 people.')).toBeInTheDocument();
  });

  it('shows nothing extra for an answer without used facts', () => {
    renderTurns([
      { ts: 1, role: 'user', text: 'Hello' },
      { ts: 2, role: 'assistant', text: 'Hello to you.' },
    ]);
    expect(screen.queryByText(/^Used:/)).not.toBeInTheDocument();
  });
});
