import test from "node:test";
import assert from "node:assert/strict";
import {UNIT as U} from "../../src/strategyModel.ts";
import {makePool,deal,grade,misses,frequencies,folderIds,actionRange,randomBelow} from "../../src/trainerModel.ts";
const s={actions:[{id:"f"},{id:"r"},{id:"x"}],combos:{
 AsKs:{r:U},AdKd:{f:U},AhKh:{r:1},AcKc:{r:1,f:U-1},AsKd:{r:U/4,f:U*3/4}
}};
const model={AKs:["AsKs","AdKd","AhKh","AcKc"],AKo:["AsKd","AdKs"]};
const cfg={weights:{a:2,b:5},hands:[],skipFolds:true,folds:{a:"f"}};
const pool=makePool("a",s,model,cfg);
test("full physical combos only, custom pure fold excluded, exact transfer",()=>{
 assert.deepEqual(pool.rows.map(q=>q.combo),["AsKs","AcKc","AsKd"]);
 assert.equal(makePool("a",s,model,{...cfg,hands:["AKo"]}).rows.length,1);
 assert.equal(makePool("b",s,model,cfg).rows.length,4);
 assert.equal(actionRange(s,"r"),"AsKs:100,AhKh:0.000001,AcKc:0.000001,AsKd:25");
});
test("situation weight independent of eligible combo count, no modulo bias",()=>{
 const counts={};
 for(let i=0;i<7;i++){
  const q=deal([pool,makePool("b",s,model,cfg)],false,n=>n===7?i:n-1);
  counts[q.id]=(counts[q.id]??0)+1;assert.equal(q.roll,null);
 }
 assert.deepEqual(counts,{a:2,b:5});
 const words=[4294967295,0];assert.equal(randomBelow(U,()=>words.shift()),0);
 assert.throws(()=>deal([{...pool,rows:[]}],true));
});
test("minority action allowed; exact integer boundary matters only with RNG",()=>{
 const q={...pool.rows[1],choice:"r",roll:null};
 assert.equal(grade(s,q).miss,false);
 assert.equal(grade(s,{...q,choice:"x"}).allowed,false);
 assert.equal(grade(s,{...q,roll:U-1}).matched,true);
 const wrong={...q,roll:U-2};
 assert.equal(grade(s,wrong).allowed,true);assert.equal(grade(s,wrong).matched,false);
 const [retry]=misses({spots:{a:s},answers:[q,wrong]});
 assert.equal(retry.roll,U-2);assert.equal("choice" in retry,false);
});
test("mixed target conditions on hands dealt, separate from forced decisions",()=>{
 const r=frequencies(s,pool.rows.map(q=>({...q,choice:"r",roll:null})))[1];
 assert.equal(r.n,2);assert.equal(r.count,2);assert.equal(r.target,.25+1/U);
});
test("folder includes descendants, not siblings",()=>{
 assert.deepEqual(folderIds({folders:[{id:"c",parent:"b"},{id:"b",parent:"a"}],ranges:[{folder:"c",id:"1"},{folder:"root",id:"2"}]},"a"),["1"]);
});
test("short RNG label stays inside the same interval for micro percentages",async()=>{
 const {rollText}=await import("../../src/trainerModel.ts");
 assert.equal(rollText(s,{...pool.rows[1],roll:U-1}),"99.999999");
 assert.equal(rollText(s,{...pool.rows[1],roll:12345678}),"12.34");
});
