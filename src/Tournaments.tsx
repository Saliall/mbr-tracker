import {t,locale} from "./i18n";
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
const notes:Record<string,string>={
  observed:"Турниры, в которых сохранилась хотя бы одна раздача за выбранный период.",
  finals:"Турниры, где сохранилась хотя бы одна подтверждённая раздача Final.",
  terminal:"Вылет подтверждён: стек Hero стал нулевым ещё на Rush.",
  rate:"Выходы в Final / турниры с известным исходом. Неизвестный исход не считается вылетом и не входит в знаменатель.",
  known:"Турниры с подтверждённым вылетом на Rush или наблюдаемым Final.",
  probable:"Начало Final вероятно, когда виден полный состав и непрерывный переход; архив не гарантирует, что это первая сыгранная раздача.",
  incomplete:"Архив не позволяет подтвердить переход или вылет. Это не значит, что игрок вылетел.",
  coverage:"Доля наблюдаемых турниров, для которых удалось установить исход Rush.",
  stackCoverage:"Доля наблюдаемых Final, где стартовый стек можно оценить по вероятному началу.",
  bb:"Среднее число больших блайндов на вероятном входе в Final.",
  median_bb:"Половина наблюдаемых стартовых стеков не больше этого числа, половина не меньше.",
  share:"Доля фишек Hero от суммарного стека за наблюдаемым столом.",
  rank:"Место по размеру стека, а не позиция за столом. Первый — самый крупный стек."
};
const columns:[keyof Tournament,string][]=[["id","Tournament"],["day","First seen"],["buyin","Buy-in"],
  ["outcome","Result"],["rush","Rush hands"],["bb","Final stack BB"],["share","Share %"],["rank","Stack rank"]];
const technical:[keyof Tournament,string][]=[["status","Evidence status"],["history","History"],
  ["observedStack","First seen stack"],["first","First candidate"],["chips","Chips"]];
