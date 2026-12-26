import {useLayoutEffect,useRef,type ReactNode} from "react";
import {createPortal} from "react-dom";
import {call} from "./data";
import type {Strategy} from "./strategyModel";
import type {Archive} from "./trainerModel";
import "./study.css";

export const study=<T,>(action:string,payload:object={})=>call<T>("strategy_lab",{...payload,action});
export async function readStrategy(id:string):Promise<Strategy>{
 const row=await study<{text:string}>("get",{id});
 return JSON.parse(row.text);
}
export function archivePath(archive:Archive,id:string){
 const names:string[]=[];
 for(let i=0;i<64&&id!=="root";i++){
   const folder=archive.folders.find(f=>f.id===id);
   if(!folder)break;
   names.unshift(folder.name);id=folder.parent??"root";
 }
 return names.join(" / ");
}
// A native modal preserves the source tree, scroll position and keyboard focus.
export function StudyLayer({children,back,title}:{children:ReactNode;back:()=>void;title:string}){
 const ref=useRef<HTMLDialogElement>(null);
 useLayoutEffect(()=>{
   const el=ref.current!;el.showModal();
   return ()=>el.close();
 },[]);
 return createPortal(<dialog ref={ref} className="study-layer" aria-label={title} aria-modal="true"
  onCancel={e=>{e.preventDefault();back()}} onKeyDown={e=>e.stopPropagation()}>{children}</dialog>,document.body);
}
