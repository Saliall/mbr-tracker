import {frequency} from "./StatInfo";
import {useEffect,useState} from "react";
import {t,locale,getLanguage} from "./i18n";
import {fmt,resultTone,Stats,outcomeRate} from "./Analytics";
import {type FinancialReport,usd,roiValue,FinanceCoverage} from "./Financial";
import {History,SelectionGraph,useQuery,type OpenReplay,type Snapshot} from "./Explorer";
import type {Stage} from "./App";
import {date} from "./data";
import {OpportunityHands} from "./OpportunityHands";
import "./sessions.css";

type Session={
  id:string;start:string;start_confirmed:boolean;end:string|null;timing_complete:boolean;
  duration:number|null;tournaments:number;hands:number;profit:number|null;financial_count:number;
};
type SessionIndex={sessions:Session[];unassigned:number};
type Detail={session:Session;finance:FinancialReport;outcomes:Record<string,number|null>;profit_hour:number|null;tournaments_hour:number|null};
const scopeText="Entire session · all tournament IDs";
const duration=(seconds:number|null)=>seconds===null?"—":Math.floor(seconds/3600)+":"+String(Math.floor(seconds%3600/60)).padStart(2,"0")+":"+String(seconds%60).padStart(2,"0");
const number=(n?:number|null,d=0)=>n==null?"—":fmt(n,d);
const percent=(n?:number|null)=>frequency(n);
const dayOf=(stamp:string)=>stamp.slice(0,10).replace(/\//g,"-");
const dayText=(day:string)=>new Date(day+"T12:00:00").toLocaleDateString(locale(),{day:"numeric",month:"short",year:"numeric"});
function heading(day:string) {
  const d=new Date();const today=date(d);d.setDate(d.getDate()-1);const yesterday=date(d);d.setDate(d.getDate()-1);
  return day===today?t("Today"):day===yesterday?t("Yesterday"):day===date(d)?t("Day before yesterday"):dayText(day);
}
function getGap() {
  try {const v=Number(localStorage.getItem("mbr-session-gap-v1")??30);return Number.isInteger(v)&&v>=1&&v<=1440?v:30;}catch{return 30;}
}
type Metric=[string,string,string?,string?];
function MetricsPanel({title,metrics,footer,className=""}:{title:string;metrics:Metric[];footer?:React.ReactNode;className?:string}) {
  return <section className={"panel session-panel "+className}><h2>{t(title)}</h2><dl className="session-metrics">
    {metrics.map(([label,value,tone,help])=><div key={label} data-session-metric={label} title={help?t(help):undefined}><dt>{t(label)}</dt><dd className={tone}>{value}</dd></div>)}
  </dl>{footer&&<div className="session-note">{footer}</div>}</section>;
}
function SessionDetail({selected,gap,stage,openReplay}:{selected:Session;gap:number;stage:Stage;openReplay:OpenReplay}) {
  const selector={session_id:selected.id,session_gap:gap};
  const query={...selector,stage};
  const response=useQuery<Detail>({...selector,session_detail:true});
  const data=response?.value;
  const snapshot=useQuery<Snapshot>({...query,breakdown:true});
  const [history,showHistory]=useState(false);
  const [pick,selectStat]=useState<{stage:Stage;stat:string}>();
  const chosen=pick?.stage===stage?pick.stat:undefined;
  useEffect(()=>selectStat(undefined),[stage]);
  const s=data?.session??selected, money=data?.finance.total,m=data?.outcomes;
  const stats=snapshot?.value?{summary:snapshot.value.summary,stats:Object.entries(snapshot.value.stats).map(([stat,[hits,opps]])=>({stat,hits,opps}))}:undefined;
  const snap=snapshot?.value;
  const n=snap?.n??0;
  const rates=[n?snap?.summary.bb100:null,n?snap?.summary.evbb100:null,
    outcomeRate(n,snap?.breakdown?.showdown),outcomeRate(n,snap?.breakdown?.non_showdown)];
  return <div className="session-detail" data-session={s.id}>
    <header className="panel session-heading"><div><h2>{dayText(dayOf(s.start))} · {s.start.slice(11,16)}</h2>
      <span>{t(s.start_confirmed?"Tournament start":"First observed hand · provisional")}{s.end&&" · "+t("Last recorded hand")+": "+s.end.slice(0,16)}</span></div>
      {!s.timing_complete&&<span className="badge" title={t("Missing tournament starts or hand timestamps; duration and hourly rates are unavailable.")}>{t("Incomplete timing")}</span>}
    </header>
    {response?.error&&<p role="alert">{response.error}</p>}
    <MetricsPanel title="Financial results" metrics={[
      ["Profit",usd(money?.profit,true),resultTone(money?.profit)],
      ["ROI",roiValue(money?.roi),resultTone(money?.roi)],
      ["Total cost",usd(money?.cost)],["Payouts",usd(money?.payout)],
      ["Profit / hour",usd(data?.profit_hour,true),resultTone(data?.profit_hour),"Hourly profit requires complete timing and financial coverage."],
    ]} footer={<>{t(scopeText)} · {data?<FinanceCoverage data={data.finance}/>:t("Loading report…")}</>}/>
    <div className="session-summary-pair">
      <MetricsPanel title="Play volume" metrics={[
        ["Tournaments",fmt(s.tournaments)],["Hands",fmt(s.hands)],
        ["Session duration",duration(s.duration)],["Tournaments / hour",number(data?.tournaments_hour,1)],
      ]} footer={t("Volume includes both stages and unclassified hands.")}/>
      <MetricsPanel title="Tournament results" metrics={[
        ["Final / known %",percent(m?.rate)],["Mean Final starting stack (chips)",number(m?.chips,1)],
        ["Mean finishing place",number(m?.mean_place,2)],["Top three %",percent(m?.top3_rate)],["First place %",percent(m?.wins_rate)],
      ]} footer={<details><summary>{t("Diagnostics")}{m&&((m.known??0)<s.tournaments||(m.placements_n??0)<s.tournaments)&&" · "+t("Incomplete data")}</summary>{t("Known Rush outcomes")}: {number(m?.known)}/{fmt(s.tournaments)} · {t("Known finishing places")}: {number(m?.placements_n)}/{fmt(s.tournaments)} · {t("Probable starts")}: {number(m?.probable)}</details>}/>
    </div>
    <MetricsPanel title="Win rates · selected stage" className="session-winrates" metrics={
      ["BB/100","EV BB/100","SD BB/100","NSD BB/100"].map((label,i)=>[label,fmt(rates[i],2,true),resultTone(rates[i]),
        ["Big blinds won per 100 hands","All-in EV per 100 hands · preliminary",
          "Showdown result in BB per 100 hands in the entire selection. Unclassified hands remain in the denominator.",
          "Non-showdown result in BB per 100 hands in the entire selection. Unclassified hands remain in the denominator."][i]])
    }/>
    <div className="session-graph-stats">
      <div className="session-graph"><SelectionGraph query={query} financial={{...selector,financial:true}} financialData={data?.finance}
        financeLabel={scopeText} resultsOnly full={snapshot?.value}/></div>
      {stats?<Stats data={stats} stage={stage} openStat={stat=>selectStat({stage,stat})}/>:<p className="panel empty" role="status">{snapshot?.error??t("Loading report…")}</p>}
    </div>
    {chosen&&snap?.stats[chosen]&&<OpportunityHands key={chosen} query={query} stat={chosen}
      context={dayText(dayOf(s.start))+" "+s.start.slice(11,16)+" · "+(stage==="rush"?"Rush":"Final")}
      counts={snap.stats[chosen]} openReplay={openReplay} close={()=>selectStat(undefined)}/>}
    <details className="panel tracker-hands integrated-history session-history" open={history} onToggle={e=>showHistory(e.currentTarget.open)}>
      <summary>{t("Session hand history")} · {stage==="rush"?"Rush":"Final"}</summary>
      {history&&<History key={stage} query={query} openReplay={openReplay}/>}
    </details>
  </div>;
}
export function SessionsWorkspace({stage,openReplay}:{stage:Stage;openReplay:OpenReplay}) {
  const [gap,setGap]=useState(getGap),[draft,setDraft]=useState(String(gap)),[chosen,select]=useState(""),[jump,setJump]=useState(""),[notice,setNotice]=useState("");
  const r=useQuery<SessionIndex>({sessions:true,session_gap:gap});
  const list=r?.value?.sessions??[];
  const active=list.find(s=>s.id===chosen)??list[0];
  const jumpDate=(value:string)=>{
    setJump(value);setNotice("");
    if(!value)return;
    const match=list.find(s=>dayOf(s.start)===value)??list.find(s=>dayOf(s.start)<value&&s.end&&dayOf(s.end)>=value);
    if(match){select(match.id);requestAnimationFrame(()=>document.getElementById("session-"+match.id)?.scrollIntoView({block:"nearest"}));}else setNotice("No session on this date");
  };
  useEffect(()=>{if(active&&!chosen)document.getElementById("session-"+active.id)?.scrollIntoView({block:"nearest"});},[active?.id,chosen]);
  const valid=Number.isInteger(Number(draft))&&Number(draft)>=1&&Number(draft)<=1440;
  let previous="";
  return <div className="sessions-layout">
    <section className="panel session-sidebar" role="complementary" aria-label={t("Sessions")}>
      <h2>{t("Sessions")}</h2>
      <p className="session-note">{t("Sessions use the full archive, independent of global hand filters.")}</p>
      <details className="session-group-settings"><summary>{getLanguage()==="ru"?"Интервал сессии":"Session interval"} <b>{gap} {getLanguage()==="ru"?"мин":"min"}</b></summary>
      <form className="session-settings" onSubmit={e=>{e.preventDefault();if(!valid)return;
        const value=Number(draft);setGap(value);select("");setJump("");setNotice("");try{localStorage.setItem("mbr-session-gap-v1",String(value));}catch{/* optional */}}}>
        <label>{t("Break between starts (min)")}<input className="btn" aria-label={t("Break between starts (min)")} type="number" min={1} max={1440} step={1} value={draft} onChange={e=>setDraft(e.target.value)}/></label>
        <button className="btn" type="submit" disabled={!valid||Number(draft)===gap}>{t("Apply")}</button>
      </form></details>
      <label className="session-calendar">{t("Go to date")}<input className="btn" type="date" aria-label={t("Go to date")} value={jump} onChange={e=>jumpDate(e.target.value)}/></label>
      {notice&&<p className="session-note" role="status">{t(notice)}</p>}
      {r?.value&&r.value.unassigned>0&&<p className="session-note">{t("Tournaments without usable time")}: {fmt(r.value.unassigned)}</p>}
      {!r?.value?<p role="status">{r?.error??t("Loading sessions…")}</p>:!list.length?<p>{t("No dated sessions")}</p>:<div className="session-list">
        {list.map(s=>{const day=dayOf(s.start),newDay=day!==previous;previous=day;return <div key={s.id}>
          {newDay&&<h3 className="session-day">{heading(day)}</h3>}
          <button id={"session-"+s.id} data-session-id={s.id} aria-pressed={active?.id===s.id} className="session-item" onClick={()=>{select(s.id);setNotice("")}}>
            <span className="session-row"><b>{s.start.slice(11,16)}{!s.start_confirmed?"*":""}</b><b className={resultTone(s.profit)}>{usd(s.profit,true)}</b></span>
            <span className="session-row"><span>{duration(s.duration)}</span><span>{fmt(s.tournaments)} {t("tournaments")}</span></span>
            {!s.timing_complete&&<small>{t("Incomplete timing")}</small>}
            {s.financial_count<s.tournaments&&<small>{t("Confirmed financial results")}: {s.financial_count}/{s.tournaments}</small>}
          </button>
        </div>})}
      </div>}
    </section>
    {active?<SessionDetail key={gap+":"+active.id} selected={active} gap={gap} stage={stage} openReplay={openReplay}/>:
      <section className="panel empty">{r?.value?t("No dated sessions"):t("Loading sessions…")}</section>}
  </div>;
}
