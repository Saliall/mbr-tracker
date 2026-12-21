import type {MouseEvent} from "react";
import {statisticRegistry} from "./popupConfig";

export type LeakSource={stat:string;query:Record<string,unknown>;expected:[number,number];row?:string;derived?:{spec:Record<string,unknown>;metric:string;band:string}};
const fields=new Set(["stage","position","min_bb","max_bb","buyin","date_from","date_to","level","bb_from","bb_to","research","seats","chosen","profile_depth","popup_scope","stack_filter","cbet_filter","leak_direct_sample"]);
export function leakSource(stat:string,query:object|undefined,counts:readonly[number,number]|undefined,row?:string,derived?:LeakSource["derived"]):LeakSource|undefined{
 if(!query||"session_id" in query||"leak_window" in query||!statisticRegistry[stat]||!(["rush","final"].includes(String((query as Record<string,unknown>).stage))))return;
 const selection=Object.fromEntries(Object.entries(query).filter(([k])=>fields.has(k)));
 return {stat,query:selection,expected:[counts?.[0]??0,counts?.[1]??0],...(row?{row}:{}),...(derived?{derived}:{})};
}
export function leakCell(source:LeakSource|undefined){
 if(!source)return {};
 return {"data-leak-stat":source.stat,onContextMenu:(e:MouseEvent)=>{
  // The actual backing query, not the label, is copied at context-click.
  if(location.hash!=="#desktop"&&!("qt" in window))return;
  e.preventDefault();e.stopPropagation();
  window.dispatchEvent(new CustomEvent("mbr-leak-source",{detail:{source:JSON.parse(JSON.stringify(source)),x:e.clientX,y:e.clientY}}));
 }};
}
