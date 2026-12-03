// @vitest-environment jsdom
import { fireEvent, render, screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import { LoadingState } from './loading-state';
import { RefreshStatus } from './refresh-status';
import { MissingState } from './missing-state';
import NotFound from '@/app/not-found';
import PageError from '@/app/error';
it.each(['catalog','discovery','detail','library','list','feed','profile','history','recent'] as const)('announces loading once and hides noninteractive %s skeleton decoration', layout => {
  const {container} = render(<LoadingState label="Loading catalog…" layout={layout} />);
  expect(screen.getAllByRole('status')).toHaveLength(1);
  expect(screen.getByRole('status')).toHaveTextContent('Loading catalog…');
  const region = container.querySelector('[aria-busy="true"]');
  expect(region).toBeInTheDocument();
  expect(region).not.toContainElement(screen.getByRole('status'));
  expect(region?.querySelector('[aria-hidden="true"]')).toBeInTheDocument();
  expect(container.querySelector('a,button,input,select,textarea')).toBeNull();
});
it('only announces an active background read', () => {
  const view = render(<RefreshStatus active={false} />);
  expect(screen.queryByRole('status')).toBeNull();
  view.rerender(<RefreshStatus active label="Refreshing catalog…" />);
  expect(screen.getByRole('status')).toHaveTextContent('Refreshing catalog…');
});
it('gives missing content contextual recovery without a misleading retry', () => {
  render(<MissingState title="Title not found." description="This title is no longer available." href="/catalog" linkLabel="Browse the catalog" />);
  expect(screen.getByRole('heading', {level:1})).toHaveTextContent('Title not found.');
  expect(screen.getByRole('link')).toHaveAttribute('href', '/catalog');
  expect(screen.queryByRole('button')).toBeNull();
});
it('provides unknown-route recovery within the existing shell', () => {
  const {container} = render(<NotFound />);
  expect(screen.getByRole('heading', {level:1})).toHaveTextContent('Page not found.');
  expect(screen.getByRole('link', {name:'Go home'})).toHaveAttribute('href','/');
  expect(screen.getByRole('link', {name:'Browse the catalog'})).toHaveAttribute('href','/catalog');
  expect(container.querySelector('main,nav')).toBeNull();
});
it('retries rendering deliberately without exposing an exception', () => {
  const reset=vi.fn();
  render(<PageError error={new Error('private exception')} reset={reset} />);
  expect(screen.getByRole('alert')).toHaveTextContent('This page couldn’t load.');
  expect(screen.queryByText('private exception')).toBeNull();
  fireEvent.click(screen.getByRole('button',{name:'Retry'}));
  expect(reset).toHaveBeenCalledOnce();
});
