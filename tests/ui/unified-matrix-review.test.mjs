import test from "node:test";
import assert from "node:assert/strict";
import {compare} from "../../src/comparisonModel.ts";
import {displayCell} from "../../src/comparisonCell.ts";

// Generate un-ordered card pairs and explicit observations, not the production class model.
const U=100_000_000, ranks="23456789TJQKA", suits="cdhs";
const deck=[...ranks].flatMap(r=>[...suits].map(s=>r+s));
const classes=new Map(), deals=[], physical={}, combos={}, defined=new Map();
for (const [j,b] of deck.entries()) for (let i=0;i<j;i++) {
 const a=deck[i], key=a+b, h=b[0]+a[0]+(b[0]===a[0]?"":a[1]===b[1]?"s":"o");
 const keys=classes.get(h)||[];keys.push(key);classes.set(h,keys);
 const w=(37*i+17*j)%101, part=(i+2*j)%5, half=Math.floor(w/2);
 if(part!==0) combos[key]={raise:half*1e6,jam:(w-half)*1e6,fold:part===1?(100-w)*1e6-1:(100-w)*1e6};
 if(part===1 && combos[key].fold<0) {combos[key].fold=0;combos[key].jam--;}
 if(part>=2) defined.set(key,w);
 for(let count=0;count<(7*i+11*j)%9;count++) {
   const hit=(count+i+j)%3===0;
   deals.push({key,hit});const c=physical[key]??=[0,0];c[0]+= +hit;c[1]++;
 }
}
const near=(x,y)=>y===null?assert.equal(x,null):assert.ok(Number.isFinite(x)&&Math.abs(x-y)<1e-12,`${x} != ${y}`);
test("1326 unordered physical combinations; enumerated per-deal oracle for 169 classes and overall",()=>{
 assert.equal(classes.size,169);
 assert.equal(defined.size+Object.keys(combos).filter(x=>!defined.has(x)).length,Object.keys(combos).length);
 const all=[...classes.values()].flat();assert.equal(new Set(all).size,1326);
 for(const [h,keys] of [...classes,["all",all]]){
  if(h!=="all") assert.equal(keys.length,h.length===2?6:h.endsWith("s")?4:12);
  const scope=new Set(keys),raw=deals.filter(d=>scope.has(d.key)),match=raw.filter(d=>defined.has(d.key));
  const hits=raw.filter(d=>d.hit).length, ok=match.filter(d=>d.hit).length;
  const target=match.length?match.reduce((t,d)=>t+defined.get(d.key),0)/(100*match.length):null;
  const full=keys.every(k=>defined.has(k))?keys.reduce((t,k)=>t+defined.get(k),0)/(100*keys.length):null;
  const c=compare([...keys].reverse(),physical,{combos},["jam","raise","jam"]);
  assert.deepEqual([c.n,c.hits,c.covered,c.matchedHits,c.defined],[raw.length,hits,match.length,ok,keys.filter(k=>defined.has(k)).length]);
  near(c.actual,raw.length?hits/raw.length:null);near(c.target,target);near(c.full,full);
  near(c.delta,match.length?ok/match.length-target:null);
 }
});
test("raw vs matched is an explicit choice, never substituted when the cohort is empty",()=>{
 const c=compare(["x","y"],{x:[1,1],y:[8,9]},{combos:{x:{raise:1}}},["raise"]);
 assert.deepEqual(displayCell(c,"actual",true),{hits:0,n:0,reference:null,value:null});
 assert.deepEqual(displayCell(c,"actual",false),{hits:9,n:10,reference:null,value:.9});
});
test("separates missing, zero, weighted mixtures, uniform reference only, sample threshold",()=>{
 for(const opportunities of [1,29,30,31]){
  const c=compare(["x"],{x:[0,opportunities]},{combos:{x:{fold:U}}},["raise"]);
  assert.equal(displayCell(c,"actual",true).value,0);assert.equal(c.small,opportunities<30);
  assert.equal(displayCell(c,"target",true).value,0);assert.equal(c.delta,0);
 }
 const s={combos:{x:{raise:U},y:{fold:U}}};
 const unobserved=compare(["x","y"],{},s,["raise"]);
 assert.equal(displayCell(unobserved,"target",true).value,.5);
 assert.equal(displayCell(unobserved,"actual",true).value,null);assert.equal(unobserved.delta,null);
 const covered=compare(["x","y"],{x:[1,1],y:[1,9]},s,["raise"]);
 assert.equal(covered.target,.1);assert.equal(covered.actual,.2);assert.equal(covered.full,.5);
});
