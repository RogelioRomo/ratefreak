// @vitest-environment jsdom
import { fireEvent, render, screen } from '@testing-library/react';
import { useState } from 'react';
import { expect,it,vi } from 'vitest';
import { StarRating } from './star-rating';
function Control(){const [value,setValue]=useState<number|null>(null);return <StarRating value={value} onChange={setValue}/>;}
it('selects every half-star increment and fills five icons',()=>{render(<Control/>);expect(screen.getByRole('group',{name:'Your score'})).toBeVisible();for(let score=.5;score<=5;score+=.5){fireEvent.click(screen.getByRole('radio',{name:`${score} ${score===1?'star':'stars'}`}));expect(screen.getByRole('radio',{name:`${score} ${score===1?'star':'stars'}`})).toBeChecked();expect(screen.getByText(`${score.toFixed(1)} / 5`)).toBeVisible();}expect(document.querySelectorAll('[data-rating-star]')).toHaveLength(5);});
it('previews half stars without committing and restores the selected value',()=>{const onChange=vi.fn();render(<StarRating value={3.5} onChange={onChange}/>);const half=screen.getByRole('radio',{name:'4.5 stars'}).closest('label')!;fireEvent.pointerEnter(half,{pointerType:'mouse'});expect(screen.getByText('4.5 / 5')).toBeVisible();expect(onChange).not.toHaveBeenCalled();fireEvent.pointerLeave(screen.getByRole('group',{name:'Your score'}));expect(screen.getByText('3.5 / 5')).toBeVisible();});
it('supports saved zero and disables all choices during writes',()=>{render(<StarRating value={0} disabled onChange={vi.fn()}/>);expect(screen.queryByRole('radio',{name:'0 stars'})).not.toBeInTheDocument();for(const radio of screen.getAllByRole('radio'))expect(radio).toBeDisabled();expect(screen.getByText('0.0 / 5')).toBeVisible();});
it('adjusts by half a star without submitting the form',()=>{
 const submit=vi.fn(event=>event.preventDefault());render(<form onSubmit={submit}><Control/></form>);
 const increase=screen.getByRole('button',{name:'Increase rating by 0.5 stars'}), decrease=screen.getByRole('button',{name:'Decrease rating by 0.5 stars'});
 expect(decrease).toBeDisabled();fireEvent.click(increase);
 expect(screen.getByRole('radio',{name:'0.5 stars'})).toBeChecked();
 fireEvent.click(increase);expect(screen.getByRole('radio',{name:'1 star'})).toBeChecked();
 fireEvent.click(decrease);expect(screen.getByRole('radio',{name:'0.5 stars'})).toBeChecked();
 fireEvent.click(decrease);expect(screen.queryByRole('radio',{name:'0 stars'})).not.toBeInTheDocument();expect(decrease).toBeDisabled();
 expect(submit).not.toHaveBeenCalled();
});
it('caps touch adjustments at five stars and reflects direct radio selection',()=>{
 render(<Control/>);fireEvent.click(screen.getByRole('radio',{name:'4.5 stars'}));
 const increase=screen.getByRole('button',{name:'Increase rating by 0.5 stars'});fireEvent.click(increase);
 expect(screen.getByRole('radio',{name:'5 stars'})).toBeChecked();expect(increase).toBeDisabled();
 fireEvent.click(screen.getByRole('button',{name:'Decrease rating by 0.5 stars'}));
 expect(screen.getByRole('radio',{name:'4.5 stars'})).toBeChecked();expect(increase).toBeEnabled();
});
it('clears hover previews when stepping the selected score',()=>{
 render(<Control/>);fireEvent.click(screen.getByRole('radio',{name:'2 stars'}));
 fireEvent.pointerEnter(screen.getByRole('radio',{name:'4.5 stars'}).closest('label')!,{pointerType:'mouse'});
 fireEvent.click(screen.getByRole('button',{name:'Increase rating by 0.5 stars'}));
 expect(screen.getByText('2.5 / 5')).toBeVisible();expect(screen.getByRole('radio',{name:'2.5 stars'})).toBeChecked();
});
it('disables adjustment buttons while saving',()=>{
 const change=vi.fn();render(<StarRating value={3} disabled onChange={change}/>);
 for(const button of screen.getAllByRole('button')){expect(button).toBeDisabled();fireEvent.click(button);}
 expect(change).not.toHaveBeenCalled();
});
it('does not preview a different score on touch entry',()=>{
 const change=vi.fn();render(<StarRating value={2} onChange={change}/>);
 const enter=new Event('pointerover',{bubbles:true});Object.defineProperty(enter,'pointerType',{value:'touch'});
 fireEvent(screen.getByRole('radio',{name:'4.5 stars'}).closest('label')!,enter);
 expect(screen.getByText('2.0 / 5')).toBeVisible();expect(change).not.toHaveBeenCalled();
});
