import { MatrixFill } from "./MatrixFill";
import {leakCell,leakSource} from "./leakSource";
import {matrixTarget} from "./profileNavigation";
import {frequency} from "./StatInfo";
import {t,localError} from "./i18n";
import {useEffect,useRef,useState} from "react";
import {call} from "./data";
import {STATS} from "./StatInfo";
import {handClasses} from "./RangeEditor";
import "./night.css";

type StatCell={hits:number;opportunities:number;hands:number};
export type StatData={stat:string;classes:Record<string,StatCell>;seen:number;hits:number;opportunities:number;known_hands:number;known_opps:number};

export function StatDetail({stat,query,close}:{stat:string;query:object;close:()=>void}) {
  const key=JSON.stringify({...query,stat});
  const cache=useRef(new Map<string,StatData>());
  const [snapshot,setSnapshot]=useState<{key:string;data?:StatData;error?:string}>();
  const [pinned,pin]=useState(false);
  useEffect(()=>{
    if(!stat)return;
    let active=true;
    const controller=new AbortController();
    const saved=cache.current.get(key);
    if(saved)setSnapshot({key,data:saved});
    else call<StatData>("night_stat_detail",JSON.parse(key),controller.signal).then(data=>{
      if(!active)return;
      if(cache.current.size>=12){const first=cache.current.keys().next().value;if(first)cache.current.delete(first);}
      cache.current.set(key,data);setSnapshot({key,data});
    },error=>{if(active)setSnapshot({key,error:localError(error)})});
    return()=>{active=false;controller.abort();};
  },[stat,key]);
  useEffect(()=>{
    if(!stat)return;
    const esc=(e:KeyboardEvent)=>{if(e.key==="Escape"&&!pinned)close();};
    window.addEventListener("keydown",esc);
    return()=>window.removeEventListener("keydown",esc);
  },[stat,close,pinned]);
  if(!stat)return null;
  const r=snapshot?.key===key?snapshot:undefined;
  const data=r?.data;
  const body=<section className={"panel night-detail"+(pinned?" night-pinned":" modal")} role={pinned?"region":"dialog"} aria-label={t("Stat Detail")}>
    <div className="panelhead"><h2>{t("Stat Detail ·")} {t(STATS[stat]?.label??stat)}</h2><button className="btn ml-auto" onClick={()=>pin(!pinned)}>{t(pinned?"Unpin":"Pin detail")}</button><button className="btn" onClick={close}>{t("Close detail")}</button></div>
    {!data?<p role={r?.error?"alert":"status"}>{r?.error??t("Loading opportunities…")}</p>:<>
      <StatMatrix data={data} leakQuery={query}/>
    </>}
  </section>;
  return pinned?body:<div className="overlay" onMouseDown={e=>{if(e.currentTarget===e.target)close();}}>{body}</div>;
}

export function StatMatrix({data,distribution=false,onHand,onHoverHand,leakQuery,compact=false,selectedHand}:{data:StatData;distribution?:boolean;onHand?:(hand:string)=>void;onHoverHand?:(hand:string)=>void;leakQuery?:object;compact?:boolean;selectedHand?:string}) {
  const [cell,focus]=useState("");
  const [tabHand,setTabHand]=useState(handClasses[0]);
  const selected=selectedHand??cell;
  const selection=selected?data.classes[selected]:undefined;
  return <>
      {!compact&&<><details><summary>{t("Diagnostics")}{data.known_hands<data.seen&&" · "+t("Incomplete data")}</summary><p>{!distribution&&<>{data.hits}/{data.opportunities} {t("hits ·")} </>}{data.seen} {t("hands · known dealt-to-Hero hands")} {data.known_hands}/{data.seen} {t("· covered opportunities")} {data.known_opps}/{data.opportunities}</p></details>
      <p>{t("Unknown or showdown-only cards are excluded from the matrix. This is not an opponent range.")}</p></>}
      <div className="night-matrix stat-matrix" data-matrix-kind={distribution?"distribution":"frequency"} role="group" aria-label={t("Stat matrix")}>
        {handClasses.map((key,index)=>{
          const x=data.classes[key];
          const n=x&&x.opportunities>0?100*x.hits/x.opportunities:null;
          const observed=distribution?!!x?.hands:n!==null;
          const help=observed&&x?(distribution?`${x.hands} ${t("hands")}`:`${frequency(n)} · ${x.hits}/${x.opportunities} · ${x.hands} ${t("hands")}`):t("No known sample");
          return <button key={key} type="button" {...leakCell(!distribution&&leakQuery&&observed&&x?leakSource(data.stat,{...leakQuery,popup_scope:{...((leakQuery as {popup_scope?:object}).popup_scope??{}),holding:key}},[x.hits,x.opportunities],key):undefined)} data-stat-tooltip={help} data-holding={key} aria-pressed={selected===key} aria-label={key+" · "+help} className={observed?"observed":"unobserved"} tabIndex={tabHand===key?0:-1} onPointerEnter={()=>onHoverHand?.(observed?key:"")} onFocus={()=>{setTabHand(key);onHoverHand?.(observed?key:"");}} onKeyDown={e=>{
              const next=matrixTarget(e.key,index,e.ctrlKey||e.metaKey);if(next===undefined)return;
              e.preventDefault();e.currentTarget.parentElement?.querySelectorAll<HTMLButtonElement>("button")[next]?.focus();
            }} onClick={()=>{focus(key);if(observed&&onHand)onHand(key);}}
            data-frequency={!distribution&&n!==null?n:undefined} style={!distribution&&n!==null?{"--frequency":n} as React.CSSProperties:undefined}>
            {!distribution&&n!==null&&<MatrixFill parts={[{fraction:n/100}]}/>}{key}
          </button>;
        })}
      </div>
      {selected&&!compact&&<p>{selected}: {selection?`${selection.hits}/${selection.opportunities} · ${selection.hands} ${t("hands")}`:t("No known sample")}</p>}
  </>;
}
