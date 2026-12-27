import test from "node:test";
import assert from "node:assert/strict";
import {makePool,deal,grade,rollText,frequencies,misses,foldFilter,snapshotConfig,randomBelow} from "../../src/trainerModel.ts";

// Independently specified masses of physical events; no simulated goodness-of-fit claim.
const U=100_000_000;
const spot={actions:[{id:"f",name:"Fold"},{id:"x",name:"Check"},{id:"r",name:"Raise"}]};
const model={AKs:["KcAc","KdAd","KhAh","KsAs"],AA:["AcAd","AcAh"]};
const a={...spot,combos:{KcAc:{x:U},KdAd:{f:U},KhAh:{f:1,r:U-1},KsAs:{r:U-1},AcAd:{r:U}}};
const b={...spot,combos:{KdAd:{x:U}}};
const cfg={weights:{a:1,b:3},hands:["AKs"],folds:{},skipFolds:true};
test("equiprobable physical atoms give 1/8, 1/8, 3/4, respecting suit exceptions",()=>{
 const pools=[makePool("a",a,model,cfg),makePool("b",b,model,cfg)];
 const histogram={};
 for(let spotTicket=0;spotTicket<4;spotTicket++)for(let fairCoin=0;fairCoin<2;fairCoin++){
   const choices=[spotTicket,fairCoin,73];let at=0;
   const q=deal(pools,true,size=>choices[at++]%size);
   assert.equal(q.roll,73); const k=q.id+":"+q.combo;histogram[k]=(histogram[k]??0)+1;
 }
 assert.deepEqual(histogram,{"a:KcAc":1,"a:KhAh":1,"b:KdAd":6});
});
test("saved fold selection, inferred fold, explicit none, obsolete target and filter off differ",()=>{
 assert.equal(foldFilter("a",a,cfg).id,"f");
 const saved=snapshotConfig(cfg,{a,b}), renamed={...a,actions:[{id:"f",name:"Muck"},{id:"x",name:"Check"},{id:"r",name:"Raise"}]};
 assert.deepEqual(saved.folds,{a:"f",b:"f"});
 assert.equal(foldFilter("a",renamed,saved).id,"f");
 assert.deepEqual(cfg.folds,{});
 assert.equal(snapshotConfig({...cfg,folds:{a:""}},{a,b}).folds.a,"");
 const select=id=>({...cfg,folds:{a:id}});
 assert.equal(makePool("a",a,model,select("")).rows.length,3);
 assert.deepEqual(makePool("a",a,model,select("x")).rows.map(x=>x.combo),["KdAd","KhAh"]);
 assert.equal(makePool("a",a,model,select("deleted")).rows.length,0);
 assert.equal(makePool("a",a,model,{...select("deleted"),skipFolds:false}).rows.length,3);
});
test("32-bit rejection at exact boundary for the integer counts used to deal",()=>{
 for(const [n,acceptedThrough] of [[3,4294967294],[7,4294967291],[100000000,4199999999],[4294967296,4294967295]]){
   assert.equal(randomBelow(n,()=>acceptedThrough),n-1);
   if(acceptedThrough<4294967295){
     const words=[acceptedThrough+1,4294967295,n-1];let calls=0;
     assert.equal(randomBelow(n,()=>words[calls++]),n-1);assert.equal(calls,3);
   }
   for(const v of [0,1,n-1])assert.equal(randomBelow(n,()=>v),v);
 }
});
test("mixed RNG and feedback: literal interval endpoints, 1 micro-point, and exact retry snapshot",()=>{
 const ordered={actions:[{id:"x",name:"Check"},{id:"f",name:"Fold"},{id:"r",name:"Raise"},{id:"unused"}]};
 const base={id:"a",hand:"AKs",combo:"KhAh",mix:{r:72999999,f:1,x:27000000}};
 const cases=[[0,"x"],[26999999,"x"],[27000000,"f"],[27000001,"r"],[27000002,"r"],[99999999,"r"]];
 const failures=[];
 for(const [roll,correct] of cases){
   for(const choice of ["r","f","x","unused"]){
     const answer={...base,roll,choice}, g=grade(ordered,answer);
     assert.equal(g.matched,choice===correct);assert.equal(g.allowed,choice!=="unused");
     const label=Math.round(Number(rollText(ordered,answer))*1e6);
     assert.equal(label<27000000?"x":label===27000000?"f":"r",correct);
     if(choice!==correct)failures.push(answer);
   }
 }
 const session={spots:{a:ordered},answers:[{...base,choice:"x",roll:null},...failures]};
 assert.deepEqual(misses(session),failures.map(({choice,...rest})=>rest));
 assert.equal(grade(ordered,{...base,roll:null,choice:"f"}).miss,false);
});
test("calibration is conditional on actual mixed cases, not classes or pure decisions",()=>{
 const q={id:"a",roll:null,combo:"KhAh",hand:"AKs",choice:"r"};
 const rows=frequencies(spot,[{...q,mix:{r:90e6,f:10e6}},{...q,mix:{r:10e6,f:90e6}},
    {...q,choice:"x",mix:{r:10e6,x:90e6}},{...q,mix:{r:U}}]);
 for(const [id,count,target] of [["f",0,1],["x",1,.9],["r",2,1.1]]){
    const row=rows.find(x=>x.action.id===id);assert.equal(row.n,3);
    assert.equal(row.count,count);assert.ok(Math.abs(row.target-target)<1e-14);
 }
});
