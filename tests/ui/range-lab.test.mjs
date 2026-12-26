import test from 'node:test';
import assert from 'node:assert/strict';
import {labSnapshot} from '../../src/rangeLabSnapshot.ts';
test('selected frame does not leak later cards or results',()=>{
 const player={stack:100,bet:5,folded:false,all_in:false};
 const first={street:'flop',action_count:3,pot:20,board:['As','2d','3c'],hero_cards:['Kc','Kh'],players:{Hero:player,V:player},event:{kind:'street',player:null,amount:null}};
 const result=labSnapshot({seats:[{name:'Hero',position:'BTN'},{name:'V',position:'BB'}],frames:[first,{...first,street:'river',board:[...first.board,'8d','9h'],shown_cards:{V:['7s','7h']},event:{kind:'show',player:'V',amount:null}}]},0);
 assert.deepEqual(result.board,first.board); assert.equal(result.actions.length,1); assert.equal(result.pot,20);
 assert(!JSON.stringify(result).includes('7s'));assert(!JSON.stringify(result).includes('9h'));
});
