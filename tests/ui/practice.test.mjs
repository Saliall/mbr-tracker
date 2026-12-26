import test from "node:test";
import assert from "node:assert/strict";
import {practiceFrame, prefix} from "../../src/practice.ts";

function frames(actions) {
  let n=0;
  return [["street"],...actions].map(([kind,player,street="preflop",shove=false])=>({
    event:{kind,player},street,action_count:kind==="street"?n:++n,
    players:{Hero:{},V:{all_in:shove}},
  }));
}

test("opening, facing a raise and facing a shove are different prompts in one hand",()=>{
  const f=frames([["calls","Hero"],["raises","V","preflop",true],["folds","Hero"],["collect","V"]]);
  for(const key of ["RFI","Open push"])assert.equal(practiceFrame(f,key),0);
  assert.equal(practiceFrame(f,"Call direct push"),2);
  const two=frames([["raises","Hero"],["raises","V"],["calls","Hero"]]);
  assert.equal(practiceFrame(two,"Fold vs 3bet"),2);
  for(const key of ["3bet","Rejam"])
    assert.equal(practiceFrame(frames([["raises","V"],["calls","Hero"]]),key),1);
});

test("postflop binds before the right choice, independently of continuation",()=>{
  for(const choice of ["folds","raises","calls"]){
    const f=frames([["raises","V"],["calls","Hero"],["street",null,"flop"],
      ["checks","Hero","flop"],["bets","V","flop"],[choice,"Hero","flop"]]);
    assert.equal(practiceFrame(f,"Fold vs flop cbet"),5);
    const d=prefix({frames:f,raw:"hidden",result:{net:-12}},5);
    assert.equal(d.frames.length,6);
    assert.equal(d.frames.at(-1).event.player,"V");
    assert.equal(d.raw,"");
    assert.equal(d.result,undefined);
    assert.equal(f.length,7);
  }
  const bet=frames([["raises","Hero"],["calls","V"],["street",null,"flop"],
    ["checks","V","flop"],["bets","Hero","flop"]]);
  assert.equal(practiceFrame(bet,"Flop cbet"),4);
});

test("unknown and ambiguous prefixes are not guessed",()=>{
  const f=frames([["calls","Hero"],["checks","Hero"]]);
  assert.equal(practiceFrame(f,"RFI"),undefined);
  assert.equal(practiceFrame(f,"VPIP"),undefined);
  assert.equal(practiceFrame(f,"Call direct push"),undefined);
});

test("the observed binary decision distinguishes raises and all-in raises",async()=>{
  const {recorded}=await import("../../src/practice.ts");
  const raise={event:{kind:"raises"},players:{Hero:{all_in:false}}};
  assert.equal(recorded(raise,"RFI"),true);
  assert.equal(recorded(raise,"Open push"),false);
  raise.players.Hero.all_in=true;
  assert.equal(recorded(raise,"Open push"),true);
  assert.equal(recorded(raise,"Rejam"),true);
  assert.equal(recorded(raise,"Fold vs 3bet"),false);
  assert.equal(recorded({event:{kind:"calls"}},"Call direct push"),true);
});

test("stat replay: pre-action cursor and ambiguity fallback",async()=>{
 const {reviewFrame}=await import("../../src/practice.ts");
 const {reviewStat}=await import("../../src/replaySelection.ts");
 const f=frames([["folds","S"],["raises","Hero"],["calls","V"],["street",null,"flop"],["bets","Hero","flop"],["raises","V","flop"],["calls","Hero","flop"]]);
 assert.equal(reviewFrame(f,"RFI"),1);
 assert.equal(reviewFrame(f,"Flop cbet"),4);
 assert.equal(reviewFrame(f,"Flop raise"),undefined);
 assert.equal(reviewStat({query:{stat:"RFI"}}),"RFI");
 assert.equal(reviewStat({query:{stat:"@sample"}}),undefined);
 assert.equal(reviewStat({practiceStat:"RFI",query:{stat:"RFI"}}),undefined);
 assert.equal(reviewStat({kind:"ordered",rows:[]}),undefined);
});
