import test from "node:test";
import assert from "node:assert/strict";
import {persistSession} from "../src/studyPersistence.ts";

test("200 large real-shaped spots pass the unchanged wire cap, exactly once",async()=>{
 const data={spots:{},answers:[]}, staged={}, log=[];
 for(let i=0;i<200;i++){
  const id=String(i).padStart(32,"0");
  data.spots[id]={name:"BTN"+i,actions:[{id:"f",name:"Fold",color:"#123456"}],
                  context:{a:"♠".repeat(2000),b:"я".repeat(2000),c:"中".repeat(2000)}};
  data.answers.push({id,roll:0,combo:"AcAd",hand:"AA",choice:"f",mix:{f:100000000}});
 }
 assert.ok(JSON.stringify([1,"strategy_lab",{action:"study_finish",name:"A",data}]).length>1024*1024);
 const send=async(a,p)=>{
  assert.ok(JSON.stringify([12345678,"strategy_lab",{action:a,...p}]).length<=1024*1024);
  log.push(a);
  if(a==="study_stage"){Object.assign(staged,p.spots);return}
  assert.equal(p.parts,2);
  assert.deepEqual({...p.data,spots:staged},data);
  return "sid";
 };
 assert.equal(await persistSession(send,"A",data),"sid");
 assert.deepEqual(log,["study_stage","study_stage","study_finish"]);
});

test("short sessions retain their direct path",async()=>{
 const s={answers:[],spots:{}};
 const calls=[];await persistSession(async(a,p)=>{calls.push([a,p])},"S",s);
 assert.deepEqual(calls,[["study_finish",{name:"S",data:s}]]);
});
