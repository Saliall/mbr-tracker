import {orderedSelection} from "./replaySelection";
import {t,locale,getLanguage} from "./i18n";
import { useState } from "react";
import { History, useQuery, type OpenReplay } from "./Explorer";
import { fmt } from "./Analytics";
import type { Filters } from "./data";

type Tournament = {history:string;observedStack?:number;id:string;day:string;buyin:string;status:string;outcome:string|null;reason:string;first?:string;chips?:number;bb?:number;rank?:number;share?:number;rush:number;bucket?:number};
type Metrics = Record<string,number|null>;
type StackPlaces={missing_start:number;rows:{group:number;starts:number;finishes:number;mean:number|null;top3:number|null}[]};
type TransitionData = {metrics:Metrics;days:Record<string,Metrics>;items:(Tournament & {chipBucket?:number})[];bins:number[];chip_bins:number[];placements:Record<string,number>;stack_places:StackPlaces};
const metricNames:Record<string,string> = {
  carry:"Average carry per covered tournament",carry_n:"Tournaments in carry sample", observed:"Observed",known:"Known results",coverage:"Result coverage %",finals:"Finals",rate:"Final / known %",
  probable:"Probable starts",stackCoverage:"Starts / Final %",terminal:"Bust observed",incomplete:"Unverified prefix",
  observed_finals:"Observed Final participation",partial_finals:"Finals from partial copies",
  rushN:"Rush sample",rush:"Mean Rush hands",chips:"Mean chips",median_chips:"Median chips",bb:"Mean BB",
  median_bb:"Median BB",share:"Mean share %",rank:"Mean rank",
};
const notes:Record<string,string>={
  observed:"Tournaments with a hand in the selected archive.",
  finals:"Final participation with usable tournament scope; partial copies are shown in diagnostics.",
  terminal:"A zero stack was confirmed in Rush, not at Final.",
  rate:"Finals divided by tournaments with a known Rush outcome.", known:"Known outcomes are Final or a confirmed Rush bust.",
  carry:"Entry stacks plus zeros for confirmed Rush busts, divided by tournaments with usable carry data.",
  carry_n:"Confirmed Rush busts plus Final entries with a verified or inferred starting stack.",
  chips:"Mean entry stack in chips among Finals with usable starting stacks.",
  median_chips:"Half the usable Final entry stacks are at or below this value.",
  probable:"Entries inferred from a valid recorded roster and continuous Rush-to-Final prefix.",
  incomplete:"Unverified entry evidence; missing data do not imply a Rush bust.",
  coverage:"Known Rush outcomes divided by observed tournaments.",
  stackCoverage:"Usable entry stacks divided by observed Final tables.",
  bb:"Mean entry stack in big blinds among Finals with usable starting stacks.",
  median_bb:"Half the usable Final entry stacks are at or below this value in BB.",
  share:"Hero chips as a share of all chips at the observed table.",
  rank:"Rank by stack size, not seating position; first means largest stack.",
  rush:"Mean number of recorded Rush hands among usable tournament histories.",
  rushN:"Tournaments included in mean Rush hand count.",
};

const columns:[keyof Tournament,string][]=[["id","Tournament"],["day","First seen"],["buyin","Buy-in"],
  ["outcome","Result"],["rush","Rush hands"],["bb","Final stack BB"],["share","Share %"],["rank","Stack rank"]];
const technical:[keyof Tournament,string][]=[["status","Evidence status"],["history","History"],
  ["observedStack","First seen stack"],["first","First candidate"],["chips","Chips"]];
