import test from "node:test";
import assert from "node:assert/strict";
import {pollUpdateStatus} from "../../src/updateStatus.ts";

test("Test Settings sees delayed startup check without clicking Check again",()=>{
  const snapshot=(state)=>({channel:"Test",enabled:true,state});
  assert.equal(pollUpdateStatus(snapshot("idle"),false),true);
  assert.equal(pollUpdateStatus(snapshot("available"),false),true); // a late pre-download snapshot must not stop discovery of ready
  assert.equal(pollUpdateStatus(snapshot("checking"),false),true);
  assert.equal(pollUpdateStatus(snapshot("available"),true),true);
  assert.equal(pollUpdateStatus(snapshot("error"),true),true);
  assert.equal(pollUpdateStatus(snapshot("current"),true),true);
  assert.equal(pollUpdateStatus(snapshot("downloading"),true),true);
  assert.equal(pollUpdateStatus(snapshot("installing"),true),true);
  assert.equal(pollUpdateStatus(snapshot("ready"),true),true);
});
test("manual and Alpha idle polling behavior unchanged",()=>{
  assert.equal(pollUpdateStatus({channel:"Manual",enabled:false,state:"idle"},false),false);
  assert.equal(pollUpdateStatus({channel:"Test",enabled:false,state:"idle"},false),false);
  assert.equal(pollUpdateStatus({channel:"Alpha",enabled:true,state:"idle"},false),false);
  assert.equal(pollUpdateStatus({channel:"Alpha",enabled:true,state:"downloading"},true),true);
});
