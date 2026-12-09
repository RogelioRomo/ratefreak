// @vitest-environment jsdom
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { expect, it, vi } from 'vitest';
import { PwaContext } from './pwa-context';
import { PageRefresh } from './page-refresh';
import { pageRefreshEvent } from '../events/page-refresh';
const refresh = vi.hoisted(() => vi.fn());
vi.mock('next/navigation', () => ({ useRouter: () => ({ refresh }) }));
function setup(installed = true) {
  refresh.mockClear();
  const client = new QueryClient();
  const invalidate = vi.spyOn(client, 'invalidateQueries');
  render(<QueryClientProvider client={client}><PwaContext.Provider value={{ installed, canPrompt: false, installing: false, install: async () => {} }}><PageRefresh /><p>Page content</p><input aria-label="Draft" defaultValue="Unsaved" /></PwaContext.Provider></QueryClientProvider>);
  return invalidate;
}
it('offers refresh only in the installed app', () => {
  setup(false); pull(); expect(screen.queryByRole('status')).toBeNull();
});
it('refreshes cached page data while preserving the form draft', async () => {
  const invalidate = setup(); const reset = vi.fn(); window.addEventListener(pageRefreshEvent, reset, { once: true }); pull(); fireEvent.touchEnd(screen.getByText('Page content'));
  await waitFor(() => expect(invalidate).toHaveBeenCalledTimes(1));
  expect(reset).toHaveBeenCalledTimes(1); expect(refresh).toHaveBeenCalledTimes(1); expect(screen.getByLabelText('Draft')).toHaveValue('Unsaved');
});
it('requires a deliberate pull and ignores cancelled gestures', async () => {
  const invalidate = setup(), content = screen.getByText('Page content');
  fireEvent.touchStart(content, { touches: [{ clientX: 0, clientY: 0 }] });
  fireEvent.touchMove(content, { touches: [{ clientX: 0, clientY: 50 }] });
  fireEvent.touchEnd(content); expect(invalidate).not.toHaveBeenCalled();
  fireEvent.touchStart(content, { touches: [{ clientX: 0, clientY: 0 }] });
  fireEvent.touchMove(content, { touches: [{ clientX: 0, clientY: 160 }] });
  expect(screen.getByRole('status')).toHaveTextContent('Release to refresh');
  fireEvent.touchCancel(content); fireEvent.touchEnd(content); expect(invalidate).not.toHaveBeenCalled();
  fireEvent.touchStart(content, { touches: [{ clientX: 0, clientY: 0 }] });
  fireEvent.touchMove(content, { touches: [{ clientX: 0, clientY: 160 }] });
  fireEvent.touchEnd(content); await waitFor(() => expect(invalidate).toHaveBeenCalledTimes(1));
});

function pull() {
  const content = screen.getByText('Page content');
  fireEvent.touchStart(content, { touches: [{ clientX: 0, clientY: 0 }] });
  fireEvent.touchMove(content, { touches: [{ clientX: 0, clientY: 160 }] });
}
it('shows an icon only during pulling and refreshing, then hides it', async () => {
  const invalidate = setup();
  let finish!: () => void;
  invalidate.mockImplementationOnce(() => new Promise<void>(resolve => { finish = resolve; }));
  expect(screen.queryByRole('status')).toBeNull();
  expect(screen.queryByRole('button')).toBeNull();
  pull();
  expect(screen.getByRole('status').querySelector('svg')).toBeInTheDocument();
  fireEvent.touchEnd(screen.getByText('Page content'));
  expect(screen.getByRole('status')).toHaveTextContent('Refreshing…');
  expect(screen.getByRole('status').querySelector('svg')?.parentElement?.className).toContain('refreshing');
  finish();
  await waitFor(() => expect(screen.queryByRole('status')).toBeNull());
});
