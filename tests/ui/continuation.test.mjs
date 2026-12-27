import test from "node:test";
import assert from "node:assert/strict";
import {passing,freeze,filtered} from "../../src/continuation.ts";

// Td 9d 6h, Hero Ks Qs. KdTd is blocked, excluded suits have weight zero.
const flop=["Td","9d","6h"];
const combo=(combo,weight,made,tags=[],available=true)=>({combo,weight,made,tags,available});
const fd=["flush_draw"];
const rows=[combo("6d5d",.5,"pair",fd),combo("AdJd",.25,"high_card",fd),
 combo("TcAc",1,"pair"),combo("2h3c",1,"high_card"),
 combo("KdTd",1,"pair",fd,false),combo("KsTs",1,"pair",[],false),combo("6c5c",0,"pair")];
const keys=["made:pair","draw:flush_draw"];
test("weighted overlap, zeroed suits and blockers",()=>{
 const union=freeze(passing(rows,keys,false),flop,keys,false,2.75);
 assert.equal(union.range,"6d5d:50,AdJd:25,TcAc");
 assert.equal(union.mass,1.75);
 assert.deepEqual(passing(rows,keys,true).map(x=>x.combo),["6d5d"]);
});
test("immutable flop snapshot survives changed turn categories and rolls back",()=>{
 const src=["KsQs","initial"],turn=[...flop,"Ad"];
 const first=freeze(passing(rows,keys,false),flop,keys,false,2.75);
 const line={player:1,context:"a",enabled:true,steps:[first]};
 assert.equal(filtered(src,turn,"a",line)[1],"6d5d:50,AdJd:25,TcAc");
 const second=freeze([rows[2]],turn,["made:two_pair"],false,1.5);
 assert.equal(filtered(src,[...turn,"Ac"],"a",{...line,steps:[first,second]})[1],"TcAc");
 assert.equal(filtered(src,turn,"a",line)[1],first.range);
 for(const [b,key,on] of [[["Kd","9d","6h"],"a",true],[flop,"b",true],[flop,"a",false]])
  assert.deepEqual(filtered(src,b,key,{...line,enabled:on}),["KsQs","initial"]);
});
