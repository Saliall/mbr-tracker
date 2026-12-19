import { useState } from "react";
import { History, useQuery, type OpenReplay } from "./Explorer";
import { fmt } from "./Analytics";
import type { Filters } from "./data";

type Tournament = {history:string;observedStack?:number;id:string;day:string;buyin:string;status:string;outcome:string|null;reason:string;first?:string;chips?:number;bb?:number;rank?:number;share?:number;rush:number;bucket?:number};
type Metrics = Record<string,number|null>;
type TransitionData = {metrics:Metrics;days:Record<string,Metrics>;items:Tournament[];bins:number[]};
const metricNames:Record<string,string> = {
  observed:"Observed",known:"Known results",coverage:"Result coverage %",finals:"Finals",rate:"Final / known %",
  probable:"Probable starts",stackCoverage:"Starts / Final %",terminal:"Bust observed",incomplete:"Unverified prefix",
  rushN:"Rush sample",rush:"Mean Rush hands",chips:"Mean chips",median_chips:"Median chips",bb:"Mean BB",
  median_bb:"Median BB",share:"Mean share %",rank:"Mean rank",
};
const bins = ["<5","5–10","10–15","15–20","20–30","30+"];
const num = (x?:number|null) => x == null ? "—" : fmt(x, Number.isInteger(x)?0:2);

