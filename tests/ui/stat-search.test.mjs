import test from "node:test";
import assert from "node:assert/strict";
import {lookup} from "../../src/statSearch.ts";
import {profileGroups} from "../../src/profileLayout.ts";

test("Poker notation and RU/EN searches share the same ledger IDs",()=>{
 for (const [q,stat] of [
  ["3-бет","3bet"],["fold to 3 bet","Fold vs 3bet"],["f3b","Fold vs 3bet"],
  ["фолд на 3б","Fold vs 3bet"],["C‑Bet тёрна","Turn cbet"],["кбет флоп","Flop cbet"],
  ["fold vs cb river","Fold vs River cbet"],["X/R","Check raise"],["чек-рейз","River check-raise"],
  ["опен пуш","Open push"],["call all-in","Call direct push"],["опен рейз","RFI"],
  ["WSD","W$SD"],["W$WSF","WWSF"],["VP$IP","VPIP"],["AF","Aggression"],["рестил","3Bet vs Steal"],
 ]) assert.ok(lookup(q,stat),q);
 assert.ok(!lookup("W$SD","WTSD"));
 assert.ok(!lookup("3bet","4bet"));
 assert.ok(!lookup("af","Flop cbet","after missed"));
 assert.ok(!lookup("fold vs 3bet","Call vs 3bet"));
});
test("Every listed frequency can be found by its own name",()=>{
 const ids=profileGroups.flatMap(g=>g.stats);
 assert.equal(ids.length,new Set(ids).size);
 for(const id of ids)assert.ok(lookup(id,id),id);
});
test("Enter favors the exact stat over a blind-defense variant",async()=>{
 const {exactStat}=await import("../../src/statSearch.ts");
 assert.ok(exactStat("3-бет","3bet"));
 assert.ok(!exactStat("3-бет","3Bet vs Steal"));
});
test("Report search routes are unique and cover the three continuation scopes",async()=>{
 const {reportsFor}=await import("../../src/statReports.ts");
 const ids=q=>reportsFor(q).map(row=>row[0]);
 assert.deepEqual(ids("сайзинг кбет"),["hero","vs","missed"]);
 assert.deepEqual(ids("ROI"),["finance"]);
 assert.deepEqual(ids("позиции стеки"),["cross"]);
 assert.deepEqual(ids("матрица"),["matrix"]);
 assert.deepEqual(ids("пронос"),["Rush → Final"]);
 assert.deepEqual(ids("топ 3"),["places"]);
 assert.equal(new Set(ids("")).size,ids("").length);
});

test("Common Russian C-bet spellings find stats and sizing reports",async()=>{
 const {reportsFor}=await import("../../src/statReports.ts");
 for(const spelling of ["c-bet","c-бет","цбет","ц-бет","ц бет","сбет","кбет"]){
  assert.ok(lookup(spelling+" флоп","Flop cbet"),spelling);
  assert.ok(lookup(spelling+" тёрна","Turn cbet"),spelling);
  assert.deepEqual(reportsFor("сайзинг "+spelling).map(row=>row[0]),["hero","vs","missed"]);
 }
});

test("Search connects situation names to their street and opens hand history",async()=>{
 const {exactStat}=await import("../../src/statSearch.ts");
 const {reportsFor}=await import("../../src/statReports.ts");
 assert.ok(exactStat("цбет флоп","Flop cbet"));
 assert.ok(!exactStat("цбет флоп","Fold vs flop cbet"));
 assert.ok(lookup("донкбет","Flop donk"));
 assert.ok(lookup("ф3б","Fold vs 3bet"));
 assert.deepEqual(reportsFor("реплеер").map(row=>row[0]),["Hands"]);
});

test("Only a unique street initializes a C-Bet report",async()=>{
 const {searchStreet}=await import("../../src/statSearch.ts");
 assert.equal(searchStreet("цбет тёрна"),2);
 assert.equal(searchStreet("сайзинг c-бет ривер"),3);
 assert.equal(searchStreet("Flop cbet"),1);
 assert.equal(searchStreet("turn river"),undefined);
 assert.equal(searchStreet("сайзинг"),undefined);
});
