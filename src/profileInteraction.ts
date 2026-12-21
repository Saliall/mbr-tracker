/** A cell is a query identity, not a mutable popup selection. */
export type ProfilePick={stat:string;position?:string};
export type Outcome="hits"|"opportunities"|"missed";
export type ProfileQuery=Record<string,unknown>;
export function cellRequest(base:ProfileQuery,pick:ProfilePick,local:ProfileQuery={}):ProfileQuery {
 return {...base,stat:pick.stat,popup_scope:{...(base.popup_scope as object??{}),...local,...(pick.position?{position:pick.position}:{})}};
}
export function historyRequest(matrix:ProfileQuery,holding:string,outcome:Outcome,offset:number):ProfileQuery{
 const {stat,...scope}=matrix;
 return {...scope,...(stat==="@sample"?{}:{stat,stat_outcome:outcome}),
   popup_scope:{...(matrix.popup_scope as object??{}),...(holding?{holding}:{})},page:true,compact_history:true,offset};
}
export type WindowBounds={x:number;y:number;w:number;h:number};
export function clampWindow(b:WindowBounds,width:number,height:number):WindowBounds{
 const edge=6,maxW=Math.max(1,width-2*edge),maxH=Math.max(1,height-2*edge);
 const w=Math.min(maxW,Math.max(Math.min(620,maxW),b.w)),h=Math.min(maxH,Math.max(Math.min(340,maxH),b.h));
 return {w,h,x:Math.min(Math.max(edge,b.x),width-edge-w),y:Math.min(Math.max(edge,b.y),height-edge-h)};
}
