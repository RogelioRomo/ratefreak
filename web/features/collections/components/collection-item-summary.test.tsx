// @vitest-environment jsdom
import { render, screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import { CollectionItemSummary } from './collection-item-summary';
const state = vi.hoisted(() => ({ data: { average: 4.5 as number | null, count: 8 }, isError: false }));
vi.mock('@/features/personal/hooks/use-personal', () => ({ useAggregate: () => state }));
const item = { id: 'entry', mediaItemId: 'title', position: 3, createdAt: '', updatedAt: '', media: { id: 'title', title: 'A long title', type: 'movie' as const, imageReference: null, releaseDate: null } };
it('shows artwork, the position number and the community score', () => {
  render(<CollectionItemSummary item={item} />);
  expect(screen.getByLabelText('Position 3')).toHaveTextContent(/^3$/);
  expect(screen.getByRole('img', { name: 'Community rating: 4.5 / 5' })).toBeVisible();
  expect(screen.getByRole('link', { name: 'A long title' })).toHaveAttribute('href', '/catalog/title');
  expect(screen.getByText('Artwork unavailable')).toBeInTheDocument();
});
it('distinguishes an unrated title from a zero score', () => {
  state.data = { average: null, count: 0 };
  render(<CollectionItemSummary item={item} />);
  expect(screen.getByText('No community ratings yet.')).toBeVisible();
});
