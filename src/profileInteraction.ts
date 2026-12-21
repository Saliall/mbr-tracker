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

export type ProfileView={
 seats:string; position:string; depth:string; search:string; expanded:boolean;
 pinned?:ProfilePick; holding:string; outcome:Outcome; local:ProfileQuery;
 advanced?:"hero"|"vs"|"missed";
};
export const defaultView:ProfileView={
 seats:"",position:"",depth:"",search:"",expanded:false,holding:"",outcome:"hits",local:{}
};
export const stealResponses=["Fold vs Steal","Call vs Steal","3Bet vs Steal"];

// Only carry detail predicates between cells with identical filter semantics.
export function selectCell(view:ProfileView,pick:ProfilePick,holding="",outcome:Outcome="hits"):ProfileView {
 const previous=view.pinned;
 const related=previous && (previous.stat===pick.stat ||
   (stealResponses.includes(previous.stat)&&stealResponses.includes(pick.stat)));
 const local=related?{...view.local}:{};
 if(pick.position)delete local.position;
 return {...view,pinned:pick,holding,outcome,local,advanced:undefined};
}
export function changeProfileScope(view:ProfileView,patch:Partial<Pick<ProfileView,"position"|"depth"|"seats">>):ProfileView {
 const next={...view,...patch,local:{...view.local}};
 for(const key of Object.keys(patch))delete next.local[key];
 if("position" in patch && next.pinned?.position)
   next.pinned={stat:next.pinned.stat,position:next.position||undefined};
 return next;
}
