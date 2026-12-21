import {useEffect,useRef,useState,type PointerEvent,type ReactNode} from "react";
import {t} from "./i18n";
import {clampWindow,type WindowBounds} from "./profileInteraction";
import "./floating-replayer.css";

export function FloatingReplay({children,close}:{children:ReactNode;close:()=>void}){
 const initial=()=>clampWindow({x:Math.max(6,(innerWidth-1010)/2),y:Math.max(48,(innerHeight-650)/2),w:1010,h:Math.min(650,Math.max(340,innerHeight-58))},innerWidth,innerHeight);
 const [bounds,setBounds]=useState<WindowBounds>(initial);
 const root=useRef<HTMLElement>(null);
 const gesture=useRef<{mode:"move"|"size";start:WindowBounds;px:number;py:number;id:number}|undefined>(undefined);
 function begin(mode:"move"|"size",e:PointerEvent<HTMLElement>){
  if(e.button!==0)return;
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
  onKeyDown={e=>{if(e.key==="Escape"){e.stopPropagation();close();}}}>
  <header className="floating-replay-title"><div className="floating-drag" data-replay-drag onPointerDown={e=>begin("move",e)} onPointerMove={move} onPointerUp={end} onPointerCancel={end}>{t("Replayer")} <small>{t("Drag to move")}</small></div>
   <button className="btn" aria-label={t("Fit replayer to screen")} onClick={()=>setBounds(bounds.w>=innerWidth-14&&bounds.h>=innerHeight-14?initial():clampWindow({x:6,y:6,w:innerWidth-12,h:innerHeight-12},innerWidth,innerHeight))}>□</button>
   <button className="btn" aria-label={t("Close replayer")} onClick={close}>×</button></header>
  <div className="floating-replay-content">{children}</div>
  <div className="floating-resize" title={t("Drag to resize")} data-replay-resize onPointerDown={e=>begin("size",e)} onPointerMove={move} onPointerUp={end} onPointerCancel={end}/>
 </section>;
}
