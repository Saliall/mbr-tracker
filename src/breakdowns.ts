import type {ProfilePick,ProfileQuery} from "./profileInteraction";

const decisions=[
 ["Fold vs 3bet","Call vs 3bet","4bet"],
 ["Fold vs 4bet","Call vs 4bet"],
 ["Fold vs Steal","Call vs Steal","3Bet vs Steal"],
 ["Fold vs open","Call vs open","Cold call","3bet","Squeeze","Rejam"],
];
export const related=(stat:string)=>decisions.find(group=>group.includes(stat));
export function axesFor(pick:ProfilePick){
 const extra=related(pick.stat)?["aggressor"]:pick.stat.includes("direct push")?["pusher","push_depth"]:[];
 return [...extra,...(pick.position?[]:["position"]),"depth","seats"];
}
// Leave the active dimension out of its own breakdown. All siblings stay selectable.
export function constrain(local:ProfileQuery,key:string,value:string,stat:string){
 const result={...local};
 if(value)result[key]=value;else delete result[key];
 if(key==="aggressor"){
  if(value)result.context_stat=stat;else delete result.context_stat;
 }
 return result;
}
export function retarget(local:ProfileQuery,from:ProfilePick,to:ProfilePick){
 const group=related(from.stat);
 if(from.stat!==to.stat&&!group?.includes(to.stat))return {};
 const next={...local};
 if(next.aggressor)next.context_stat=to.stat;
 if(to.position)delete next.position;
 return next;
}
