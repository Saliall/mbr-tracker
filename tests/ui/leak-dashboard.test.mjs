import {test} from 'node:test';
import assert from 'node:assert/strict';
import {pinnedPage, leakSeries, sparkSeries} from '../../src/leakDashboard.ts';

const goal = (id,stage,pinned=true,archived_at=null) => ({id,source:{query:{stage}},pinned,archived_at});
test('filter by stage before paging; archive and unpinned excluded', () => {
  const goals = [goal('f1','final'),goal('f2','final'),goal('f3','final'),goal('f4','final'),
    goal('r1','rush'),goal('r2','rush'),goal('r3','rush',false),goal('r4','rush',true,'date')];
  assert.deepEqual(pinnedPage(goals,'rush',0).rows.map(g=>g.id),['r1','r2']);
  assert.deepEqual(pinnedPage(goals,'final',0).rows.map(g=>g.id),['f1','f2','f3','f4']);
  assert.equal(pinnedPage(goals,'rush',0).total,2);
  assert.equal(pinnedPage(goals,'unknown',0).total,0);
  assert.equal(pinnedPage(goals,'rush',8).offset,0);
  assert.equal(goals.length,8);
});
const p=(date,hits,opps)=>({date,hits,opps,value:opps?100*hits/opps:null});
test('no fabricated spark: no opportunities, one observed interval, then true zero', () => {
  assert.deepEqual(sparkSeries([]),[]);
  assert.deepEqual(sparkSeries([p('2026/01/01',0,0),p('2026/01/02',1,1)]),[]);
  const a=sparkSeries([p('2026/01/01',0,2),p('2026/01/02',1,3)]);
  assert.deepEqual(a.map(x=>x.v),[0,20]);
  assert.equal(a[1].join,true);
});
test('weighted cumulative points, no line over an absent day or missing opportunities', () => {
  const a=[p('2026/01/01',1,1),p('2026/01/02',0,0),p('2026/01/03',0,3),p('2026/01/05',1,1)];
  assert.deepEqual(leakSeries(a,true).map(x=>x.v),[100,null,25,40]);
  assert.deepEqual(leakSeries(a,false).map(x=>x.v),[100,null,0,100]);
  assert.deepEqual(sparkSeries(a).map(x=>[x.v,x.join]),[[100,false],[25,false],[40,false]]);
});
