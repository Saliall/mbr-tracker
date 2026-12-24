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

test('profile search matches a localized name or family and ignores bet notation punctuation',async()=>{
 const {matchesStat}=await import('../../src/profileNavigation.ts');
 assert.ok(matchesStat('3-bet','Responses and re-raises','3bet','3-бет'));
 assert.ok(matchesStat('контбет флоп','Флоп','Flop cbet','Контбет'));
 assert.ok(matchesStat('','Flop','Flop cbet'));
 assert.ok(!matchesStat('ри вер','Flop','Flop cbet'));
});
test('one matrix tab stop supports bounded 13 by 13 keyboard navigation',async()=>{
 const {matrixTarget}=await import('../../src/profileNavigation.ts');
 assert.equal(matrixTarget('ArrowLeft',13),13);assert.equal(matrixTarget('ArrowDown',0),13);
 assert.equal(matrixTarget('ArrowRight',12),12);assert.equal(matrixTarget('ArrowUp',15),2);
 assert.equal(matrixTarget('Home',25),13);assert.equal(matrixTarget('End',25),25);
 assert.equal(matrixTarget('End',10,true),168);assert.equal(matrixTarget('ArrowDown',168),168);
 assert.equal(matrixTarget('Enter',0),undefined);
});
test('scope badges reflect the actual data source, not dormant global hand filters',async()=>{
 const {workspaceScope}=await import('../../src/profileNavigation.ts');
 const filters={position:'BTN',date_from:'2026-03-01',buyin:'0.25',date_to:'',bb_from:'100'};
 const old=JSON.stringify(filters);
 for(const name of ['Tournaments','Rush → Final']){const s=workspaceScope(name,filters,2);assert.equal(s.count,2);assert.deepEqual(s.fields,[['date_from','2026-03-01'],['buyin','0.25']]);}
 for(const own of ['Leak Tracker','Sessions','Settings','Decision Analysis'])assert.equal(workspaceScope(own,filters,2).count,0);
 assert.equal(workspaceScope('Player Profile',filters,2).count,6);assert.equal(JSON.stringify(filters),old);
});
test('hover card reserves room without ever covering the statistic being clicked',async()=>{
 const {previewAnchor}=await import('../../src/profileNavigation.ts');
 const middle={left:673,right:763,top:241,bottom:257};
 for(const width of [1028,1280,1366]){
  const {style,side}=previewAnchor(middle,width,768);
  assert.ok(side==='left' ? width-style.right<=middle.left : style.left>=middle.right);
  assert.ok(style.maxWidth>=280);assert.ok(style.top+style.maxHeight<=768);
 }
 const {side,style}=previewAnchor({left:140,right:240,top:100,bottom:120},375,600);
 assert.equal(side,'vertical');assert.ok(style.top>120);
});

test('hovered statistics cannot cover the pinned matrix at laptop and stacked widths',async()=>{
 const {previewAnchor}=await import('../../src/profileNavigation.ts');
 for(const [w,h,panel,s] of [[1366,768,{left:720,top:150},{left:317,right:362,top:250,bottom:275}],[1028,704,{left:490,top:100},{left:400,right:435,top:210,bottom:235}],[680,768,{left:6,top:520},{left:200,right:260,top:401,bottom:420}]]){
  const {style}=previewAnchor(s,w,h,panel);
  const maxRight=style.right==null?style.left+style.maxWidth:w-style.right;
  const maxBottom=style.bottom==null?style.top+style.maxHeight:h-style.bottom;
  assert.ok(maxRight<=panel.left||maxBottom<=panel.top);
 }
});

test('return from decision analysis: exact row retains its filtered neighbors; a manually looked-up ID never inherits that cursor',async()=>{
 const {replaySelectionAt}=await import('../../src/profileNavigation.ts');
 const selection={query:{stage:'rush',chosen:['BTN'],stat:'RFI',stat_outcome:'missed',offset:100},index:101,count:203};
 const opened={id:'BR10001',selection};
 assert.strictEqual(replaySelectionAt(opened,'BR10001'),selection);
 assert.equal(replaySelectionAt(opened,'BR10002'),undefined);
 assert.equal(replaySelectionAt({id:'BR10002'},'BR10002'),undefined);
});
