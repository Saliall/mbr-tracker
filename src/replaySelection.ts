/** A cursor over the original analytical ordering. Offsets and moments belong
 * to that source, never to the currently visible global filters. */
export type ReplayMoment={action:number;street:string};
export type ReplayTarget={id:string;stage?:string;moment?:ReplayMoment};
type Cursor={index:number;count:number;concealReport?:boolean;practiceStat?:string};
export type ReplaySelection=Cursor&({kind?:'query';query:object}|{kind:'ordered';rows:ReplayTarget[]}|{kind:'review';job:string;receipt:string});
export type ReplaySummary={id:string;stage:string;position:string|null;cards:string[];board:string[];net:number|null;bb:number;moment?:ReplayMoment};
export function orderedSelection(rows:ReplayTarget[],index:number):ReplaySelection {
 return {kind:'ordered',rows,index,count:rows.length};
}
export function reviewRows(rows:{id:string;action_index:number;street:string}[]):ReplayTarget[]{
 return rows.map(({id,action_index,street})=>({id,stage:'final',moment:{action:action_index,street}}));
}
export function replayPageSize(s:ReplaySelection){return s.kind==='review'?50:100;}
export function replayPageRequest(s:ReplaySelection,offset:number){
 if(s.kind==='ordered')return {replay_ids:s.rows.slice(offset,offset+replayPageSize(s)).map(r=>r.id)};
 if(s.kind==='review')return {job:s.job,receipt:s.receipt,offset};
 const {cohort:_cohort,...query}=s.query as {cohort?:boolean};
 return {...query,offset,compact_history:false};
}
export function replayUsesChips(s:ReplaySelection){
 return !s.kind||s.kind==='query' ? !(s.query as {chips?:boolean;compact_history?:boolean}).compact_history&&(s.query as {chips?:boolean}).chips!==false : false;
}
export function pageOffsets(first:number,last:number,selected:number,size:number){
 return [...new Set([Math.floor(selected/size)*size,...Array.from({length:Math.max(0,Math.floor(last/size)-Math.floor(first/size)+1)},(_,i)=>(Math.floor(first/size)+i)*size)])].sort((a,b)=>a-b);
}
export function selectionIdentity(s:ReplaySelection){
 const {index:_index,...source}=s;
 return JSON.stringify(source);
}

// A report can bookmark a decision without concealing the rest of the hand. Generic history,
// explicit bookmarks and the independent binary quiz have their own start rules.
export function reviewStat(s?:ReplaySelection){
 if(!s||s.practiceStat||!("query" in s))return;
 return reportStat(s.query);
}
export function reportStat(query:object){
 const {stat,cbet_filter:filter}=query as {stat?:unknown;cbet_filter?:{street:number;mode:string}};
 if(filter&&filter.street>=1&&filter.street<=3){
   if(filter.street===1&&filter.mode==="hero")return "Flop cbet";
   return ["","Flop","Turn","River"][filter.street]+" · C-Bet";
 }
 return typeof stat==="string"&&stat&&stat!=="@sample"?stat:undefined;
}
