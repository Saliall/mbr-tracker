// Node 22.18+ or 24, native TS strip. Exercise the reducer used by the live popup.
import assert from 'node:assert/strict';
import {mergeResults} from '../../src/popupTotals.ts';
const row=(value,n)=>({hands:n,net:value,bb100:null,evbb100:null,showdown:value,showdown_hands:n,non_showdown:null,non_showdown_hands:0,unknown:null,unknown_hands:0});
assert.equal(mergeResults([row(0,2),row(null,1)]).showdown,null); // missing for one nonempty group
assert.equal(mergeResults([row(0,2),row(null,0)]).showdown,0); // legitimately empty group
assert.equal(mergeResults([row(11,2),row(-8,1)]).showdown,3);
assert.equal(mergeResults([row(null,0),row(null,0)]).showdown,null);
