import test from "node:test";
import assert from "node:assert/strict";
import {scopeKey,conditions,conflicts,compare,supported} from "../../src/comparisonModel.ts";
import {UNIT as U} from "../../src/strategyModel.ts";
const q={stat:"RFI",stage:"rush",popup_scope:{position:"BTN",depth:"mid10",seats:"5"}};
test("manual scopes include all effective conditions and preserve nested filters",()=>{
 assert.equal(scopeKey(q),scopeKey({stage:"rush",stat:"RFI",popup_scope:{depth:"mid10",seats:"5",position:"BTN"}}));
 for(const k of ["position","depth","seats","opener","direct","sizing","aggressor"])assert.notEqual(scopeKey(q),scopeKey({...q,popup_scope:{...q.popup_scope,[k]:"other"}}));
 assert.notEqual(scopeKey(q),scopeKey({...q,research:{a:1}}));
 assert.deepEqual(conflicts(q,{hero:"BB",players:"4",stage:"Final",stack:"20 BB",opponents:"UTG 25 BB, CO 25 BB, BTN 25 BB"}),["hero","stage","players","stack"]);
 assert.deepEqual(conflicts(q,{stack:"10 BB"}),[]);
 assert.deepEqual(conflicts(q,{}),[]);
 assert.equal(conditions({...q,min_bb:"12"}).low,12);
 assert(!supported.has("VPIP")&&!supported.has("PFR")&&!supported.has("Flop cbet"));
});
const s={combos:{a:{fold:U},b:{raise:U*.5,jam:U*.25,fold:U*.25},c:{raise:1}}};
const ids=["raise","jam"];
test("same physical opportunities for target and actual; no zero imputation",()=>{
 const m=compare(["a","b","c"],{a:[0,30],b:[2,10],c:[10,10]},s,ids);
 assert.equal(m.matchedHits,2);assert.equal(m.hits,12);assert.equal(m.n,50);assert.equal(m.covered,40);
 assert.equal(m.target,7.5/40);assert.equal(m.delta,2/40-7.5/40);assert.equal(m.full,null);
 assert(!m.small);
});
test("zero, unseen, incomplete and small samples are separate",()=>{
 const zero=compare(["a"],{a:[0,1]},s,ids);
 assert.equal(zero.actual,0);assert.equal(zero.target,0);assert(zero.small);
 const unseen=compare(["a","b"],{},s,ids);
 assert.equal(unseen.actual,null);assert.equal(unseen.target,null);assert.equal(unseen.full,.375);
 assert.equal(compare(["c"],{c:[0,30]},s,ids).delta,null);
 assert.equal(compare(["a"],{a:[0,30]},s,[]).delta,null);
});
