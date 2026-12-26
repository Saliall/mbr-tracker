import {UNIT,sum,type Strategy} from "./strategyModel.ts";
export type Physical=Record<string,[number,number]>;
export type Situation=Record<string,unknown>;
export const supported=new Set(["RFI","Open push","3bet","4bet","Rejam","Cold call","Squeeze","Iso","Limp",
 "Call vs open","Fold vs open","Call vs 3bet","Fold vs 3bet","Call vs 4bet","Fold vs 4bet","Steal",
 "Fold vs Steal","Call vs Steal","3Bet vs Steal","Call direct push","Fold direct push"]);
export const smallSample=30;
// Retain all conditions, including optional research filters. Equivalent insertion orders share a link.
export function scopeKey(query:Situation){
 return JSON.stringify(query,(_,v)=>v&&typeof v==="object"&&!Array.isArray(v)
   ?Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
}
const bands:Record<string,[number,number]>={under10:[0,10],mid10:[10,20],mid20:[20,40],over40:[40,Infinity]};
export function conditions(q:Situation){
 const p=(q.popup_scope??{}) as Situation;
 const stack=[q.profile_depth,p.depth].map(d=>bands[String(d)]).filter(Boolean);
 const low=Math.max(Number(q.min_bb||0),...stack.map(b=>b[0]));
 const high=Math.min(Number(q.max_bb||Infinity),...stack.map(b=>b[1]));
 const hero=String(p.position||q.position||(Array.isArray(q.chosen)&&q.chosen.length===1?q.chosen[0]:""));
 return {hero,stage:String(q.stage||""),players:String(p.seats||q.seats||""),low,high};
}
export function conflicts(q:Situation,c:Strategy["context"]){
 const {hero,players,stage,low,high}=conditions(q),bad:string[]=[];
 const pos=c.hero?.trim().toUpperCase(),s=c.stage?.trim().toLowerCase();
 if(hero&&pos&&pos!==hero.toUpperCase())bad.push("hero");
 if(stage&&s&&s!==stage)bad.push("stage");
 if(players&&c.players&&players!==c.players.trim())bad.push("players");
 const value=c.stack?.trim().match(/^(\d+(?:[.,]\d+)?)\s*(?:bb|бб)$/i);
 if(value&&(+value[1].replace(",",".")<low||+value[1].replace(",",".")>=high))bad.push("stack");
 return bad;
}
// Weight the comparator by the exact *observed* opportunities, never a uniform
// class approximation when suit-specific decisions have unequal exposure.
export function compare(keys:string[],physical:Physical,s:Strategy|undefined,actions:string[]){
 let n=0,hits=0,covered=0,matchedHits=0,mass=0,defined=0,total=0;
 const ids=new Set(actions);
 for(const key of keys){
   const [h,o]=physical[key]??[0,0];n+=o;hits+=h;
   const mix=s?.combos[key];
   if(!mix||!ids.size||sum(mix)!==UNIT)continue;
   const weight=Object.entries(mix).reduce((a,[id,w])=>a+(ids.has(id)?w:0),0)/UNIT;
   defined++;total+=weight;covered+=o;matchedHits+=h;mass+=weight*o;
 }
 const actual=n?hits/n:null;
 const target=covered?mass/covered:null;
 const full=defined===keys.length&&defined>0?total/defined:null;
 const delta=target===null?null:matchedHits/covered-target;
 return {actual,n,hits,target,full,delta,covered,matchedHits,defined,small:covered<smallSample};
}
