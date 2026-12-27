import {UNIT, pct, sum, type Strategy, type Mix, type ComboModel} from "./strategyModel.ts";

export type Archive = {folders:{id:string;parent:string|null;name:string}[];ranges:{id:string;folder:string;name:string}[]};
export type Config = {weights:Record<string,number>;count:number;rng:boolean;skipFolds:boolean;folds:Record<string,string>;hands:string[]};
export type Spot = Pick<Strategy,"actions"|"context"> & {name:string};
export type Question = {id:string;combo:string;hand:string;mix:Mix;roll:number|null};
export type Answer = Question & {choice:string};
export type Session = {retry?:boolean;spots:Record<string,Spot>;answers:Answer[]};
export type Pool = {id:string;weight:number;rows:Omit<Question,"roll">[]};

export function folderIds(archive:Archive, folder:string) {
 const sub=new Set([folder]);
 for(let size=0;size<sub.size;){
   size=sub.size;
   for(const f of archive.folders)if(f.parent&&sub.has(f.parent))sub.add(f.id);
 }
 return archive.ranges.filter(r=>sub.has(r.folder)).map(r=>r.id);
}
export function actionRange(strategy:Strategy,id:string) {
 return Object.entries(strategy.combos).flatMap(([k,row])=>Object.prototype.hasOwnProperty.call(row,id)?[k+":"+pct(row[id])]:[]).join(",");
}
// Auto-detect only when no selection was saved. An explicit empty string means no exclusion.
export function foldFilter(id:string,strategy:Pick<Strategy,"actions">,config:Config){
 const explicit=Object.prototype.hasOwnProperty.call(config.folds,id);
 const action=explicit?config.folds[id]:strategy.actions.find(a=>/^(fold|фолд)$/i.test(a.name?.trim()??""))?.id??"";
 return {id:action,missing:!!action&&!strategy.actions.some(a=>a.id===action)};
}
// Persist the resolved action ID, not its mutable display name, in a reusable drill.
export function snapshotConfig(config:Config,docs:Record<string,Strategy>):Config{
 const folds={...config.folds};
 for(const id of Object.keys(config.weights))if(docs[id])folds[id]=foldFilter(id,docs[id],config).id;
 return {...config,folds};
}
export function makePool(id:string,strategy:Strategy,model:ComboModel,config:Config):Pool {
 const rows:Pool["rows"]=[];
 const mapped=config.skipFolds?foldFilter(id,strategy,config):undefined;
 if(mapped?.missing)return {id,weight:config.weights[id],rows};
 const fold=mapped?.id;
 const hands=new Set(config.hands);
 for(const [hand,keys] of Object.entries(model)){
   if(hands.size&&!hands.has(hand))continue;
   for(const combo of keys){
     const mix=strategy.combos[combo];
     if(mix&&sum(mix)===UNIT&&(!fold||mix[fold]!==UNIT))rows.push({id,combo,hand,mix});
   }
 }
 return {id,weight:config.weights[id],rows};
}
// Reject the short tail instead of reducing every random word modulo n.
export function randomBelow(n:number,word=()=>crypto.getRandomValues(new Uint32Array(1))[0]){
 if(!Number.isSafeInteger(n)||n<1||n>2**32)throw Error("Invalid draw size");
 const limit=Math.floor(2**32/n)*n;
 let v=word();
 while(v>=limit)v=word();
 return v%n;
}
export function deal(pools:Pool[],rng:boolean,draw=randomBelow):Question {
 if(pools.some(p=>!p.rows.length||!Number.isInteger(p.weight)||p.weight<=0))throw Error("Invalid training pool");
 let ticket=draw(pools.reduce((n,p)=>n+p.weight,0));
 for(const pool of pools){
   if(ticket<pool.weight)return {...pool.rows[draw(pool.rows.length)],roll:rng?draw(UNIT):null};
   ticket-=pool.weight;
 }
 throw Error("No training spots");
}
export function intervals(spot:Spot,q:Question){
 let next=0;
 return spot.actions.map(a=>{
   const begin=next;
   if(Object.prototype.hasOwnProperty.call(q.mix,a.id))next+=q.mix[a.id];
   return {...a,begin,end:next};
 });
}
export function grade(spot:Spot,a:Answer){
 const expected=intervals(spot,a).find(x=>a.roll!==null&&a.roll>=x.begin&&a.roll<x.end);
 const allowed=Object.prototype.hasOwnProperty.call(a.mix,a.choice)&&a.mix[a.choice]>0;
 const matched=a.roll===null?null:a.choice===expected?.id;
 return {allowed,matched,expected,miss:!allowed||matched===false};
}
export function misses(s:Session):Question[]{
 return s.answers.filter(a=>grade(s.spots[a.id],a).miss).map(({choice:_,...q})=>q);
}
// Conditional on the exact sequence of hands asked, each contributes p(action|combo).
// Do not pool action ids across different strategies or count forced hands as mixes.
export function frequencies(spot:Spot,answers:Answer[]){
 const mixed=answers.filter(a=>Object.keys(a.mix).length>1);
 return spot.actions.map(action=>{
   let count=0,target=0,variance=0;
   for(const a of mixed){
     const p=Object.prototype.hasOwnProperty.call(a.mix,action.id)?a.mix[action.id]/UNIT:0;
     count+=Number(action.id===a.choice);target+=p;variance+=p*(1-p);
   }
   return {action,n:mixed.length,count,target,variance};
 });
}

// Keep the display compact without ever rounding into the next RNG interval.
export function rollText(spot:Spot,q:Question){
 if(q.roll===null)return "";
 const interval=intervals(spot,q).find(a=>a.begin<=q.roll!&&q.roll!<a.end);
 const compact=Math.floor(q.roll/10000)*10000;
 return pct(interval&&compact>=interval.begin?compact:q.roll);
}
