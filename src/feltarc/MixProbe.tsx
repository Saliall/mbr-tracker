import {useEffect,useState,type RefObject} from "react";
import {classMix,UNIT,sum,type Strategy,type ComboModel} from "../strategyModel";
import {useLanguage} from "../i18n";

// Cursor previews never change the paint tool, the edit selection or the draft.
export function MixProbe({grid,strategy,model,fallback}:{grid:RefObject<HTMLDivElement|null>;strategy:Strategy;model:ComboModel;fallback:string}){
 const ru=useLanguage()==="ru";
 const [probe,inspect]=useState("");
 useEffect(()=>{
   const element=grid.current;
   if(!element)return;
   function show(e:Event){inspect((e.target as Element).closest("button")?.getAttribute("aria-label")??"")}
   function clear(){inspect("")}
   element.addEventListener("pointerover",show);
   element.addEventListener("focusin",show);
   element.addEventListener("pointerleave",clear);
   element.addEventListener("focusout",clear);
   return ()=>{
     element.removeEventListener("pointerover",show);
     element.removeEventListener("focusin",show);
     element.removeEventListener("pointerleave",clear);
     element.removeEventListener("focusout",clear);
   };
 },[grid]);
 const hand=probe||fallback;
 const keys=model[hand]??[];
 const mix=classMix(strategy,keys);
 const slices=strategy.actions.map(a=>({...a,value:mix[a.id]??0})).filter(a=>a.value>0);
 const left=UNIT-sum(mix);
 if(left>.01)slices.push({id:"unassigned",name:ru?"Не назначено":"Unassigned",color:"#41474b",value:left});
 let start=0;
 return <section className="fa-probe" aria-label={ru?"Частоты под курсором":"Frequencies under cursor"}>
   <div><small>{ru?"По мастям":"Across suits"} · {keys.length}</small>
     <svg viewBox="0 0 100 100" aria-hidden="true">{slices.map(a=>{
       const arc=100*a.value/UNIT, from=start;
       start+=arc;
       return <circle key={a.id} cx="50" cy="50" r="44" stroke={a.color} strokeWidth="8" fill="none" pathLength="100" strokeDasharray={arc+" "+(100-arc)} strokeDashoffset={-from} transform="rotate(-90 50 50)"/>;
     })}</svg>
     <b>{hand}</b>
   </div>
   <ul>{slices.map(a=><li key={a.id}><i style={{background:a.color}}/><span title={a.name}>{a.name}</span><b>{(a.value*100/UNIT).toFixed(1)}%</b></li>)}</ul>
 </section>;
}
