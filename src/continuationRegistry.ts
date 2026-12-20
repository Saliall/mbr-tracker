import type {CBetMode} from "./popupConfig";

export const continuationModes={
  hero:{title:"C-Bet sizing and direct responses",opportunity:"Legal first unbet street action by the continuing aggressor; check or bet.",outcome:"Each distinct opponent directly answering the original C-Bet before a raise."},
  vs:{title:"Responses to opponent C-Bets",opportunity:"Hero's direct response to the original opponent continuation bet before an intervening raise.",outcome:"Hero folds, calls or raises."},
  missed:{title:"Response after missed C-Bet OOP",opportunity:"Hero checks a legal continuation opportunity out of position, then directly faces the first bet without an intervening raise.",outcome:"Hero folds, calls or raises."},
} as const;
const modeNames=["hero","vs","missed"] as const;
export type CBetMetric="frequency"|"distribution"|"fold"|"call"|"raise";
export const continuationId=(mode:CBetMode,metric:CBetMetric)=>"continuation."+mode+"."+metric;
export const continuationRegistry=Object.fromEntries(modeNames.flatMap(mode=>
  (mode==="hero"?["frequency","distribution","fold","call","raise"]:["fold","call","raise"]).map(metric=>{
    const id=continuationId(mode,metric as CBetMetric);
    const label=metric==="frequency"?"Eligible C-Bet frequency":metric==="distribution"?"Share of bets":metric==="fold"?"Fold":metric==="call"?"Call":"Raise";
    return [id,{id,label,group:"Postflop",family:mode==="hero"?"cbet":mode==="vs"?"vscbet":"delay",
      measure:"opportunity-rate",formula:metric==="frequency"?"100 × bets / opportunities":metric==="distribution"?"100 × bets in band / all bets":"100 × reaction / direct responses",
      opportunity:continuationModes[mode].opportunity,axes:["street","sizing","relative","players","position","depth","pot"],stages:["rush","final"],source:"derived-action-v1"}];
  })));
