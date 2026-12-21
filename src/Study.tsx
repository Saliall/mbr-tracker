import {Study,type Inspect} from "./useInspect";
import {useState,useRef,type ReactNode} from "react";
import type {OpenReplay} from "./Explorer";
import type {ProfilePick,ProfileQuery} from "./profileInteraction";
import {Inspector} from "./PlayerProfile";

export function StudyArea({children,openReplay,scope}:{children:ReactNode;openReplay:OpenReplay;scope:string}){
 const [focus,setFocus]=useState<{pick:ProfilePick;query:ProfileQuery;caption?:string;scope:string;id:number}>();
 const origin=useRef<HTMLElement|null>(null);
 const inspect:Inspect=(stat,query,position,caption)=>{
  origin.current=document.activeElement as HTMLElement;
  setFocus(last=>({query:{...query},pick:{stat,position},caption,scope,id:(last?.id??0)+1}));
  window.dispatchEvent(new Event("mbr-clear-tooltip"));
  window.scrollTo(0,0);
 };
 function close(){
  setFocus(undefined);
  requestAnimationFrame(()=>{origin.current?.focus({preventScroll:true});origin.current?.scrollIntoView({block:"nearest"});});
 }
 return <Study.Provider value={inspect}>
  {focus&&focus.scope===scope&&<div className="study-inline">
   <Inspector key={focus.id} query={focus.query} caption={focus.caption} pick={focus.pick}
    change={pick=>setFocus({...focus,pick})} close={close} openReplay={openReplay}/>
  </div>}
  {children}
 </Study.Provider>;
}
