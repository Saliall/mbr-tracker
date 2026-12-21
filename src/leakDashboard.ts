/** Presentation helpers only: use the frozen goal query and the existing exact
 * interval counts. Filter metadata before requesting at most four details. */
type PinnedGoal = {pinned:boolean;archived_at:string|null;source:{query:Record<string,unknown>}};
export function pinnedPage<T extends PinnedGoal>(goals:readonly T[],stage:string,requestedOffset:number){
  const found=goals.filter(g=>g.pinned&&!g.archived_at&&g.source.query.stage===stage);
  const offset=Math.min(Math.max(0,requestedOffset),Math.max(0,Math.floor((found.length-1)/4)*4));
  return {total:found.length,offset,rows:found.slice(offset,offset+4)};
}
type Interval = {date:string;hits:number;opps:number;value:number|null};
export function leakSeries<T extends Interval>(points:readonly T[],cumulative:boolean){
  let h=0,o=0;
  return points.map(p=>{h+=p.hits;o+=p.opps;return {...p,v:p.opps?(cumulative?100*h/o:p.value):null,ch:h,co:o}});
}
export const dateNumber=(s:string)=>Date.parse(s.replace(/\//g,"-")+(s.length===7?"-01":"")+"T00:00:00Z");
export function adjacentDates(previous:string,current:string){
  return dateNumber(current)-dateNumber(previous)<=(current.length===7?32:1)*86400000;
}
/** Only actual new observation periods; baseline alone is not a trend. */
export function sparkSeries<T extends Interval>(points:readonly T[]){
  const values=leakSeries(points,true);
  const observed=values.flatMap((p,i)=>{
    const prev=values[i-1];
    return p.v===null?[]:[{...p,v:p.v,join:!!prev&&prev.v!==null&&adjacentDates(prev.date,p.date)}];
  });
  return observed.length<2?[]:observed.slice(-46);
}
