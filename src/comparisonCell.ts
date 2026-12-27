// A confirmed comparison uses the same physical-opportunity cohort in both matrices,
// even when no recorded observations match a complete row in the reference.
import type {compare} from "./comparisonModel.ts";

type Cell = ReturnType<typeof compare>;
export type View = "actual" | "target" | "delta";
export function displayCell(c:Cell, mode:View, comparable:boolean) {
 const hits=comparable?c.matchedHits:c.hits, n=comparable?c.covered:c.n;
 const reference=c.n?c.target:c.full;
 const value=mode==="actual"?(n?hits/n:null):mode==="target"?reference:c.delta;
 return {hits,n,reference,value};
}