const numericKeys=new Set(["buyin","rush","bb","share","rank","observedStack","chips"]);
function DailyFinal({days,day,choose}:{days:Record<string,Metrics>;day:string;choose:(day:string)=>void}) {
  const values=Object.entries(days).filter(([,v])=>v.rate!=null).sort(([a],[b])=>a.localeCompare(b));
  const [focus,setFocus]=useState(0);
  if(values.length<2)return null;
  const ru=getLanguage()==="ru", index=Math.min(focus,values.length-1);
  const x=(i:number)=>36+530*i/(values.length-1), y=(rate:number)=>90-.78*rate;
  const [key,metric]=values[index];
  // The trend and the archive use the very same date key. No interpolation
  // between rates or recomputation from the visible tournament page.
  return <section className="daily-final study-daily-final">
    <header><strong>{t("Final rate by day")}</strong> <span>{key} · <b>{num(metric.rate)}%</b></span></header>
    <svg viewBox="0 0 576 114" role="group" tabIndex={0} aria-label={ru?"Доля выходов в Final по дням. Стрелки выбирают день, Enter фильтрует архив.":"Daily Final rate. Use arrow keys to inspect dates, Enter to filter the archive."}
      onKeyDown={e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();choose(key);return;}const i=e.key==="Home"?0:e.key==="End"?values.length-1:e.key==="ArrowLeft"?Math.max(0,index-1):e.key==="ArrowRight"?Math.min(values.length-1,index+1):null;if(i!=null){e.preventDefault();setFocus(i);}}}
      onPointerMove={e=>{const svg=e.currentTarget,ctm=svg.getScreenCTM();if(!ctm)return;const local=new DOMPoint(e.clientX,e.clientY).matrixTransform(ctm.inverse());setFocus(Math.min(values.length-1,Math.max(0,Math.round((local.x-36)*(values.length-1)/530))));}}
      onClick={e=>{const ctm=e.currentTarget.getScreenCTM();if(!ctm)return;const local=new DOMPoint(e.clientX,e.clientY).matrixTransform(ctm.inverse());const n=Math.min(values.length-1,Math.max(0,Math.round((local.x-36)*(values.length-1)/530)));choose(values[n][0]);}}>
      {[0,50,100].map(level=><g key={level}><line x1="36" x2="566" y1={y(level)} y2={y(level)}/><text x="30" y={y(level)+3} textAnchor="end">{level}%</text></g>)}
      <polyline fill="none" stroke="var(--wb-accent,#95aaff)" strokeWidth="2" points={values.map(([,v],i)=>x(i)+","+y(v.rate!)).join(" ")}/>
      <circle cx={x(index)} cy={y(metric.rate!)} r="3.5" fill="var(--wb-accent,#95aaff)"/>
      <text x="36" y="108">{values[0][0]}</text><text x="566" y="108" textAnchor="end">{values.at(-1)![0]}</text>
    </svg>
    <button className="btn" aria-pressed={day===key} onClick={()=>choose(key)}>{ru?"Турниры за день":"Tournaments for date"} · {key}</button>
  </section>;
}
const bins = ["<5","5–10","10–15","15–20","20–30","30+"];
const num = (x?:number|null) => x == null ? "—" : fmt(x, Number.isInteger(x)?0:2);

function EntryPlacements({data}:{data:StackPlaces|undefined}) {
  if(!data)return null;
  const labels=["<10 BB","10–<20 BB","20–<40 BB","40+ BB"];
  return <details className="analysis-extra pro-entry-placements">
    <summary>{t("Final entry stack and finishing place")}</summary>
    <p>{t("Compares probable starting stacks with verified results. This is an observed association, not causation.")}</p>
    <table className="compact-grid"><thead><tr>{["Final stack BB","Probable starts","Known final places","Mean final place","Top three %"].map(x=><th key={x}>{t(x)}</th>)}</tr></thead>
      <tbody>{data.rows.map(r=><tr key={r.group}><td>{labels[r.group]}</td><td>{fmt(r.starts)}</td><td>{fmt(r.finishes)}</td>
        <td>{num(r.mean)}</td><td>{r.top3===null?"—":num(100*r.top3/r.finishes)+"%"}</td></tr>)}</tbody></table>
    <small>{t("Finals without a usable starting stack:")} {fmt(data.missing_start)} · {t("Only positions verified by tournament summaries are included.")}</small>
  </details>;
}

export function TournamentOverview({stage,filters,openArchive}:{stage:string;filters:Filters;openArchive:()=>void}) {
  const d=useQuery<Pick<TransitionData,"metrics"|"placements"|"stack_places">>({transitions:true,transitions_summary:true,date_from:filters.date_from.replace(/-/g,"/"),date_to:filters.date_to.replace(/-/g,"/"),buyin:filters.buyin})?.value;
  if(!d?.metrics||!d.placements)return null;
  const final=stage==="final", selected=final?["finals","placements_n","mean_place","wins_rate","top3_rate"]:["observed","rate","carry","chips","rush"];
  const labels={...metricNames,placements_n:"Known final places",mean_place:"Mean final place",wins_rate:"First place %",top3_rate:"Top three %"};
  return <section className="panel tournament-overview"><header><strong>{t("Tournament results")}</strong> <button className="btn" onClick={openArchive}>{t("Open tournament archive")}</button></header>
    <dl className="archive-metrics">{selected.map(k=><div key={k}><dt title={t(notes[k]??"Only positions verified by tournament summaries are included.")}>{t(labels[k as keyof typeof labels])}</dt>
    <dd>{num(d.metrics[k])}{d.metrics[k]!=null&&["rate","wins_rate","top3_rate"].includes(k)?"%":""}</dd></div>)}</dl>
    {final&&Object.keys(d.placements).length>0&&<p>{t("Verified place distribution")}: {Object.entries(d.placements).map(([place,n])=>place+" → "+num(n)).join(" · ")}</p>}
    {final&&<EntryPlacements data={d.stack_places}/>}
    <details><summary>{t("Diagnostics")}{!!d.metrics.incomplete&&" · "+t("Incomplete data")}</summary><small>{t("Cross-stage archive · Period and buy-in apply; hand-level filters do not.")} · {t("Tournaments in carry sample")}: {num(d.metrics.carry_n)} · {t("Observed Final participation")}: {num(d.metrics.observed_finals)}</small></details>
  </section>;
}

