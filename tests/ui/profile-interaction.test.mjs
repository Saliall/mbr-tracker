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
test('posted blind choices come from archive and preserve old selected bounds; equal is inclusive',async()=>{
 const {validPostedBlindRange,postedChoices}=await import('../../src/blindFilter.ts');
 assert.deepEqual(postedChoices([120,20,40,20],'80'),['20','40','80','120']);
 assert.equal(validPostedBlindRange({bb_from:'40',bb_to:'40',level:'7'}),true);
 assert.equal(validPostedBlindRange({bb_from:'',bb_to:'40'}),true);
 assert.equal(validPostedBlindRange({bb_from:'60',bb_to:'40'}),false);
 assert.equal(validPostedBlindRange({bb_from:'20.5'}),false);
 assert.equal(validPostedBlindRange({level:'7'}),true);
});
test('blind defense keeps the same opener and sizing across responses but clears unrelated filters',async()=>{
 const {defaultView,selectCell,changeProfileScope}=await import('../../src/profileInteraction.ts');
 const local={opener:'BTN',sizing:'small',direct:true,depth:'mid10'};
 const fold={...defaultView,pinned:{stat:'Fold vs Steal',position:'BB'},local,holding:'AA'};
 const call=selectCell(fold,{stat:'Call vs Steal',position:'BB'});
 assert.deepEqual(call.local,local);
 assert.equal(call.holding,'');
 const deep=changeProfileScope(call,{depth:'mid20',position:'SB'});
 assert.equal(deep.pinned.position,'SB');
 assert.equal(deep.local.depth,undefined);
 assert.equal(local.depth,'mid10');
 assert.deepEqual(selectCell(deep,{stat:'RFI'}).local,{});
});
