// The one error note (spec 037): what failed, why, what next, and the two
// actions every failure offers. The surfaces reuse this contract instead
// of each writing its own alert.
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import ErrorNote from '../components/ErrorNote';

afterEach(cleanup);

describe('ErrorNote', () => {
  it('says what failed, why, and what next', () => {
    render(
      <ErrorNote
        what="Your question was not answered"
        why="No AI key is saved."
        next="Add your key in Settings, then ask again."
      />,
    );
    const note = screen.getByRole('alert');
    expect(note).toHaveTextContent('Your question was not answered');
    expect(note).toHaveTextContent('No AI key is saved.');
    expect(note).toHaveTextContent('Add your key in Settings, then ask again.');
  });

  it('offers Retry and calls it', () => {
    const retry = vi.fn();
    render(<ErrorNote what="The deck failed" why="the AI refused" next="Try again." onRetry={retry} />);
    fireEvent.click(screen.getByRole('button', { name: 'Retry' }));
    expect(retry).toHaveBeenCalledTimes(1);
  });

  it('hides Retry when there is nothing to send again', () => {
    render(<ErrorNote what="The list failed" why="the server was busy" next="Reload the page." />);
    expect(screen.queryByRole('button', { name: 'Retry' })).toBeNull();
  });

  it('copies the raw details and confirms in place', async () => {
    const writeText = vi.fn(async () => {});
    Object.defineProperty(window.navigator, 'clipboard', { configurable: true, value: { writeText } });
    render(
      <ErrorNote
        what="Your decks could not be read"
        why="the server was busy"
        next="Try again."
        details="the server was busy (HTTP 503)"
      />,
    );
    fireEvent.click(screen.getByRole('button', { name: 'Copy details' }));
    await waitFor(() => expect(writeText).toHaveBeenCalledWith('the server was busy (HTTP 503)'));
    expect(screen.getByRole('button', { name: 'Copied' })).toBeTruthy();
  });
});