export function TournamentWorkspace({mode,filters,openReplay}:{mode:"index"|"flow";filters:Filters;openReplay:OpenReplay}) {
  const {date_from,date_to,buyin} = filters;
  const response = useQuery<TransitionData>({transitions:true,date_from:date_from.replace(/-/g,"/"),
    date_to:date_to.replace(/-/g,"/"),buyin});
  const d = response?.value;
  const [day,setDay] = useState("");
  const [bucket,setBucket] = useState(-1);
  const [outcome,setOutcome] = useState("");
  const [search,setSearch] = useState("");
  const [page,setPage] = useState(0);
  const [selected,select] = useState("");
  const reset = () => {setPage(0);select("");};
  const flow = mode==="flow";
  if(!d) return <p className="empty panel" role="status">{response?.error??"Loading tournament archive…"}</p>;
  const listed = d.items.filter(i=>(!day||i.day===day)&&(bucket<0||i.bucket===bucket)
    &&(!outcome||i.status===outcome||i.outcome===outcome||(outcome==="Unknown"&&!i.outcome))
    &&(!search.trim()||i.id.includes(search.trim())));
  const activePage = Math.min(page, Math.max(0, Math.ceil(listed.length/50)-1));
  const offset = activePage*50;
  const shown = listed.slice(offset,offset+50);
  const cards = flow ? ["observed","known","finals","rate","probable","stackCoverage","bb","median_bb"]
    : ["observed","known","coverage","finals","terminal","incomplete"];
  return <div className={flow?"flow-analysis":"tournament-index"}>
    <section className="panel tournament-summary">
      <p className="analysis-note">Cross-stage archive · Period and buy-in apply; hand-level filters do not.</p>
      <dl className="archive-metrics">{cards.map(key=><div key={key}><dt>{metricNames[key]}</dt><dd>{num(d.metrics[key])}{d.metrics[key]!=null && ['rate','coverage','stackCoverage'].includes(key) ? "%" : ""}</dd></div>)}</dl>
    </section>
    {flow && <section className="panel">
      <div className="flow-histogram">
        <h2>Probable starting stack</h2><p>Big blinds · full filtered period · select a bin to filter the list</p>
        <div className="histogram-grid">
          {bins.map((label,i)=><button key={label} aria-pressed={i===bucket} onClick={()=>{reset();setBucket(i===bucket?-1:i)}}>
            <b>{num(d.bins[i])}</b><span aria-hidden="true" style={{height:(4+42*d.bins[i]/Math.max(1,...d.bins))+"px"}}/>{label}
          </button>)}
        </div>
      </div>
      <p className="analysis-note">Final rate uses known outcomes. Starting-stack figures use probable starts only; the first observed hand is not independently verified as the first dealt hand.</p>
      <details className="analysis-extra">
        <summary>Daily detail and coverage</summary>
        <div className="table-scroll daily-detail"><table className="compact-grid">
          <thead><tr><th scope="col">First seen</th>{Object.values(metricNames).map(label=><th key={label} scope="col">{label}</th>)}</tr></thead>
          <tbody>{[["",d.metrics] as const,...Object.entries(d.days)].map(([key,metrics])=><tr key={key}>
            <td><button className="history-link" onClick={()=>{reset();setDay(key)}}>{key||"All days"}</button></td>
            {Object.keys(metricNames).map(metric=><td key={metric}>{num(metrics[metric])}</td>)}
          </tr>)}</tbody>
        </table></div>
      </details>
    </section>}
    <section className="panel">
      <div className="analysis-toolbar">
        <strong>{listed.length.toLocaleString("en-US")} tournaments</strong>
        <label>Tournament ID <input aria-label="Tournament ID" className="btn" value={search}
          onChange={event=>{reset();setSearch(event.target.value)}} placeholder="Search archive"/></label>
        <label>Result <select className="btn" aria-label="Tournament result" value={outcome}
          onChange={event=>{reset();setOutcome(event.target.value)}}>
          {["","Final","Bust","Unknown","Probable start","Confirmed bust","Incomplete"].map(v=><option key={v} value={v}>{v||"All results"}</option>)}
        </select></label>
        {day && <button className="btn" onClick={()=>{reset();setDay("")}}>{day} ×</button>}
        {bucket>=0 && <button className="btn" onClick={()=>{reset();setBucket(-1)}}>{bins[bucket]} BB ×</button>}
        <button className="btn" onClick={()=>{reset();setDay("");setBucket(-1);setSearch("");setOutcome("")}}>Reset list</button>
        <span className="grow" />
        <button className="btn" disabled={activePage===0} onClick={()=>{select("");setPage(activePage-1)}}>Previous</button>
        <span>{listed.length?offset+1:0}–{offset+shown.length}</span>
        <button className="btn" disabled={offset+50>=listed.length} onClick={()=>{select("");setPage(activePage+1)}}>Next</button>
      </div>
      <div className="table-scroll"><table className="compact-grid">
        <thead><tr>{["Tournament","First seen","Buy-in","Result","Prefix","History","Rush hands","First seen stack","First candidate","Chips","BB","Share %","Rank"].map(k=><th key={k} scope="col">{k}</th>)}</tr></thead>
        <tbody>{shown.map(i=><tr key={i.id}>
          <td><button className="history-link" aria-pressed={i.id===selected} onClick={()=>select(i.id===selected?"":i.id)}>{i.id}</button></td>
          <td>{i.day}</td><td>{i.buyin}</td><td>{i.outcome??"—"}</td><td title={i.reason}>{i.status}</td><td>{i.history}</td>
          <td>{i.rush}</td><td>{num(i.observedStack)}</td><td>{i.first ? <button className="history-link replay-shortcut"
            aria-label={"Replay first Final hand "+i.first} onClick={()=>openReplay(i.first!,"final")}>{i.first}</button> : "—"}</td><td>{num(i.chips)}</td><td>{num(i.bb)}</td><td>{num(i.share)}</td><td>{num(i.rank)}</td>
        </tr>)}</tbody>
      </table></div>
      {!shown.length && <p className="analysis-note">No tournaments match this selection.</p>}
    </section>
    {selected && <section className="panel tracker-hands">
      <div className="analysis-toolbar"><strong>Tournament {selected} · all recorded hands</strong><button className="btn" onClick={()=>select("")}>Close tournament</button></div>
      <History key={selected} query={{tournament:selected}} openReplay={openReplay} />
    </section>}
  </div>;
}
