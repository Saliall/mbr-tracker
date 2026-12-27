import test from 'node:test';
import assert from 'node:assert/strict';
import {rangeStructure} from '../../src/feltarc/rangeStructure.ts';
test('composition preserves partial suit weights and removes only blocked mass',()=>{
  const cells={KK:{original:6,available:3},AKs:{original:2.5,available:1.75},AQo:{original:4,available:0}};
  const base=rangeStructure(cells,false), eff=rangeStructure(cells,true);
  assert.deepEqual(base.families,[6,2.5,4]);
  assert.deepEqual(eff.families,[3,1.75,0]);
  assert.equal(base.byRank[0].n,6.5);
  assert.equal(eff.byRank[0].n,1.75);
  assert.equal(eff.byRank.reduce((a,b)=>a+b.n,0),eff.available);
  assert.equal(base.source,12.5);
});
