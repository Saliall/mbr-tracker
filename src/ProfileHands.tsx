import {Results,type Cohort} from "./Cohort";
import {useState} from "react";
import {Cards} from "./HandReplayer";
import {Eye,EyeOff,SquarePlay} from "lucide-react";
import {fmt,resultTone} from "./Analytics";
import {t,useLanguage} from "./i18n";
import type {OpenReplay} from "./Explorer";
import {usePopupQuery} from "./popupQuery";
import {historyRequest,type Outcome,type ProfileQuery} from "./profileInteraction";

type Action=[number,string,string,number];
type CompactRow={id:string;stage:string;position:string;cards:string[];board:string[];net:number|null;bb:number;actions:Action[];roster:Record<string,string|null>};
type HandPage={cohort?:Cohort;count:number;rows:CompactRow[]};
const names:Record<string,[string,string]>={folds:["F","Folds"],checks:["X","Checks"],calls:["C","Calls"],bets:["B","Bets"],raises:["R","Raises"],return:["↩","Uncalled bet returned"]};
const roundNames=["Preflop","Flop","Turn","River"];
function StreetActions({row,street}:{row:CompactRow;street:number}){
 const actions=row.actions.filter(a=>a[0]===street&&names[a[2]]);
 const board=street===1?row.board.slice(0,3):street===2?row.board.slice(3,4):street===3?row.board.slice(4,5):[];
 if(!actions.length&&!board.length)return null;
 return <div className="profile-action-street">
   <small>{t(roundNames[street])}</small>{board.length>0&&<Cards list={board}/>}
   <span className="profile-action-line">{actions.map(([,who,kind,amount],i)=><span key={i} className={"profile-action action-"+kind+(who==="Hero"?" hero-action":"")} title={(who==="Hero"?"Hero":row.roster[who]??t("Unknown"))+" · "+t(names[kind][1])+(amount?" · +"+fmt(amount,0)+" "+t("chips"):"")}>
     {who==="Hero"?"H":row.roster[who]??"?"} {names[kind][0]}{amount?fmt(row.bb?amount/row.bb:amount,2):""}
   </span>)}</span>
 </div>;
}
export function ProfileHands({matrix,holding,outcome,cache,openReplay,preview=false,onPin,onShowOpportunities}:{matrix:ProfileQuery;holding:string;outcome:Outcome;cache:Map<string,unknown>;openReplay:OpenReplay;preview?:boolean;onPin?:()=>void;onShowOpportunities?:()=>void}){
 const [offset,setOffset]=useState(0);
 const ru=useLanguage()==="ru";
 const [hidden,hide]=useState(false);
 const toggleLabel=hidden?(ru?"Показать действия и результаты":"Show actions and results"):(ru?"Скрыть действия и результаты":"Hide actions and results");
 const request={...historyRequest(matrix,holding,outcome,offset),cohort:!preview&&!hidden};
 const response=usePopupQuery<HandPage>("explore",request,cache,preview?170:0);
 const page=response?.value;
 return <section className={"profile-hand-list"+(preview?" profile-preview-list":"")} data-profile-holding={holding} data-profile-outcome={outcome}>
  <header><b>{holding||t("All")} · {t("Hands")} {page?fmt(page.count):"…"}</b>{!preview&&matrix.stat!=="@sample"?<button className="btn profile-visibility" aria-label={toggleLabel} title={toggleLabel} aria-pressed={hidden} onClick={()=>hide(!hidden)}>{hidden?<EyeOff size={14}/>:<Eye size={14}/>}</button>:<small>{t("Actions · BB")}</small>}{preview&&onPin&&<button className="btn" onClick={onPin}>{t("Pin hands")}</button>}
   {!preview&&<span className="profile-pages"><button className="btn" aria-label={t("Previous page")} disabled={!offset} onClick={()=>setOffset(Math.max(0,offset-100))}>‹</button><span>{page?.count?offset+1:0}–{offset+(page?.rows.length??0)}</span><button className="btn" aria-label={t("Next page")} disabled={!page||offset+100>=page.count} onClick={()=>setOffset(offset+100)}>›</button></span>}
  </header>
  {!hidden&&page?.cohort&&<Results data={page.cohort}/>}
  {!page?<p role={response?.error?"alert":"status"}>{response?.error??t("Loading hands…")}</p>:!page.count?<div className="profile-empty-hands" role="status"><p>{t(matrix.stat==="@sample"?"No recorded hands match this selection.":outcome==="opportunities"?"No opportunities":outcome==="missed"?"No missed opportunities in this selection.":"No recorded actions in this selection.")}</p>
   {matrix.stat!=="@sample"&&outcome!=="opportunities"&&onShowOpportunities&&<button type="button" className="btn" onClick={onShowOpportunities}>{t("Show all opportunities")}</button>}</div>:
   <div className="profile-hand-scroll">{page.rows.slice(0,preview?5:100).map((row,i)=><div className="profile-hand" key={row.id} onDoubleClick={()=>openReplay(row.id,row.stage,{query:request,index:offset+i,count:page.count,concealReport:hidden})}>
    <button className="profile-replay-start replay-shortcut" type="button" aria-label={"Replay "+row.id} onClick={()=>openReplay(row.id,row.stage,{query:request,index:offset+i,count:page.count,concealReport:hidden})} onDoubleClick={e=>e.stopPropagation()}><SquarePlay size={15}/></button><div className="profile-hand-body">
     <span className="profile-hand-top"><Cards list={row.cards}/><b>{row.position}</b><span className="profile-hand-id">{row.id}</span>{!hidden&&<strong className={resultTone(row.net)}>{row.net==null?"—":fmt(row.bb?row.net/row.bb:row.net,2,true)+(row.bb?" BB":" "+t("chips"))}</strong>}</span>
     {!hidden&&[0,1,2,3].map(street=><StreetActions key={street} row={row} street={street}/>)}
   </div></div>)}</div>}
 </section>;
}
