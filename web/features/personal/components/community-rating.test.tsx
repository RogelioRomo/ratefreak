// @vitest-environment jsdom
import { render, screen } from '@testing-library/react';
import { expect,it } from 'vitest';
import { CommunityRating } from './community-rating';
it.each([4.7,4.8,4.25,0,5])('renders a compact community average of %s',(average)=>{render(<CommunityRating aggregate={{average,count:10}}/>);expect(screen.getByRole('img',{name:`Community rating: ${average.toFixed(1)} / 5`})).toBeVisible();expect(screen.getByText('10 ratings')).toBeVisible();expect(screen.queryByRole('radio')).toBeNull();});
it('distinguishes no ratings from a zero-star average',()=>{render(<CommunityRating aggregate={{average:null,count:0}}/>);expect(screen.getByText('No ratings yet.')).toBeVisible();expect(screen.queryByRole('img')).toBeNull();});
it('keeps singular rating count',()=>{render(<CommunityRating aggregate={{average:3.5,count:1}}/>);expect(screen.getByText('1 rating')).toBeVisible();});