export function TournamentWorkspace({mode,filters,openReplay}:{mode:"index"|"flow";filters:Filters;openReplay:OpenReplay}) {
  const {date_from,date_to,buyin} = filters;
  const response = useQuery<TransitionData>({transitions:true,date_from:date_from.replace(/-/g,"/"),
    date_to:date_to.replace(/-/g,"/"),buyin});
  const d = response?.value;
  const [day,setDay] = useState("");
  const [bucket,setBucket] = useState(-1);
  const [units,setUnits]=useState<"bb"|"chips">("chips");
  const labels=units==="chips"?["<500","500–999","1000–1499","1500–1999","2000–2999","3000+"]:bins;
  const [outcome,setOutcome] = useState("");
  const [search,setSearch] = useState("");
  const [page,setPage] = useState(0);
  const [selected,select] = useState("");
  const [sort,setSort]=useState<keyof Tournament>("day"),[descending,setDescending]=useState(true);
  const [showTech,setTech]=useState(false);
  const reset = () => {setPage(0);select("");};
  const flow = mode==="flow";
  if(!d) return <p className="empty panel" role="status">{response?.error??t("Loading tournament archive…")}</p>;
  const listed = d.items.filter(i=>(!day||i.day===day)&&(bucket<0||(units==="chips"?i.chipBucket:i.bucket)===bucket)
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
  const groups=flow?[["Stage transition",["observed","finals","terminal","rate"]],
                        ["Carry and starting stacks",units==="chips"?["carry","chips","median_chips","share","rank"]:["carry","bb","median_bb","share","rank"]],
                        ["Data coverage",["known","probable","incomplete","coverage"]]] as const
                  :[["Tournament results",["observed","finals","terminal"]]] as const;
  const buckets=units==="chips"?d.chip_bins:d.bins;
  const visible=showTech?[...columns,...technical]:columns;
  return <div className={flow?"flow-analysis":"tournament-index"}>
    <section className="panel tournament-summary">
      <p className="analysis-note">{t("Cross-stage archive · Period and buy-in apply; hand-level filters do not.")}</p>
      {groups.filter(([group])=>group!=="Data coverage").map(([group,keys])=><section className="flow-metric-group" key={group} data-flow-carry={group==="Carry and starting stacks"}><h3>{t(group)}</h3>
        <dl className="archive-metrics">{keys.map(key=><div key={key}><dt tabIndex={0} title={t(notes[key]??"")}>{t(metricNames[key])}</dt>
          <dd>{num(d.metrics[key])}{d.metrics[key]!=null && ["rate","coverage","stackCoverage","share"].includes(key)?"%":""}</dd></div>)}</dl>
      </section>)}
      <details className="analysis-extra"><summary>{t("Data coverage")}{!!d.metrics.incomplete&&" · "+t("Incomplete data")}</summary><dl className="archive-metrics">{["known","probable","incomplete","coverage","carry_n","observed_finals","partial_finals"].map(key=><div key={key}><dt title={t(notes[key])}>{t(metricNames[key])}</dt><dd>{num(d.metrics[key])}{key==="coverage"&&d.metrics[key]!=null?"%":""}</dd></div>)}</dl></details>
    </section>
    {flow && <section className="panel">
      <div className="flow-histogram">
        <h2>{t("Probable starting stack")}</h2>
        <div className="analysis-toolbar"><button className="btn" aria-pressed={units==="chips"} onClick={()=>{setUnits("chips");setBucket(-1);reset();}}>{t("Chips")}</button><button className="btn" aria-pressed={units==="bb"} onClick={()=>{setUnits("bb");setBucket(-1);reset();}}>BB</button></div>
        <p>{t("Full filtered period · select a bin to filter the list")}</p>
        <div className="histogram-grid">
          {labels.map((label,i)=><button key={label} aria-pressed={i===bucket} onClick={()=>{reset();setBucket(i===bucket?-1:i)}}>
            <b title={d.metrics.probable?num(100*buckets[i]/d.metrics.probable)+"%":"—"}>{num(buckets[i])} · {d.metrics.probable?num(100*buckets[i]/d.metrics.probable)+"%":"—"}</b><span aria-hidden="true" style={{height:(4+42*buckets[i]/Math.max(1,...buckets))+"px"}}/>{label}
          </button>)}
        </div>
      </div>
      <p className="analysis-note">{t("Final rate uses known outcomes. Starting-stack figures use probable starts only; the first observed hand is not independently verified as the first dealt hand.")}</p>
      <DailyFinal days={d.days} day={day} choose={key=>{reset();setDay(day===key?"":key);}}/>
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
        {bucket>=0 && <button className="btn" onClick={()=>{reset();setBucket(-1)}}>{labels[bucket]} {units==="bb"?"BB":t("chips")} ×</button>}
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
        <tbody>{shown.map(i=><tr key={i.id}>{visible.map(([key])=><td key={key} title={key==="outcome"||key==="status"?t(i.reason):undefined}>
          {key==="id"?<button className="history-link" aria-pressed={i.id===selected} onClick={()=>select(i.id===selected?"":i.id)}>{i.id}</button>
           :key==="first"&&i.first?<button className="history-link replay-shortcut" aria-label={"Replay first Final hand "+i.first}
            onClick={()=>{const rows=listed.flatMap(x=>x.first?[{id:x.first,stage:"final"}]:[]);openReplay(i.first!,"final",orderedSelection(rows,rows.findIndex(x=>x.id===i.first)));}}>{i.first}</button>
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
