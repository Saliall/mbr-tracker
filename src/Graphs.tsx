import {t} from "./i18n";
import { useState } from "react";
import { Chart, Metrics, Stats, fmt, seriesColors, resultTone } from "./Analytics";
import { SelectionGraph, useQuery, type Snapshot, type OpenReplay } from "./Explorer";
import {loadStackSpec, bandLabel, stackBasisLabel} from "./StackWorkspace";
import type { Stage } from "./App";
import {FinancialTable, financialScope, type FinancialReport} from "./Financial";
import {TournamentOverview} from "./Tournaments";
import {DecisionTrends} from "./DecisionTrends";
import {PinnedLeaks} from "./LeakTracker";
import type { Filters, Report } from "./data";

export function handScope(stage: Stage, filters: Filters) {
  return {...filters, stage, date_from: filters.date_from.replace(/-/g,"/"), date_to: filters.date_to.replace(/-/g,"/")};
}

function breakdownLines(data?:Snapshot) {
  const parts=data?.breakdown;
  return parts?[{id:"showdown",name:"Showdown",color:seriesColors.showdown,points:parts.showdown},
    {id:"non-showdown",name:"Non-showdown",color:seriesColors.nonShowdown,points:parts.non_showdown},
    ...(parts.counts.unknown?[{id:"unclassified",name:"Unclassified",color:"#ffcc73",points:parts.unknown}]:[])]:[];
}

const emptyGraph: Pick<Report,"graph"|"summary">={graph:[],summary:{n:0,chips:0,ev:0,bb100:0,evbb100:0,unresolved:0}};
function ArchiveChart({stage,filters,full}:{stage:Stage;filters:Filters;full?:Snapshot}) {
  const [chips,setChips]=useState(false),[range,setRange]=useState(0);
  const local=!range&&!chips?full:undefined;
  const reply=useQuery<Snapshot>(local?null:{...handScope(stage,filters),chips,graph_range:range,breakdown:true,graph_only:true});
  const data=local??reply?.value;
  return <>
    <div className="graph-workbench">
      <div className="workspace-stages" role="group" aria-label={t("Graph units")}>
        <button aria-pressed={!chips} onClick={()=>setChips(false)}>BB</button>
        <button aria-pressed={chips} onClick={()=>setChips(true)}>{t("Chips")}</button>
      </div>
      {data && <span>{fmt(data.n)} {t("hands · Known-card all-in EV")}{data.breakdown?.counts.unknown? ` · ${fmt(data.breakdown.counts.unknown)} ${t("Unclassified").toLowerCase()}`:""}</span>}
    </div>
    {reply?.error&&<p role="alert">{reply.error}</p>}
    <Chart data={data??emptyGraph} units={chips?"chips":"BB"} extra={breakdownLines(data)}
      range={range} onRange={setRange} pending={!data&&!reply?.error}/>
  </>;
}

export function GraphWorkspace({stage, filters}: {stage:Stage;filters:Filters}) {
  const spec=loadStackSpec(stage);return <section className="desktop-graph" aria-label={t("Performance graph")}><SelectionGraph query={handScope(stage,filters)} stackSpec={spec} bandLabel={id=>bandLabel(id,spec.edges)} stackLabel={stackBasisLabel(spec)} initialAxis="position" financial={financialScope(filters)}/></section>;
}

function FinalRoster({filters}:{filters:Filters}) {
  const [expanded,show]=useState(false);
  const data=useQuery<{rows:{seats:number;hands:number;net:number|null;bb100:number|null}[]}>(expanded?{...handScope("final",filters),roster_breakdown:true}:null);
  return <details className="panel tournament-overview" onToggle={e=>show(e.currentTarget.open)}>
    <summary>{t("Final results by occupied seats")}</summary><p>{t("Counts players dealt into the hand, not opponents still in the pot.")}</p>
    {expanded&&(data?.value?<table className="compact-grid"><thead><tr><th>{t("Seats")}</th><th>{t("Hands")}</th><th>{t("Net Chips")}</th><th>BB/100</th></tr></thead>
      <tbody>{data.value.rows.map(r=><tr key={r.seats}><td>{r.seats}</td><td>{fmt(r.hands)}</td><td className={resultTone(r.net)}>{r.net===null?"—":fmt(r.net,0,true)}</td><td className={resultTone(r.bb100)}>{r.bb100===null?"—":fmt(r.bb100,2,true)}</td></tr>)}</tbody></table>
      :<p role="status">{data?.error??t("Loading report…")}</p>)}
  </details>;
}

