import {t} from "./i18n";
import {useEffect,useState} from "react";
import {call} from "./data";
import {Cards} from "./HandReplayer";

export type TableState={bb:number;pot:number;call:number;board:(string|null)[];hole:(string|null)[]|null;
  players:{name:string;seat:number;position:string;stack:number;paid:number;folded:boolean}[];
  actions:{street:number;player:string;kind:string;delta:number}[]};
export function DecisionTable({hand,index,database_id}:{hand:string;index:number;database_id:number}) {
  const key=JSON.stringify({hand,index,database_id});
  const [snapshot,show]=useState<{key:string;data?:TableState;error?:string}>();
  useEffect(()=>{
    const abort=new AbortController();
    call<TableState>("night_table",JSON.parse(key),abort.signal).then(data=>{
      if(!abort.signal.aborted)show({key,data});
    },e=>{if(!abort.signal.aborted)show({key,error:String(e)});});
    return ()=>abort.abort();
  },[key]);
  const current=snapshot?.key===key?snapshot:undefined;
  const d=current?.data;
  if(!d)return <p role="status">{current?.error??t("Loading the situation before the decision…")}</p>;
  const cards=(a:(string|null)[]|null)=>(a??[]).filter((v):v is string=>!!v);
  const number=(x:number)=>d.bb?(x/d.bb).toFixed(1):"—";
  return <>
    <div className="decision-felt" aria-label={t("Table before decision")}>
      <div className="decision-board"><Cards list={cards(d.board)}/>
        <strong>{t("Pot")} {number(d.pot)} {t("BB · Call")} {number(d.call)} BB</strong>
      </div>
      {(d.players??[]).map((p,i)=>{
        const angle=Math.PI/2+((2*Math.PI*i)/d.players.length);
        return <div key={p.seat} className={"decision-seat"+(p.folded?" folded":"")} style={{
          left:(50+42*Math.cos(angle))+"%",top:(50+35*Math.sin(angle))+"%"}}>
          <strong>{p.name==="Hero"?"Hero":p.position||p.seat}</strong>
          <span>{p.name==="Hero"&&p.position?p.position+" · ":""}{number(p.stack)} BB</span>
          {p.name==="Hero"&&<Cards list={cards(d.hole)}/>}
        </div>;
      })}
    </div>
    <details className="decision-actions" open>
      <summary>{t("Actions before the decision")}</summary>
      <ol>{d.actions.map((a,i)=><li key={i}>{a.player==="Hero"?"Hero":d.players.find(p=>p.name===a.player)?.position||"—"} · {t(a.kind)}{a.delta? ` · ${number(Math.abs(a.delta))} BB`:""}</li>)}</ol>
    </details>
  </>;
}
