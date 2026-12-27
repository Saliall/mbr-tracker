import {ChevronDown, Clock3, ArrowRight} from "lucide-react";
import {t,useLanguage} from "./i18n";
import { useState } from "react";
import { Chart, Metrics, Stats, fmt, seriesColors, resultTone } from "./Analytics";
import { SelectionGraph, useQuery, type Snapshot } from "./Explorer";
import {loadStackSpec, bandLabel, stackBasisLabel} from "./StackWorkspace";
import type { Stage } from "./App";
import {financeScopeLabel, FinancialTable, usd, roiValue, financialScope, type FinancialReport} from "./Financial";
import {TournamentOverview} from "./Tournaments";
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
function ArchiveChart({stage,filters,full,money}:{stage:Stage;filters:Filters;full?:Snapshot;money?:FinancialReport}) {
  const [chips,setChips]=useState(false),[range,setRange]=useState(0);
  const [dollars,selectDollars]=useState(false);
  const financial=dollars&&!!money?.total.count;
  const local=financial||(!range&&!chips)?full:undefined;
  const cash=financial&&money?{graph:money.graph.map(([n,c]):[number,number,number]=>[n,c/100,0]),summary:{...emptyGraph.summary,n:money.total.count}}:null;
  const reply=useQuery<Snapshot>(local?null:{...handScope(stage,filters),chips,graph_range:range,breakdown:true,graph_only:true});
  const data=local??reply?.value;
  return <>
    <div className="graph-workbench">
      <div className="workspace-stages" role="group" aria-label={t("Graph units")}>
        <button aria-pressed={!financial&&!chips} onClick={()=>{selectDollars(false);setChips(false)}}>BB</button>
        <button aria-pressed={!financial&&chips} onClick={()=>{selectDollars(false);setChips(true)}}>{t("Chips")}</button>
        {!!money?.total.count&&<button aria-pressed={financial} onClick={()=>selectDollars(true)} title={t(financeScopeLabel)}>USD</button>}
      </div>
      {financial?<span>{fmt(money!.total.count)} · {t(financeScopeLabel)}</span>:data && <span>{fmt(data.n)} {t("hands · Known-card all-in EV")}{data.breakdown?.counts.unknown? ` · ${fmt(data.breakdown.counts.unknown)} ${t("Unclassified").toLowerCase()}`:""}</span>}
    </div>
    {reply?.error&&<p role="alert">{reply.error}</p>}
    {cash?<Chart key="USD" data={cash} units="USD"/>:<Chart data={data??emptyGraph} units={chips?"chips":"BB"} extra={breakdownLines(data)}
      range={range} onRange={setRange} pending={!data&&!reply?.error}/>}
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

export function StageOverview({hasHands,stageHasHands,switchStage,stage,filters,openPositions,openArchive,openLeak,showTournaments,openSession,initialFinance=false}: {
  hasHands:boolean;stageHasHands:boolean;switchStage:()=>void;
  stage:Stage;filters:Filters;openPositions:(stat?:string)=>void;openArchive:()=>void;
  openLeak:(id:string)=>void;showTournaments:boolean;openSession:()=>void;initialFinance?:boolean;
}) {
  const ru=useLanguage()==="ru";
  const [expanded,expand]=useState(initialFinance);
  const result = useQuery<Snapshot>({...handScope(stage,filters),breakdown:true},0);
  const snapshot = result?.value;
  const money = useQuery<FinancialReport>(financialScope(filters),0);
  const total=money?.value?.total;
  const finance=<div className="overview-money">
    <div className="overview-links">
      <button className="finance-toggle" aria-expanded={expanded} aria-controls="overview-finances" onClick={()=>expand(!expanded)}>
        {ru?"Финансы турниров":"Tournament finances"} <ChevronDown size={15}/>
      </button>
      {total?.count?<>
        <span className="fa-finance-kpi">{t("Profit")} <b className={resultTone(total.profit)}>{usd(total.profit,true)}</b></span>
        <span data-metric="roi">ROI <b className={resultTone(total.roi)}>{roiValue(total.roi)}</b></span>
        <span className="fa-average">{t("Profit / tournament")} <b className={resultTone(total.average)}>{usd(total.average,true)}</b></span>
        <small title={t("Confirmed financial results")}>{fmt(total.count)} / {fmt(money?.value?.known??0)} {t("tournaments")} · {ru?"по дате и бай-ину":"dates and buy-in only"}</small>
      </>:<span className="money-empty">{money?.error?t("Operation failed"):!total?t("Loading report…"):money?.value?.known?
         (ru?"Нет подтверждённых итогов. Проверьте Tournament Summary.":"No confirmed payouts. Check Tournament Summary files."):
         (ru?"Для прибыли и ROI импортируйте Tournament Summary":"Import Tournament Summary files for profit and ROI")}</span>}
      {hasHands&&<button className="latest-session" title={t("Sessions use the full archive, independent of global hand filters.")} onClick={openSession}>
        <Clock3 size={15}/>{ru?"Последняя сессия":"Latest session"}<ArrowRight size={14}/>
      </button>}
    </div>
    <div id="overview-finances" hidden={!expanded}>{expanded&&<FinancialTable data={money?.value} error={money?.error}/>}</div>
  </div>;
  const results=showTournaments&&<div className="overview-results">
    <TournamentOverview stage={stage} filters={filters} openArchive={openArchive}/>
  </div>;
  const pinned=<PinnedLeaks stage={stage} open={openLeak}/>;
  // Summary files can exist even before the first hand is imported.
  if (!hasHands) return money?.value?.known||money?.error||initialFinance?<>{finance}{results}</>:null;
  if (!stageHasHands) return <>{finance}<section className="panel empty">
    {ru?`В базе нет раздач ${stage==="rush"?"Rush":"Final"}. `:`No ${stage==="rush"?"Rush":"Final"} hands in this database. `}
    <button className="btn" onClick={switchStage}>{ru?"Перейти в ":"Switch to "}{stage==="rush"?"Final":"Rush"}</button>
  </section>{pinned}{results}</>;
  if (!snapshot) return <><p className="empty panel" role="status">{result?.error ?? t("Loading overview…")}</p>{finance}{results}</>;
  if (!snapshot.n) return <>{finance}<section className="panel empty">{t("No hands match the current filters.")} {ru?"Проверьте стадию и фильтры.":"Check the stage and filters."}</section>{pinned}{results}</>;
  const stats = Object.entries(snapshot.stats).map(([stat,[hits,opps]]) => ({stat,hits,opps}));
  // Existing presentation components use this subset of the report contract.
  const data: Pick<Report,"graph"|"summary"|"volume"|"stats"> = {
    graph: snapshot.graph, summary: snapshot.summary, volume: snapshot.volume, stats,
  };
  return <>
    <Metrics stage={stage} data={data} nonShowdown={snapshot.breakdown?.non_showdown} />
    {finance}
    {pinned}
    <div className="dashboard archive-dashboard"><div className="overview-chart">{snapshot.graph.length?<ArchiveChart stage={stage} filters={filters} full={snapshot} money={money?.value}/>:<p className="empty">{t("Cumulative results are unavailable for this selection. Open Positions for recorded rows.")}</p>}</div><Stats data={data} stage={stage} open={()=>openPositions()} openStat={stat=>openPositions(stat)} leakQuery={handScope(stage,filters)}/></div>
    <details className="overview-coverage"><summary>{t("Diagnostics")}{!!snapshot.summary.unresolved&&" · "+t("Partial or unresolved EV:")}</summary>{t("Net")} <span className={resultTone(snapshot.summary.chips)}>{fmt(snapshot.summary.chips, 0, true)}</span> {t("chips · EV")} <span className={resultTone(snapshot.summary.ev)}>{fmt(snapshot.summary.ev, 2, true)}</span> {t("chips · Partial or unresolved:")} {fmt(snapshot.summary.unresolved ?? 0)} / {fmt(snapshot.n)} · {t("Missing numerical EV")}: {fmt(snapshot.summary.missing_numeric??0)} · {t("Missing EV status")}: {fmt(snapshot.summary.missing_status??0)}</details>
    {results}
    {stage==="final"&&<FinalRoster filters={filters}/>}
  </>;
}