export function StageOverview({stage,filters,openPositions,openArchive,openLeak,showTournaments,openReplay,openReview,databaseId,hasHands}: {databaseId?:number;hasHands:boolean;openReplay:OpenReplay;openReview:()=>void;stage:Stage;filters:Filters;openPositions:(stat?:string)=>void;openArchive:()=>void;openLeak:(id:string)=>void;showTournaments:boolean}) {
  const result = useQuery<Snapshot>({...handScope(stage,filters),breakdown:true},0);
  const snapshot = result?.value;
  const money = useQuery<FinancialReport>(financialScope(filters));
  const results=<div className="overview-results">
    <FinancialTable data={money?.value} error={money?.error}/>
    {showTournaments&&<TournamentOverview stage={stage} filters={filters} openArchive={openArchive}/>}
  </div>;
  const pinned=<PinnedLeaks stage={stage} open={openLeak}/>;
  // Schedule both reads on first mount. A keyed comparison survives the
  // loading → dashboard transition instead of starting another debounce cycle.
  const trends=hasHands&&!result?.error&&snapshot?.n!==0&&<DecisionTrends key={JSON.stringify(filters)}
    ready={!!snapshot} databaseId={databaseId} scope={handScope(stage,filters)} openReplay={openReplay}
    openReview={stage==="final"?openReview:undefined}/>;
  if (!snapshot) return <><p className="empty panel" role="status">{result?.error ?? t("Loading overview…")}</p>{trends}{results}</>;
  if (!snapshot.graph.length) return <><Metrics stage={stage} data={snapshot} roi={money?.value?.total.roi??null}/>{pinned}{trends}<p className="empty panel">{t("Cumulative results are unavailable for this selection. Open Positions for recorded rows.")}</p>{results}</>;
  const stats = Object.entries(snapshot.stats).map(([stat,[hits,opps]]) => ({stat,hits,opps}));
  // Existing presentation components use this subset of the report contract.
  const data: Pick<Report,"graph"|"summary"|"volume"|"stats"> = {
    graph: snapshot.graph, summary: snapshot.summary, volume: snapshot.volume, stats,
  };
  return <>
    <Metrics stage={stage} data={data} nonShowdown={snapshot.breakdown?.non_showdown} roi={money?.value?.total.roi??null} />
    {pinned}
    {trends}
    <div className="dashboard archive-dashboard"><div className="overview-chart"><ArchiveChart stage={stage} filters={filters} full={snapshot}/></div><Stats data={data} stage={stage} open={()=>openPositions()} openStat={stat=>openPositions(stat)} leakQuery={handScope(stage,filters)}/></div>
    <details className="overview-coverage"><summary>{t("Diagnostics")}{!!snapshot.summary.unresolved&&" · "+t("Partial or unresolved EV:")}</summary>{t("Net")} <span className={resultTone(snapshot.summary.chips)}>{fmt(snapshot.summary.chips, 0, true)}</span> {t("chips · EV")} <span className={resultTone(snapshot.summary.ev)}>{fmt(snapshot.summary.ev, 2, true)}</span> {t("chips · Partial or unresolved:")} {fmt(snapshot.summary.unresolved ?? 0)} / {fmt(snapshot.n)} · {t("Missing numerical EV")}: {fmt(snapshot.summary.missing_numeric??0)} · {t("Missing EV status")}: {fmt(snapshot.summary.missing_status??0)}</details>
    {results}
    {stage==="final"&&<FinalRoster filters={filters}/>}
  </>;
}
