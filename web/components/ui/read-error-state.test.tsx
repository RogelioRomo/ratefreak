// @vitest-environment jsdom
import {render,screen} from '@testing-library/react';
import {expect,it,vi} from 'vitest';
import {ApiError} from '@/shared/api/api-error';
import {ReadErrorState} from './read-error-state';
it.each([
 [401,'Your session expired.',false],
 [403,'Content unavailable.',false],
 [429,'Too many requests.',true],
 [503,'Title unavailable.',true],
])('distinguishes read failure %s and only offers an appropriate retry', (status,title,retry) => {
 render(<ReadErrorState error={new ApiError(status)} title="Title unavailable." onRetry={vi.fn()} />);
 expect(screen.getByRole('alert')).toHaveTextContent(title);
 expect(!!screen.queryByRole('button',{name:'Retry'})).toBe(retry);
});
it('offers reconnection guidance for network failures',()=>{
 render(<ReadErrorState error={new TypeError('Failed to fetch')} title="Title unavailable." onRetry={vi.fn()} />);
 expect(screen.getByRole('alert')).toHaveTextContent('Check your connection');
});
