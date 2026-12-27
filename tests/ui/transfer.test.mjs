import test from 'node:test';
import assert from 'node:assert/strict';
import {actionRange} from '../../src/trainerModel.ts';
import {rangePercent} from '../../src/rangeLabUI.ts';

// Independent expected spellings are basis-10 integer digits, not floating arithmetic.
const decimalPct=u=>{
 const integer=Math.floor(u/1_000_000),rest=String(u%1_000_000).padStart(6,'0').replace(/0+$/,'');
 return String(integer)+(rest?'.'+rest:'');
};
test('physical action export and paint retain all representable micro-percent source units',()=>{
 const deck=[...'23456789TJQKA'].flatMap(r=>[...'cdhs'].map(s=>r+s));
 const combos={},expected=[];
 let i=0;
 for(const [a,card] of deck.entries())for(const other of deck.slice(a+1)){
   const hand=card+other,units=[0,1,100000000,99999999,29000000,55123456][i]??i*971279%100000001;
   if(units){combos[hand]={bet:units};expected.push(hand+':'+decimalPct(units));}
   else combos[hand]={fold:100000000};
   assert.equal(rangePercent(Number(decimalPct(units))/100),decimalPct(units));
   i++;
 }
 assert.equal(i,1326);
 assert.deepEqual(actionRange({combos},'bet').split(','),expected);
 // An unrepresentable source weight retains the existing edit-path precision.
 const other=.123456789/100;
 assert.equal(Number(rangePercent(other))/100,other);
 assert.notEqual(rangePercent(other),'0.123457');
});
