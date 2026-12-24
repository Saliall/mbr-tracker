import test from 'node:test';
import assert from 'node:assert/strict';
test('archive request reuses all query predicates and sort without sending action histories',async()=>{
 const {replayPageRequest}=await import('../../src/replaySelection.ts');
 const query={stage:'final',stat:'RFI',stat_outcome:'missed',search:'BTN',descending:false,sort:'net',chips:false,offset:300,research:{holding:['AA']},compact_history:true};
 assert.deepEqual(replayPageRequest({query,index:307,count:500},400),{...query,compact_history:false,offset:400});
 assert.equal(query.offset,300);
 assert.equal(query.compact_history,true);
});
test('ordered and ranked review selections retain exact moments',async()=>{
 const {reviewRows,orderedSelection,pageOffsets}=await import('../../src/replaySelection.ts');
 const source=[{id:'BR8',action_index:11,street:'flop'},{id:'BR8',action_index:18,street:'turn'},{id:'BR3',action_index:7,street:'preflop'}];
 const rows=reviewRows(source);
 const chosen=orderedSelection(rows,1);
 assert.equal(chosen.count,3);
 assert.deepEqual(chosen.rows[1],{id:'BR8',stage:'final',moment:{action:18,street:'turn'}});
 assert.deepEqual(pageOffsets(101,179,500,50),[100,150,500]);
});
