import {useEffect,useRef,useState,type ReactNode} from "react";
import {t} from "./i18n";

/** Both axes scroll in the same bounded viewport, with a second synchronized
 * horizontal bar above the header. The left replay column is always sticky. */
export function HandScroll({children,className=""}:{children:ReactNode;className?:string}){
 const top=useRef<HTMLDivElement>(null),body=useRef<HTMLDivElement>(null);
 const [width,setWidth]=useState(0),[overflow,setOverflow]=useState(false);
 useEffect(()=>{
  const el=body.current;if(!el)return;
  const refresh=()=>{
   const w=el.scrollWidth;
   setWidth(w);setOverflow(w>el.clientWidth+1);
   if(top.current)top.current.scrollLeft=el.scrollLeft;
  };
  const observer=new ResizeObserver(refresh);
  observer.observe(el);
  const table=el.querySelector("table");if(table)observer.observe(table);
  refresh();
  return ()=>observer.disconnect();
 },[children]);
 return <div className={"hand-table-wrap "+className}>
  <div ref={top} className="hand-scroll-track" aria-label={t("Horizontal hand table scroll")} hidden={!overflow}
   onScroll={()=>{if(body.current&&top.current&&body.current.scrollLeft!==top.current.scrollLeft)body.current.scrollLeft=top.current.scrollLeft;}}>
   <div style={{width,height:1}}/>
  </div>
  <div ref={body} className="table-scroll hand-table-scroll" onScroll={()=>{if(body.current&&top.current&&body.current.scrollLeft!==top.current.scrollLeft)top.current.scrollLeft=body.current.scrollLeft;}}>{children}</div>
 </div>;
}