const numericKeys=new Set(["buyin","rush","bb","share","rank","observedStack","chips"]);
function DailyFinal({days}:{days:Record<string,Metrics>}) {
  const values=Object.entries(days).filter(([,v])=>v.rate!=null).reverse();
  if(values.length<2)return null;
  const points=values.map(([k,v],i)=>({k,rate:v.rate!,x:6+228*i/(values.length-1),y:58-.5*v.rate!}));
  return <section className="daily-final"><strong>{t("Final rate by day")}</strong>
    <svg viewBox="0 0 240 65" role="img" aria-label={t("Daily Final rate for known outcomes")}>
      <polyline fill="none" stroke="#61c9f3" strokeWidth="1.5" points={points.map(p=>p.x+","+p.y).join(" ")}/>
      {points.map(p=><circle key={p.k} cx={p.x} cy={p.y} r="2" fill="#61c9f3" tabIndex={0}><title>{p.k}: {num(p.rate)}%</title></circle>)}
    </svg>
  </section>;
}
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
  const [sort,setSort]=useState<keyof Tournament>("day"),[descending,setDescending]=useState(true);
  const [showTech,setTech]=useState(false);
  const reset = () => {setPage(0);select("");};
  const flow = mode==="flow";
  if(!d) return <p className="empty panel" role="status">{response?.error??t("Loading tournament archive…")}</p>;
  const listed = d.items.filter(i=>(!day||i.day===day)&&(bucket<0||i.bucket===bucket)
    &&(!outcome||i.status===outcome||i.outcome===outcome||(outcome==="Unknown"&&!i.outcome))
    &&(!search.trim()||i.id.includes(search.trim()))).sort((a,b)=>{
    const x=a[sort],y=b[sort], tie=a.id.localeCompare(b.id,undefined,{numeric:true});
    if(x==null||y==null) return x==null?(y==null?tie:1):-1;
    const cmp=numericKeys.has(sort)?Number(x)-Number(y):String(x).localeCompare(String(y),undefined,{numeric:true});
    return (descending?-cmp:cmp)||tie;
  });
  const activePage = Math.min(page, Math.max(0, Math.ceil(listed.length/50)-1));
  const offset = activePage*50;
  const shown = listed.slice(offset,offset+50);
  const groups=flow?[["Rush results",["observed","finals","terminal","rate"]],
                        ["Final stack",["bb","median_bb","share","rank"]],
                        ["Data coverage",["known","probable","incomplete","coverage"]]] as const
                  :[["Tournament results",["observed","known","coverage","finals","terminal","incomplete"]]] as const;
  const visible=showTech?[...columns,...technical]:columns;
  return <div className={flow?"flow-analysis":"tournament-index"}>
    <section className="panel tournament-summary">
      <p className="analysis-note">{t("Cross-stage archive · Period and buy-in apply; hand-level filters do not.")}</p>
      {groups.map(([group,keys])=><section className="flow-metric-group" key={group}><h3>{t(group)}</h3>
        <dl className="archive-metrics">{keys.map(key=><div key={key}><dt tabIndex={0} title={notes[key]}>{t(metricNames[key])}</dt>
          <dd>{num(d.metrics[key])}{d.metrics[key]!=null && ["rate","coverage","stackCoverage","share"].includes(key)?"%":""}</dd></div>)}</dl>
      </section>)}
    </section>
    {flow && <section className="panel">
      <div className="flow-histogram">
        <h2>{t("Probable starting stack")}</h2><p>{t("Big blinds · full filtered period · select a bin to filter the list")}</p>
        <div className="histogram-grid">
          {bins.map((label,i)=><button key={label} aria-pressed={i===bucket} onClick={()=>{reset();setBucket(i===bucket?-1:i)}}>
            <b title={d.metrics.probable?num(100*d.bins[i]/d.metrics.probable)+"%":"—"}>{num(d.bins[i])} · {d.metrics.probable?num(100*d.bins[i]/d.metrics.probable)+"%":"—"}</b><span aria-hidden="true" style={{height:(4+42*d.bins[i]/Math.max(1,...d.bins))+"px"}}/>{label}
          </button>)}
        </div>
      </div>
      <p className="analysis-note">{t("Final rate uses known outcomes. Starting-stack figures use probable starts only; the first observed hand is not independently verified as the first dealt hand.")}</p>
      <DailyFinal days={d.days}/>
      <details className="analysis-extra">
        <summary>{t("Daily detail and coverage")}</summary>
        <div className="table-scroll daily-detail"><table className="compact-grid">
          <thead><tr><th scope="col">{t("First seen")}</th>{Object.values(metricNames).map(label=><th key={label} scope="col">{t(label)}</th>)}</tr></thead>
          <tbody>{[["",d.metrics] as const,...Object.entries(d.days)].map(([key,metrics])=><tr key={key}>
            <td><button className="history-link" onClick={()=>{reset();setDay(key)}}>{key||t("All days")}</button></td>
            {Object.keys(metricNames).map(metric=><td key={metric}>{num(metrics[metric])}</td>)}
          </tr>)}</tbody>
        </table></div>
      </details>
    </section>}
    <section className="panel">
      <div className="analysis-toolbar">
        <strong>{listed.length.toLocaleString(locale())} {t("tournaments")}</strong>
        <label>{t("Tournament ID")} <input aria-label={t("Tournament ID")} className="btn" value={search}
          onChange={event=>{reset();setSearch(event.target.value)}} placeholder={t("Search archive")}/></label>
        <label>{t("Result")} <select className="btn" aria-label={t("Tournament result")} value={outcome}
          onChange={event=>{reset();setOutcome(event.target.value)}}>
          {["","Final","Bust","Unknown","Probable start","Confirmed bust","Incomplete"].map(v=><option key={v} value={v}>{t(v||"All results")}</option>)}
        </select></label>
        {day && <button className="btn" onClick={()=>{reset();setDay("")}}>{day} ×</button>}
        {bucket>=0 && <button className="btn" onClick={()=>{reset();setBucket(-1)}}>{bins[bucket]} BB ×</button>}
        <button className="btn" aria-pressed={showTech} onClick={()=>setTech(!showTech)}>{t("Technical columns")}</button>
        <button className="btn" onClick={()=>{reset();setDay("");setBucket(-1);setSearch("");setOutcome("")}}>{t("Reset list")}</button>
        <span className="grow" />
        <button className="btn" disabled={activePage===0} onClick={()=>{select("");setPage(activePage-1)}}>{t("Previous")}</button>
        <span>{listed.length?offset+1:0}–{offset+shown.length}</span>
        <button className="btn" disabled={offset+50>=listed.length} onClick={()=>{select("");setPage(activePage+1)}}>{t("Next")}</button>
      </div>
      <div className="table-scroll"><table className="compact-grid">
        <thead><tr>{visible.map(([key,label])=><th key={key} scope="col"
          aria-sort={sort===key?(descending?"descending":"ascending"):undefined}>
          <button onClick={()=>{setDescending(sort===key?!descending:true);setSort(key);reset()}}>
            {t(label)} {sort===key?(descending?"↓":"↑"):""}
          </button>
        </th>)}</tr></thead>
        <tbody>{shown.map(i=><tr key={i.id}>{visible.map(([key])=><td key={key} title={key==="outcome"||key==="status"?i.reason:undefined}>
          {key==="id"?<button className="history-link" aria-pressed={i.id===selected} onClick={()=>select(i.id===selected?"":i.id)}>{i.id}</button>
           :key==="first"&&i.first?<button className="history-link replay-shortcut" aria-label={"Replay first Final hand "+i.first}
            onClick={()=>openReplay(i.first!,"final")}>{i.first}</button>
           :typeof i[key]==="number"?num(i[key] as number):t(String(i[key]??"—"))}
          </td>)}</tr>)}</tbody>
      </table></div>
      {!shown.length && <p className="analysis-note">{t("No tournaments match this selection.")}</p>}
    </section>
    {selected && <section className="panel tracker-hands">
      <div className="analysis-toolbar"><strong>{t("Tournament")} {selected} {t("· all recorded hands")}</strong><button className="btn" onClick={()=>select("")}>{t("Close tournament")}</button></div>
      <History key={selected} query={{tournament:selected}} openReplay={openReplay} />
    </section>}
  </div>;
}
