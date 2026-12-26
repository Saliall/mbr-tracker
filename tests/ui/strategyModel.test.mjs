import test from 'node:test';
import assert from 'node:assert/strict';
import {UNIT,units,applyMix,applyAction,fillRest,importAction,aggregate,classMix} from '../../src/strategyModel.ts';
const actions=[{id:'raise',name:'Raise',color:'#f00fff'},{id:'call',name:'Call',color:'#00ff00'},{id:'fold',name:'Fold',color:'#555555'}];
const empty={version:1,actions,combos:{},notes:'',context:{}};
test('exact mixed frequencies, remainder, explicit Fold distinct from draft',()=>{
 const a=applyMix(empty,['AcAd','AcAh'],{raise:units('50'),call:units('30')});
 assert.equal(a.combos.AcAd.raise,UNIT/2);
 assert.equal(aggregate(a).unknown,1326*UNIT-1.6*UNIT);
 const b=fillRest(a,['AcAd'],'fold');assert.equal(b.combos.AcAd.fold,UNIT/5);
 assert.equal(b.combos.AcAh.fold,undefined);
 assert.throws(()=>applyAction(b,['AcAd'],'raise',UNIT,'set'),/100/);
 assert.equal(applyAction(b,['AcAd'],'raise',UNIT,'replace').combos.AcAd.call,undefined);
 assert.equal(empty.combos.AcAd,undefined);
 assert.equal(units('33.123456'),33123456);assert.throws(()=>units('33.1234567'));
});
test('physical combination aggregation and suit exception',()=>{
 const ak=['KcAc','KdAd','KhAh','KsAs'];
 const mix=applyMix(empty,ak,{raise:UNIT/2,call:UNIT/2});
 const v=applyMix(mix,[ak[0]],{raise:UNIT});
 assert.equal(classMix(v,ak).raise,62500000);
 assert.equal(aggregate(v).mass.raise,250000000);
 assert.equal(aggregate(v).full,4);
});
test('import conflicts are explicit, rejected atomically or replaced by consent',()=>{
 const a=applyMix(empty,['AcAd'],{raise:UNIT});
 const r=importAction(a,'call',{AcAd:UNIT/2,AcAh:UNIT},false);
 assert.deepEqual(r.conflicts,['AcAd']);assert.equal(r.strategy,a);
 const b=importAction(a,'call',{AcAd:UNIT/2,AcAh:UNIT},true).strategy;
 assert.deepEqual(b.combos.AcAd,{call:UNIT/2});
 assert.equal(b.combos.AcAh.call,UNIT);
});
