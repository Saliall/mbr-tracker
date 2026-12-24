import {useEffect,useRef,useState,type PointerEvent,type ReactNode} from "react";
import {t} from "./i18n";
import {Clapperboard, GripVertical, Maximize2, Minimize2, X} from "lucide-react";
import {clampWindow,type WindowBounds} from "./profileInteraction";
import "./floating-replayer.css";

export function FloatingReplay({children,close}:{children:ReactNode;close:()=>void}){
 const initial=()=>{
  const w=Math.min(1310,Math.max(800,Math.round(innerWidth*.81))),h=Math.min(840,Math.max(480,Math.round(innerHeight*.84)));
  return clampWindow({x:(innerWidth-w)/2,y:(innerHeight-h)/2,w,h},innerWidth,innerHeight);
 };
 const [bounds,setBounds]=useState<WindowBounds>(initial);
 const root=useRef<HTMLElement>(null);
 const restore=useRef<WindowBounds|null>(null);
 const maximized=bounds.w>=innerWidth-14&&bounds.h>=innerHeight-14;
 const gesture=useRef<{mode:"move"|"size";start:WindowBounds;px:number;py:number;id:number}|undefined>(undefined);
 function begin(mode:"move"|"size",e:PointerEvent<HTMLElement>){
  if(e.button!==0)return;
  restore.current=null;
  gesture.current={mode,start:bounds,px:e.clientX,py:e.clientY,id:e.pointerId};
  try{e.currentTarget.setPointerCapture(e.pointerId);}catch{/* Pointer may already have ended. */}e.preventDefault();
 }
 function move(e:PointerEvent<HTMLElement>){
  const g=gesture.current;if(!g||g.id!==e.pointerId)return;
  const dx=e.clientX-g.px,dy=e.clientY-g.py;
  const b=g.mode==="move"?{...g.start,x:g.start.x+dx,y:g.start.y+dy}:{...g.start,w:Math.min(innerWidth-g.start.x-6,g.start.w+dx),h:Math.min(innerHeight-g.start.y-6,g.start.h+dy)};
  setBounds(clampWindow(b,innerWidth,innerHeight));
 }
 function end(e:PointerEvent<HTMLElement>){if(gesture.current?.id===e.pointerId)gesture.current=undefined;}
 useEffect(()=>{
  const previous=document.activeElement instanceof HTMLElement?document.activeElement:null;
  root.current?.focus({preventScroll:true});
  const resize=()=>setBounds(b=>clampWindow(b.h>innerHeight-12?{...b,h:Math.max(340,innerHeight-55),y:45}:b,innerWidth,innerHeight));
  window.addEventListener("resize",resize);
  return ()=>{window.removeEventListener("resize",resize);if(previous?.isConnected&&previous.getClientRects().length)previous.focus({preventScroll:true});};
 },[]);
 return <section ref={root} tabIndex={-1} role="dialog" aria-modal={false} aria-label={t("Floating replayer")} className="floating-replayer is-replayer" style={{left:bounds.x,top:bounds.y,width:bounds.w,height:bounds.h}}
>
  <header className="floating-replay-title"><div className="floating-drag" data-replay-drag onPointerDown={e=>begin("move",e)} onPointerMove={move} onPointerUp={end} onPointerCancel={end}><GripVertical size={13} aria-hidden="true"/><Clapperboard size={16} aria-hidden="true"/><b>{t("Replayer")}</b><small>{t("Drag to move")}</small></div>
   <button type="button" className="btn" aria-label={t("Fit replayer to screen")} title={t("Fit replayer to screen")} aria-pressed={maximized} onClick={()=>{
    if(maximized){setBounds(clampWindow(restore.current??initial(),innerWidth,innerHeight));restore.current=null;}
    else{restore.current=bounds;setBounds(clampWindow({x:6,y:6,w:innerWidth-12,h:innerHeight-12},innerWidth,innerHeight));}
   }}>{maximized?<Minimize2 size={15}/>:<Maximize2 size={15}/>}</button>
   <button type="button" className="btn" aria-label={t("Close replayer")} title={t("Close replayer")} onClick={close}><X size={16}/></button></header>
  <div className="floating-replay-content">{children}</div>
  <div className="floating-resize" title={t("Drag to resize")} data-replay-resize onPointerDown={e=>begin("size",e)} onPointerMove={move} onPointerUp={end} onPointerCancel={end}/>
 </section>;
}
