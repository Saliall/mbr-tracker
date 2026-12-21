import test from 'node:test';
import assert from 'node:assert/strict';
test('exact cell scope intersects global and profile filters; holding and missed preserve it',async()=>{
 const {cellRequest,historyRequest}=await import('../../src/profileInteraction.ts');
 const base={stage:'final',position:'BTN',chosen:['BTN'],min_bb:'10',profile_depth:'mid10',research:{holding:['AA','AKs']},popup_scope:{pot:'single'}};
 const matrix=cellRequest(base,{stat:'RFI',position:'BTN'},{depth:'mid10',relative:'ip',street:'flop'});
 assert.deepEqual(matrix,{...base,stat:'RFI',popup_scope:{pot:'single',depth:'mid10',relative:'ip',street:'flop',position:'BTN'}});
 const hands=historyRequest(matrix,'AA','missed',100);
 assert.deepEqual(hands,{...matrix,popup_scope:{...matrix.popup_scope,holding:'AA'},page:true,compact_history:true,stat_outcome:'missed',offset:100});
 assert.equal(base.popup_scope.holding,undefined);
 assert.equal(historyRequest(cellRequest(base,{stat:'@sample'},{}),'AA','hits',0).stat,undefined);
});
test('floating bounds never place header or resize grip outside laptop viewport',async()=>{
 const {clampWindow}=await import('../../src/profileInteraction.ts');
 assert.deepEqual(clampWindow({x:1200,y:-35,w:1400,h:1200},870,438),{x:6,y:6,w:858,h:426});
 assert.deepEqual(clampWindow({x:120,y:25,w:760,h:420},1366,768),{x:120,y:25,w:760,h:420});
});
