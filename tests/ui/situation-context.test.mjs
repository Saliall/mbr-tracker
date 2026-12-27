import test from 'node:test';
import assert from 'node:assert/strict';
import {conditions,conflicts,scopeKey} from '../../src/comparisonModel.ts';
const check=(q,c,want)=>assert.deepEqual(conflicts(q,c),want);
test('intersection of all position predicates; SQL exact labels, HU semantic aliases only after intersection',()=>{
 const q={chosen:['CO','BTN']};
 check(q,{hero:'BB'},['hero']); check(q,{hero:'BTN'},[]);
 assert.match(conditions(q).hero,/CO/); assert.match(conditions(q).hero,/BTN/);
 check({popup_scope:{blind:true}},{hero:'CO'},['hero']);
 check({position:'SB',popup_scope:{position:'BTN'}},{},['hero']);
 check({seats:2,popup_scope:{position:'BTN/SB'}},{hero:'SB'},[]);
 check({seats:5,position:'BTN'},{hero:'SB'},['hero']);
 check({stat:'Steal'},{hero:'BB'},['hero']);
});
test('table seats count dealt-in; postflop heads-up is not a two-seat table',()=>{
 check({research:{table_players:3}},{players:'5'},['players']);
 check({seats:5,popup_scope:{seats:3}},{},['players']);
 check({research:{opponent:'BB'}},{players:'5'},['players']);
 check({research:{post_street:'turn',opponent:'BB'}},{players:'5'},[]);
 check({stage:'final'},{stage:'Final Table'},[]);
 check({stage:'rush'},{stage:'Final Table'},['stage']);
 check({stage:'final'},{format:'Cash NLHE'},['format']);
});
test('table effective stack: cap Hero by deepest opponent; incomplete roster is only a bound',()=>{
 const c={players:'3',hero:'BTN',stack:'40 BB',opponents:'SB 8 BB, BB 13 BB'};
 check({popup_scope:{depth:'mid10'}},c,[]);
 check({min_bb:20},c,['stack']);
 check({max_bb:13},c,['stack']); check({min_bb:13,max_bb:14},c,[]);
 check({max_bb:13},{...c,opponents:'SB 8 BB'},[]);
 check({min_bb:41},{...c,opponents:''},['stack']);
 check({min_bb:20,max_bb:15},{},['stack']);
 check({max_bb:0},{},['stack']);
});
test('stack selection is a union of (position, own stack band) cells, not a Cartesian product',()=>{
 const q={stack_filter:{spec:{basis:'hero',edges:[10,20]},cells:[{position:'BTN',band:0},{position:'CO',band:2}]}};
 check(q,{hero:'BTN',stack:'25 BB'},['stack']); check(q,{hero:'CO',stack:'25 BB'},[]);
 check(q,{hero:'BB',stack:'25 BB'},['hero']); check(q,{hero:'BTN',stack:'9 BB'},[]);
});
test('explicit prior and sole opponent; opaque notes, partial rosters and postflop filters are not prior evidence',()=>{
 const q={stat:'Fold vs open',popup_scope:{opener:'CO',sizing:'small',direct:true}};
 check(q,{previous:'BTN opens to 2 BB'},['previous']);
 check(q,{previous:'CO opens to 2.5 BB'},['sizes']);
 check(q,{previous:'CO opens to 2.25 BB'},[]);
 check(q,{previous:'CO opens to 3 BB',sizes:'Hero 3-bet 6 BB'},['sizes']);
 check(q,{previous:'Depending on opponent; check manually',sizes:'6 BB'},[]);
 check({stat:'RFI'},{previous:'BTN opens to 2 BB'},['previous']);
 check({stat:'Call vs open'},{previous:'unopened'},['previous']);
 check({research:{table_players:2,opponent:'BB'}},{players:'2',hero:'BB',opponents:'BTN/SB 10 BB'},['opponents']);
 check({research:{post_street:'flop',opponent:'BB'}},{players:'5',opponents:'CO 30 BB'},[]);
});
test('unrelated advanced filters and order of actions cannot share a stored confirmation',()=>{
 const q={stage:'rush',stat:'3bet',research:{line:{a:['x','y']}}};
 assert.notEqual(scopeKey(q),scopeKey({...q,research:{line:{a:['y','x']}}}));
 assert.notEqual(scopeKey(q),scopeKey({...q,buyin:1}));
});
